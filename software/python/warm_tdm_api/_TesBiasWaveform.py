"""
TES Bias Waveform Generator

This module provides a TES bias waveform generator to create various waveforms for testing and characterization purposes.

The `TesBiasWaveformProcess` class is the main entry point for generating waveforms. It manages the waveform generation process and updates the TES bias values accordingly.

The available waveform types are:
- Sine wave
- Square wave
- Repeating and one-shot ramps
- Nothing (no waveform)
"""

import pyrogue as pr
import warm_tdm_api
import numpy as np
import time
from functools import partial

def wfsin(t, f, low, high):
    """
    Generate a sine wave waveform.

    Args:
        t (float): Time value.
        f (float): Frequency of the sine wave.
        low (float): Lower limit of the waveform.
        high (float): Upper limit of the waveform.

    Returns:
        float: The value of the sine wave waveform at time `t`.
    """
    return ((high - low) / 2.) * np.sin(2. * np.pi * f * t) + (high + low) / 2.

def wfstep(t, f, low, high):
    """
    Generate a square wave waveform.

    Args:
        t (float): Time value.
        f (float): Frequency of the square wave.
        low (float): Lower limit of the waveform.
        high (float): Upper limit of the waveform.

    Returns:
        float: The value of the square wave waveform at time `t`.
    """
    return (high - low) * (np.floor(t * 2 * f) % 2 >= 1).astype(float) + low

def wframp(t, f, low, high, ramp_up=False):
    """
    Generate a repeating ramp between `low` and `high`.

    Args:
        t (float): Elapsed time in seconds.
        f (float): Ramp repetition frequency in Hz.
        low (float): Lower limit of the waveform.
        high (float): Upper limit of the waveform.
        ramp_up (bool): If True, ramp from low to high and reset to low;
            otherwise ramp from high to low and reset to high.

    Returns:
        float: The repeating ramp value at time `t`.
    """
    if f <= 0:
        raise ValueError("Ramp frequency must be positive")

    phase = np.mod(t * f, 1.0)
    if ramp_up:
        return low + (high - low) * phase
    return high - (high - low) * phase

def wfoneramp(t, f, low, high, ramp_up=False):
    """
    Generate a one-shot ramp between `low` and `high`, then hold at the endpoint.

    Args:
        t (float): Elapsed time in seconds.
        f (float): Inverse ramp duration in Hz.
        low (float): Lower limit of the waveform.
        high (float): Upper limit of the waveform.
        ramp_up (bool): If True, ramp from low to high; otherwise ramp from high
            to low.

    Returns:
        float: The one-shot ramp value at time `t`.
    """
    if f <= 0:
        raise ValueError("Ramp frequency must be positive")

    phase = np.clip(t * f, 0.0, 1.0)
    if ramp_up:
        return low + (high - low) * phase
    return high - (high - low) * phase

def wfconst(t, const):
    """
    Generate a constant waveform.

    Args:
        t (float): Time value (not used).
        const (float): The constant value to return.

    Returns:
        float: The constant value.
    """
    return const

class TesBiasWaveformProcess(pr.Process):
    """
    TES Bias Waveform Generator Process

    This class manages the generation of various waveforms for the TES bias lines.
    """

    def __init__(self, **kwargs):
        """
        Initialize the TES Bias Waveform Generator Process.

        Args:
            **kwargs: Additional keyword arguments passed to the parent class.
        """
        pr.Process.__init__(self, function=self._tesBiasWaveformWrap, **kwargs)

        self.add(pr.LocalVariable(name='SoftwareClock',
                                  value=1000.,
                                  units='Hz',
                                  mode='RW',
                                  description='Software update rate.'))

        self.add(pr.LocalVariable(
            name='BypassColTuneEnable',
            value=False,
            mode='RW',
            description='Write changed TES biases even when ColTuneEnable is false.'))

        self._waveformGeneratorCount = 0
        self._ensureWaveformGenerators(getattr(self, 'parent', None))

    def _getWaveformGeneratorCount(self, group):
        """
        Determine the number of TES bias waveform generators required for the
        attached group configuration.
        """
        if group is not None:
            tes_bias = getattr(group, 'TesBias', None)
            if tes_bias is not None:
                try:
                    return len(tes_bias.get())
                except TypeError:
                    pass

            column_map = getattr(group, 'ColumnMap', None)
            if column_map is not None:
                try:
                    return len(column_map.get())
                except TypeError:
                    pass

        return 8

    def _ensureWaveformGenerators(self, group):
        """
        Ensure that there is one waveform generator per TES bias entry.
        """
        required_count = self._getWaveformGeneratorCount(group)

        for i in range(self._waveformGeneratorCount, required_count):
            self.add(warm_tdm_api.tesBiasWaveformGenerator(
                name=f'tesBiasWaveformGenerator[{i}]'))

        self._waveformGeneratorCount = required_count

    def _tesBiasWaveformWrap(self):
        """
        Wrap the TES bias waveform generation process.
        """
        self._ensureWaveformGenerators(self.parent)
        tesBiasWaveform(group=self.parent, process=self)

def tesBiasWaveform(*, group, process=None):
    """
    Generate TES bias waveforms and update the TES bias values.

    Args:
        group (pr.Device): The parent device group.
        process (TesBiasWaveformProcess, optional): The TES bias waveform process instance.
    """
    print("TesBiasWaveformProcess Running.")

    # Remember initial biases
    orig_tes_bias = group.TesBias.get()

    # Prepare waveforms
    wfs = []

    num_generators = len(orig_tes_bias)

    enum0 = process.tesBiasWaveformGenerator[0].Mode.enum
    valid_modes = {'None', 'Sine', 'Square', 'Ramp', 'OneRamp'}
    modes = []
    for ii in range(num_generators):
        mode_value = process.tesBiasWaveformGenerator[ii].Mode.get()
        mode = enum0.get(mode_value)
        if mode is None or mode not in valid_modes:
            raise ValueError(
                f"Unsupported TES bias waveform mode for generator {ii}: "
                f"raw value={mode_value!r}, resolved mode={mode!r}. "
                f"Expected one of {sorted(valid_modes)}.")

        modes.append(mode)
        if mode == 'None':
            const = orig_tes_bias[ii]
            wfs.append(partial(wfconst, const=const))
        elif mode == 'Sine':
            f_hz = process.tesBiasWaveformGenerator[ii].Frequency.get()
            low_ua = process.tesBiasWaveformGenerator[ii].TESBiasLow.get()
            high_ua = process.tesBiasWaveformGenerator[ii].TESBiasHigh.get()
            wfs.append(partial(wfsin, f=f_hz, low=low_ua, high=high_ua))
        elif mode == 'Square':
            f_hz = process.tesBiasWaveformGenerator[ii].Frequency.get()
            low_ua = process.tesBiasWaveformGenerator[ii].TESBiasLow.get()
            high_ua = process.tesBiasWaveformGenerator[ii].TESBiasHigh.get()
            wfs.append(partial(wfstep, f=f_hz, low=low_ua, high=high_ua))
        elif mode in {'Ramp', 'OneRamp'}:
            f_hz = process.tesBiasWaveformGenerator[ii].Frequency.get()
            low_ua = process.tesBiasWaveformGenerator[ii].TESBiasLow.get()
            high_ua = process.tesBiasWaveformGenerator[ii].TESBiasHigh.get()
            ramp_up = process.tesBiasWaveformGenerator[ii].RampUp.get()
            ramp_function = wframp if mode == 'Ramp' else wfoneramp
            wfs.append(partial(
                ramp_function, f=f_hz, low=low_ua, high=high_ua,
                ramp_up=ramp_up))
        else:
            raise ValueError(
                f"Unhandled TES bias waveform mode for generator {ii}: {mode!r}")

    if len(wfs) != len(orig_tes_bias):
        raise ValueError(
            f"Generated {len(wfs)} waveform functions for "
            f"{len(orig_tes_bias)} TES bias entries.")
    # If none of the generators are configured, print error and stop
    if all(mode == 'None' for mode in modes):
        print(f"All generators configured for 'None', nothing to do. Stopping TesBiasWaveformProcess.")
        return

    # Play waveforms
    new_tes_bias = orig_tes_bias.copy()
    last_tes_bias = orig_tes_bias.copy()
    clk_hz = process.SoftwareClock.get()
    if not np.isfinite(clk_hz) or clk_hz <= 0:
        raise ValueError("SoftwareClock must be finite and positive")
    dt = 1. / clk_hz
    t0 = time.monotonic()
    counter = 0

    def set_direct_bias_indices(values, indices):
        for index in indices:
            physical_column = group.config.columnMap[index]
            group.HardwareGroup.ColumnBoard[
                physical_column.board
            ].TesBias.BiasCurrent[physical_column.channel].set(values[index])

    while True:
        step_t = counter * dt
        t = time.monotonic()
        # No rest for the wicked
        while t - t0 < step_t:
            time.sleep(0.000010) # 10 us delay to reduce cpu usage 
            t = time.monotonic()

        new_tes_bias = np.array([wf(t - t0) for wf in wfs])
        if not np.allclose(new_tes_bias, last_tes_bias):
            if process.BypassColTuneEnable.get():
                changed_indices = np.flatnonzero(
                    ~np.isclose(new_tes_bias, last_tes_bias))
                set_direct_bias_indices(new_tes_bias, changed_indices)
            else:
                group.TesBias.set(new_tes_bias)
            last_tes_bias = new_tes_bias.copy()

        # Check for stopped process
        if process is not None and process._runEn == False:
            print(f'TesBiasWaveformProcess stopped, returning TES biases to original values')
            if process.BypassColTuneEnable.get():
                changed_indices = np.flatnonzero(
                    ~np.isclose(orig_tes_bias, last_tes_bias))
                set_direct_bias_indices(orig_tes_bias, changed_indices)
            else:
                group.TesBias.set(orig_tes_bias)
            break

        counter += 1

class tesBiasWaveformGenerator(pr.Device):
    """
    TES Bias Waveform Generator

    This class provides a way to configure the waveform generation for a single TES bias line.
    """

    def __init__(self, **kwargs):
        """
        Initialize the TES Bias Waveform Generator.

        Args:
            **kwargs: Additional keyword arguments passed to the parent class.
        """
        super().__init__(**kwargs)
        self.add(pr.LocalVariable(
            name='Mode',
            value=0,
            mode='RW',
            enum={
                0: 'None',
                1: 'Square',
                2: 'Sine',
                3: 'Ramp',
                4: 'OneRamp',}))

        self.add(pr.LocalVariable(
            name='RampUp',
            value=False,
            mode='RW',
            description='Ramp from TESBiasLow to TESBiasHigh instead of downward.'))

        self.add(pr.LocalVariable(name='Frequency',
                                  value=1.0,
                                  units='Hz',
                                  mode='RW',
                                  description='Frequency of waveform, or inverse ramp duration for OneRamp.'))

        self.add(pr.LocalVariable(name='TESBiasLow',
                                  value=0,
                                  units='uA',
                                  mode='RW',
                                  description='Low-level value of waveform generated on TES bias line.'))

        self.add(pr.LocalVariable(name='TESBiasHigh',
                                  value=1,
                                  units='uA',
                                  mode='RW',
                                  description='High-level value of waveform generated on TES bias line.'))
