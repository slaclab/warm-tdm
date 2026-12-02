# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""Record cached TES bias observations alongside detector readout frames.

HardwareGroup connects this device's input to a board's readout FIFO and its
metadata output to the acquisition writer. File routing belongs to HardwareGroup;
this device only observes frames and emits JSON. It never modifies detector data.

These are host-cache observations after transport buffering, not measurements of
acquisition-time current. Sequential cache reads are not an atomic snapshot of a
concurrent multi-channel bias write.
"""

import json
import math
import numbers
import threading
import time
from statistics import median

import pyrogue as pr
import rogue.interfaces.stream
import warm_tdm


class TesBiasRecorder(pr.DataReceiver):
    """A controllable stream receiver with a separate metadata stream output.

    ``board`` supplies TesBias.BiasCurrent nodes; ``board_index`` identifies that
    board in the metadata. Start snapshots Columns and clears status. Stop waits
    for an in-flight callback, so the caller can check status and close the file
    without a metadata write still pending. Neither command opens/closes files.

    Recording failures latch LastError and ErrorCount and stop further recording.
    They do not escape the stream callback into the ordinary readout path.
    RecordCount counts records successfully sent to the output, not disk flushes.
    """

    def __init__(self, *, board, board_index, **kwargs):
        super().__init__(enableOnStart=False, **kwargs)
        # Recording is opt-in for each acquisition, never restored from config.
        self.RxEnable.addToGroup('NoConfig')
        self.RxEnable.addToGroup('NoStream')
        self._board = board
        self._board_index = board_index
        self._recordLock = threading.RLock()
        self._columns = ()
        self._metadata = rogue.interfaces.stream.Master()
        for name, value, mode, description in (
                ('Columns', list(range(8)), 'RW', 'Board-local bias channels to observe; sampled at Start.'),
                ('Recording', False, 'RO', 'Currently accepting readout frames for bias recording.'),
                ('RecordCount', 0, 'RO', 'Metadata records sent since Start.'),
                ('LastError', '', 'RO', 'Latched recording failure; cleared at Start.')):
            self.add(pr.LocalVariable(name=name, value=value, mode=mode,
                                      groups=['NoConfig', 'NoStream'], description=description))
        self.add(pr.LocalCommand(name='Start', function=self._startRecording,
                                 description='Snapshot selected channels, reset status and start recording.'))
        self.add(pr.LocalCommand(name='Stop', function=self._stopRecording,
                                 description='Stop recording and wait for the current callback.'))

    def metadata(self):
        """Return the stream Master for external wiring to a metadata file channel."""
        return self._metadata

    def _startRecording(self):
        with self._recordLock:
            if self.Recording.value():
                raise RuntimeError('TES bias recording is already active')
            columns = list(self.Columns.value())
            if (not columns or any(isinstance(c, bool) or not isinstance(c, numbers.Integral)
                                   or not 0 <= c < 8 for c in columns)
                    or len(set(columns)) != len(columns)):
                raise ValueError('Columns must be distinct board-local integers in 0..7')
            self._columns = tuple(int(c) for c in columns)
            self.countReset()
            self.RecordCount.set(0)
            self.LastError.set('')
            self.RxEnable.set(True)
            self.Recording.set(True)

    def _stopRecording(self):
        # The same lock covers serialization and send. Once Stop returns, no
        # callback can emit another record until a subsequent Start.
        with self._recordLock:
            self.Recording.set(False)
            self.RxEnable.set(False)

    def _stop(self):
        self._stopRecording()
        super()._stop()

    def _acceptFrame(self, frame):
        # Serialize Start/Stop with the entire receive operation. DataReceiver
        # owns frame locking and byte/frame/error counting, and calls process().
        with self._recordLock:
            if not self.Recording.value():
                return
            errors_before = self.ErrorCount.value()
            try:
                super()._acceptFrame(frame)
                if self.ErrorCount.value() != errors_before and not self.LastError.value():
                    raise ValueError('Readout frame has a transport error')
            except Exception as exc:
                # Transport errors have already been counted by DataReceiver;
                # other receive failures still need to increment the counter.
                self._recordFailure(exc, count=self.ErrorCount.value() == errors_before)

    def _recordFailure(self, exc, *, count=True):
        self.LastError.set(f'{type(exc).__name__}: {exc}')
        if count:
            self.ErrorCount.set(self.ErrorCount.value() + 1)
        self.Recording.set(False)
        self.RxEnable.set(False)
        self._log.exception('TES bias recording failed')

    def process(self, frame):
        """Emit metadata with the input frame locked by DataReceiver.

        Catch processing failures here so an exception does not cross Rogue's
        C++ frame-lock context manager or escape into the detector-data stream.
        """
        try:
            self._recordFrame(frame)
        except Exception as exc:
            self._recordFailure(exc)

    def _recordFrame(self, frame):
        data = frame.getNumpy(0, frame.getPayload())
        readout = warm_tdm.DataReadout.from_numpy(data)
        if not readout.samples:
            return
        # value() does not initiate hardware reads on the receive thread.
        currents = {str(c): float(self._board.TesBias.BiasCurrent[c].value())
                    for c in self._columns}
        if not all(math.isfinite(v) for v in currents.values()):
            raise ValueError('Nonfinite cached TES bias')
        payload = json.dumps({
            # Version 2 separates actual selected-channel observations
            # from their median reference. No implicit per-channel fill.
            'version': 2,
            'source': 'host_cache_at_receive',
            'host_monotonic_ns': time.monotonic_ns(),
            'board_index': self._board_index,
            # Join by this FPGA header triple, not file arrival order.
            'readout_count': readout.readoutCount,
            'row_seq_count': readout.rowSeqCount,
            'run_time': readout.runTime,
            'reference_bias': median(currents.values()),
            'reference_columns': list(self._columns),
            'bias_by_column': currents,
            # Repeated visits to a channel need one bias per sample.
            # Retain ordered identities without copying detector values.
            'samples': [{'sample_index': i, 'row': int(s.row), 'col': int(s.col)}
                        for i, s in enumerate(readout.samples)],
        }, allow_nan=False, separators=(',', ':')).encode('utf-8')
        output = self._metadata._reqFrame(len(payload), True)
        output.write(bytearray(payload), 0)
        self._metadata._sendFrame(output)
        self.RecordCount.set(self.RecordCount.value() + 1)
