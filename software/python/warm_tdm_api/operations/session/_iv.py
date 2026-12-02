# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""UIUC IV measurements, with explicit ownership and failure cleanup."""

import json
import logging
import math
import numbers
import os
import time

log = logging.getLogger(__name__)


def _channels(values):
    values = list(values)
    if (not values or len(set(values)) != len(values)
            or any(isinstance(c, bool) or not isinstance(c, numbers.Integral)
                   or not 0 <= c < 8 for c in values)):
        raise ValueError('Channels must be distinct board-local integers in 0..7')
    return [int(c) for c in values]


def _nonnegative(**values):
    for name, value in values.items():
        if not math.isfinite(value) or value < 0:
            raise ValueError(f'{name} must be finite and nonnegative')


def _stop_waveform(process):
    process.Stop()
    deadline = time.monotonic() + 5.0
    while process.Running.get():
        if time.monotonic() >= deadline:
            raise TimeoutError('TES bias waveform did not stop within 5 seconds')
        time.sleep(0.01)


class IvMixin:
    def take_IV_curve(self, cols, start=10, stop=0, step=1, step_t=0.05,
                      kick=500, kick_t=2, kick_wait=120, square_wave_on=True,
                      sw_scale=5, sw_len=1, start_delay_sec=1):
        """Stepped IV sweep on column board 0; currents in uA, times in seconds.

        Positive step descends; negative step ascends. On success selected TES
        biases remain at stop. On failure original biases are restored, with
        independent cleanup attempts. A run already active remains active.
        Channel 10 contains host-cache observations, not synchronous readback.
        Missing or failed metadata recording raises an acquisition error.
        """
        cols = list(cols)
        if (not math.isfinite(step) or step == 0
                or not math.isfinite(start) or not math.isfinite(stop)
                or (start - stop) * step <= 0):
            raise ValueError('step must be finite, nonzero and point from start toward stop')
        _nonnegative(step_t=step_t, sw_len=sw_len, sw_scale=sw_scale)
        count = math.ceil((start - stop) / step)
        if count > 1_000_000:
            raise ValueError('IV sweep exceeds one million bias steps')
        return self._take_iv(
            cols, start, stop, kick, kick_t, kick_wait, start_delay_sec,
            readback_cols=cols, ramp_duration=None,
            stepped=(step, step_t, count, square_wave_on, sw_scale, sw_len))

    def take_IV_curve_2(self, cols, start=10, stop=0, ramp_duration_sec=1,
                        kick=500, kick_t=2, kick_wait=120, start_delay_sec=1,
                        readback_cols=None):
        """One-shot software ramp, waiting for confirmed endpoint delivery.

        Physical channels 0..7 on the only column board are supported. All
        explicitly selected channels are driven, regardless of ColEnableMask.
        readback_cols selects cached bias observations (defaults to cols).
        Success leaves selected outputs at stop; failure restores originals.
        """
        _nonnegative(ramp_duration_sec=ramp_duration_sec)
        if ramp_duration_sec == 0 or not math.isfinite(1.0 / ramp_duration_sec):
            raise ValueError('ramp_duration_sec must have a finite positive inverse')
        cols = list(cols)
        return self._take_iv(
            cols, start, stop, kick, kick_t, kick_wait, start_delay_sec,
            readback_cols=cols if readback_cols is None else readback_cols,
            ramp_duration=ramp_duration_sec, stepped=None)

    def _take_iv(self, cols, start, stop, kick, kick_t, kick_wait, start_delay_sec,
                 *, readback_cols, ramp_duration, stepped):
        cols = _channels(cols)
        readback_cols = _channels(readback_cols)
        if set(self.cbs) != {0} or self.chans_per_board != 8:
            raise NotImplementedError('IV capture requires one 8-channel column board')
        if not all(math.isfinite(v) for v in (start, stop, kick)) or start == stop:
            raise ValueError('start/stop/kick must be finite and start must differ from stop')
        _nonnegative(kick_t=kick_t, kick_wait=kick_wait, start_delay_sec=start_delay_sec)
        writer = self.root.DataWriter
        process = self.group.TesBiasWaveformProcess
        recorder = self.hwg.TesBiasRecorder[0]
        if writer.IsOpen.get():
            raise RuntimeError('DataWriter is already open')
        if process.Running.get():
            raise RuntimeError('TesBiasWaveformProcess is already running')
        if recorder.Recording.get():
            raise RuntimeError('IV bias recording is already enabled')
        previous_columns = list(recorder.Columns.get())
        tx = self.coordinator_cb.WarmTdmCore.Timing.TimingTx
        was_running = tx.Running.get()
        nodes = {c: self.cbs[0].TesBias.BiasCurrent[c] for c in cols}
        originals = {c: float(node.get()) for c, node in nodes.items()}
        if not all(math.isfinite(v) for v in originals.values()):
            raise ValueError('Initial TES biases must be finite')
        generator_settings = []
        previous_bypass = None
        if ramp_duration is not None:
            rate = float(process.UpdateRate.get())
            if not math.isfinite(rate) or rate <= 0 or not math.isfinite(1.0 / rate):
                raise ValueError('Waveform UpdateRate must be finite and positive')
            previous_bypass = process.BypassColEnableMask.get()
            completed_before = process.CompletedRamps.get()
            for c in range(8):
                gen = process.TesBiasWaveformGenerator[c]
                for name in ('Mode', 'Frequency', 'TESBiasLow', 'TESBiasHigh', 'RampUp'):
                    node = getattr(gen, name)
                    generator_settings.append((node, node.get()))

        # Resolve output before starting timing or changing outputs.
        output_dir = os.path.abspath(self._require_output())
        start_attempted = open_attempted = bias_attempted = process_attempted = False
        failed = False
        metadata_attempted = recorder_attempted = monitor_recording = False

        def check_recording(*, require_data=False):
            if recorder.ErrorCount.get():
                raise RuntimeError(f'TES bias recording failed: {recorder.LastError.get()}')
            if monitor_recording and (not recorder.Recording.get() or not recorder.RxEnable.get()):
                raise RuntimeError('TES bias recording stopped unexpectedly')
            if require_data and recorder.RecordCount.get() == 0:
                raise RuntimeError('IV capture recorded no TES bias metadata')

        def wait_recording(duration):
            # Poll status during long dwells, not just at the end of a sweep.
            deadline = time.monotonic() + duration
            while True:
                check_recording()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                time.sleep(min(0.1, remaining))

        def finish_recording():
            nonlocal recorder_attempted, monitor_recording
            recorder.Stop()  # Barrier for an in-flight metadata callback.
            recorder_attempted = monitor_recording = False
            check_recording(require_data=True)

        def set_bias(value):
            nonlocal bias_attempted
            if monitor_recording:
                check_recording()
            bias_attempted = True
            for node in nodes.values():
                node.set(value)

        try:
            writer.AutoName()
            writer.DataFile.set(os.path.join(output_dir, writer.DataFile.get()))
            filename = writer.DataFile.get()
            # Acquisition provenance supplements the tree config in the data file.
            with open(os.path.splitext(filename)[0] + '_IV_log.json', 'w') as stream:
                json.dump(dict(cols=cols, readback_cols=readback_cols, start=start,
                               stop=stop, kick=kick, kick_t=kick_t, kick_wait=kick_wait,
                               start_delay_sec=start_delay_sec, ramp_duration_sec=ramp_duration,
                               stepped=stepped, bias_source='host_cache_at_receive'), stream, indent=2)
            if not was_running:
                start_attempted = True
                tx.StartRun()
                time.sleep(start_delay_sec)
            set_bias(start)
            set_bias(kick)
            time.sleep(kick_t)
            set_bias(start)
            time.sleep(kick_wait)

            metadata_attempted = True
            recorder.Columns.set(readback_cols)
            open_attempted = True
            writer.Open()
            recorder_attempted = True
            recorder.Start()
            monitor_recording = True
            if ramp_duration is None:
                step, dwell, count, square, scale, length = stepped
                if square:
                    set_bias(start + scale * step)
                    wait_recording(length)
                    set_bias(start)
                    wait_recording(length)
                for i in range(count):
                    set_bias(start - i * step)
                    wait_recording(dwell)
                set_bias(stop)
                if square:
                    wait_recording(length)
                    set_bias(stop + scale * step)
                    wait_recording(length)
                    set_bias(stop)
            else:
                for c in range(8):
                    gen = process.TesBiasWaveformGenerator[c]
                    gen.Mode.set(0)
                    if c in cols:
                        gen.Frequency.set(1.0 / ramp_duration)
                        gen.TESBiasLow.set(min(start, stop))
                        gen.TESBiasHigh.set(max(start, stop))
                        gen.RampUp.set(start < stop)
                        gen.Mode.set(4)  # OneRamp; legacy mode numbers 0..2 unchanged.
                process.BypassColEnableMask.set(True)
                process_attempted = True
                process.Start()
                deadline = time.monotonic() + ramp_duration + max(5.0, 2.0 / rate)
                saw_running = False
                while process.CompletedRamps.get() == completed_before:
                    check_recording()
                    saw_running = saw_running or process.Running.get()
                    if time.monotonic() >= deadline:
                        raise TimeoutError('TES ramp endpoint was not confirmed')
                    # Message can still describe the previous invocation while
                    # the new worker is starting. Completion remains authoritative.
                    if saw_running and not process.Running.get():
                        raise RuntimeError(f'TES ramp failed: {process.Message.get()}')
                    time.sleep(0.01)
                # Do not label the process's restoration to start as IV samples.
                finish_recording()
                _stop_waveform(process)
                process_attempted = False
                set_bias(stop)
            if recorder_attempted:
                finish_recording()
        except BaseException:
            failed = True
            raise
        finally:
            errors = []

            def cleanup(label, action):
                try:
                    action()
                except BaseException as exc:
                    errors.append(exc)
                    log.exception('IV cleanup: %s', label)

            if recorder_attempted:
                cleanup('stop bias recorder', recorder.Stop)
            if process_attempted:
                cleanup('stop waveform', lambda: _stop_waveform(process))
            if open_attempted:
                cleanup('close data writer', writer.Close)
            if failed and bias_attempted:
                def restore_biases():
                    if process.Running.get():
                        raise RuntimeError('Cannot restore biases while waveform is still running')
                    for c, node in nodes.items():
                        cleanup(f'restore TES bias {c}', lambda node=node, c=c: node.set(originals[c]))
                cleanup('restore original biases', restore_biases)
            for node, value in generator_settings:
                cleanup('restore generator setting', lambda node=node, value=value: node.set(value))
            if previous_bypass is not None:
                cleanup('restore waveform mask policy', lambda: process.BypassColEnableMask.set(previous_bypass))
            if metadata_attempted:
                cleanup('restore readback selection', lambda: recorder.Columns.set(previous_columns))
            if start_attempted:
                cleanup('stop owned timing run', tx.EndRun)
            if errors and not failed:
                raise errors[0]
        return filename
