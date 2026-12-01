# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""Record TES bias context alongside detector readout during IV acquisition.

HardwareGroup fans each board's readout FIFO out to two consumers: the original
readout goes to file channel 9, and this sampler writes matching JSON metadata
to file channel 10. The sampler does not forward or modify the detector data.

Bias values come from the host's cached DAC state when the callback runs. Link
and FIFO buffering can delay that callback relative to detector acquisition,
and bias writes can occur between those times. Matching metadata to a readout
therefore identifies the observed frame, not a synchronized current measurement.
"""

import json
import math
import time
from statistics import median

import rogue.interfaces.stream
import warm_tdm


class IVReadbackSampler(rogue.interfaces.stream.Slave):
    """Emit one bias observation per populated readout while recording is enabled.

    Args:
        data_writer: Shared Rogue StreamWriter receiving the acquisition file.
        board: Column-board device containing TesBias.BiasCurrent nodes.
        board_index: HardwareGroup column-board index stored in the metadata.
        enable: PyRogue variable controlling whether observations are emitted.
        columns: PyRogue variable listing board-local bias channels (0 through 7)
            to observe. These can differ from the detector channels in a frame.

    The acquisition helper owns enabling the sampler and opening the writer.
    Disabled recording, errored frames, empty readouts and empty selections
    produce no metadata. Invalid channel selections or nonfinite bias values
    raise an error rather than emitting an invalid observation.

    Although metadata includes board_index, legacy channel-9 readout does not
    retain board identity. The current IV reader requires a single column board
    at index 0; this metadata alone cannot disambiguate a multi-board file.
    """

    def __init__(self, *, data_writer, board, board_index, enable, columns):
        super().__init__()
        self._board = board
        self._board_index = board_index
        self._enable = enable
        self._columns = columns
        # Channel 10 exists only in the host file format; no FPGA stream or
        # wire TDEST is allocated for these observations.
        self._writer = rogue.interfaces.stream.Master()
        self._writer >> data_writer.getChannel(10)

    def _acceptFrame(self, frame):
        """Read the frame identity and selected cached biases, then emit JSON."""
        # Normal readout also reaches this sink. Avoid decoding it when an IV
        # acquisition has not explicitly enabled metadata recording.
        if not self._enable.value():
            return
        with frame.lock():
            if frame.getError():
                return
            data = frame.getNumpy(0, frame.getPayload())
        readout = warm_tdm.DataReadout.from_numpy(data)
        if not readout.samples:
            return
        # Snapshot the channel selection once so validation and bias collection
        # use the same list even if a client changes the setting concurrently.
        columns = list(self._columns.value())
        if not columns:
            return
        if any(int(c) != c or not 0 <= c < 8 for c in columns):
            raise ValueError('IVReadbackColumns must contain board-local channels 0..7')
        # value() uses cached device state without initiating hardware reads in
        # the stream callback. Channels are observed sequentially, so this is
        # not an atomic snapshot across a concurrent multi-channel bias write.
        currents = {str(int(c)): float(self._board.TesBias.BiasCurrent[int(c)].value())
                    for c in columns}
        if not all(math.isfinite(v) for v in currents.values()):
            raise ValueError('Nonfinite cached TES bias in IV metadata')
        payload = json.dumps({
            # Version the JSON independently of the detector readout format.
            'version': 1,
            'source': 'host_cache_at_receive',
            # Host observation time after reading the caches. Its monotonic
            # clock is unrelated to the FPGA run_time or wall-clock timestamps.
            'host_monotonic_ns': time.monotonic_ns(),
            'board_index': self._board_index,
            # The reader joins metadata to readout using this header triple;
            # it does not depend on adjacent records or file arrival order.
            'readout_count': readout.readoutCount,
            'row_seq_count': readout.rowSeqCount,
            'run_time': readout.runTime,
            # Preserve the legacy selected-channel median. New readers use
            # individual currents where available and the median otherwise.
            'tes_bias': median(currents.values()),
            'bias_by_column': currents,
            # A frame can contain repeated visits to the same detector channel.
            # Ordered identities let the reader check alignment and associate
            # a bias with every sample without duplicating detector values here.
            'samples': [{'sample_index': i, 'row': int(s.row), 'col': int(s.col)}
                        for i, s in enumerate(readout.samples)],
        }, allow_nan=False, separators=(',', ':')).encode('utf-8')
        # Send a separate UTF-8 record through the writer's channel-10 input.
        # The original readout is written independently by HardwareGroup.
        output = self._writer._reqFrame(len(payload), True)
        output.write(bytearray(payload), 0)
        self._writer._sendFrame(output)
