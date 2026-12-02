##
## Offline analysis + plotting for the operations layer.
##
## THREE DISTINCT DATA MODELS live here -- deliberately, because they come from
## different streams. Each function operates on ONE of them; check which before
## use:
##
##   1. Readout stream (channel 9, DataWriter .dat): per-channel SQ1FB values
##      indexed data[col][row], loaded via StreamData. This is the tuned/servoed
##      MUX readout. Functions: plot_stream_data, analyze_pair (and the
##      channel_timeseries/compute_asd/expand_channels helpers). Units come from
##      the file's embedded config via unit_conversions (fs, sq1fb_to_pA).
##
##   2. Raw ADC waveform captures (.npy from WaveformCaptureReceiver): the raw
##      digitized SA-amp waveform, structured data.item()[col]['V@AmpIn'].
##      Function: get_mean_raw_asd, which reads an index file of .npy paths.
##      This is the pre-readout scope-style capture; its sample rate is the ADC
##      clock (fsamp default 125 MHz), NOT the row-mux readout rate.
##
##   3. PID-debug stream (channels 0-7, same DataWriter .dat): per-(col,row)
##      servo diagnostics pid[col][row][field] (accumError, sumAccumError,
##      pidResult, sq1FbEnd, numFluxJumps, baseline, ...), loaded via
##      PidDebugData (from the same StreamReader pass as model 1). Present only
##      when AdcDsp[col].PidDebugEnable was set during the run. Function:
##      plot_pid_debug. The natural x-axis is readoutCount (per-visit index).
##
## Mixing them (e.g. feeding a raw .npy path to plot_stream_data) will not work
## -- they have different shapes, rates, and units.

from .data import StreamData, PidDebugData
from .channels import get_row_col
from .unit_conversions import resolve_fs, resolve_sq1fb_to_pA

import os
import math
import re
import warnings
import numpy as np
import matplotlib.pylab as plt
import matplotlib.colors as mcolors
from itertools import cycle
from scipy import signal, optimize


def add_channel_legend(ax):
    """
    Add a compact legend to ax, grouping entries by column (c#).

    Each column gets its own legend column, with rows listed top-to-bottom in
    ascending order. Font size is reduced iteratively until the legend fits
    within half the figure width and a third of the figure height.

    Args:
        ax (matplotlib.axes.Axes): Axes whose labeled artists will be included.

    Returns:
        matplotlib.legend.Legend: The created legend object.
    """
    handles, labels = ax.get_legend_handles_labels()

    # Group handles by column string (e.g. 'c0'), preserving all rows for each
    col_groups = {}
    for handle, label in zip(handles, labels):
        col = label[:label.index('r')]  # e.g. 'c0' from 'c0r5'
        if col not in col_groups:
            col_groups[col] = []
        col_groups[col].append((handle, label))

    # Sort columns and their rows numerically
    col_groups = {k: sorted(v, key=lambda x: int(x[1][x[1].index('r')+1:]))
                  for k, v in sorted(col_groups.items(), key=lambda x: int(x[0][1:]))}

    groups = list(col_groups.values())
    ncols = len(groups)
    nrows = max(len(g) for g in groups)

    # Pad shorter column groups with invisible entries so the grid is rectangular
    empty_handle = ax.plot([], [], alpha=0)[0]
    padded = [g + [(empty_handle, '')] * (nrows - len(g)) for g in groups]

    # Flatten column-by-column: matplotlib fills top-to-bottom, so this gives
    # the visual layout c0r0, c0r1, ... | c1r0, c1r1, ...
    ordered = [entry for col in padded for entry in col]
    ordered_handles, ordered_labels = zip(*ordered)

    legend = ax.legend(ordered_handles, ordered_labels, ncol=ncols)

    # Shrink font until legend fits within half-width, third-height of the figure
    fig = ax.get_figure()
    fig.canvas.draw()  # required to compute legend bounding box
    fig_w, fig_h = fig.get_size_inches() * fig.dpi
    max_w, max_h = fig_w / 2, fig_h / 3

    font_size = legend.get_texts()[0].get_fontsize()
    while font_size > 1:
        bbox = legend.get_window_extent()
        if bbox.width <= max_w and bbox.height <= max_h:
            break
        font_size -= 0.5
        for text in legend.get_texts():
            text.set_fontsize(font_size)
        fig.canvas.draw()

    return legend


def make_color_cycle(n, cmap='turbo'):
    """
    Return an infinite color iterator with n visually distinct colors from a colormap.

    Colors are sampled uniformly across the full colormap range, so even large n
    gets maximum spread.

    Args:
        n (int): Number of distinct colors needed.
        cmap (str): Matplotlib colormap name. Default is 'turbo'.

    Returns:
        itertools.cycle: Infinite iterator of RGBA tuples.
    """
    cm = plt.get_cmap(cmap)
    # Sample evenly: for n=1 this gives the midpoint; for n>1 it spans 0..1
    colors = [cm(i / max(n - 1, 1)) for i in range(n)]
    return cycle(colors)


def expand_channels(pattern_str, data, exclude=None):
    """
    Expand a comma-delimited string of channel patterns into a sorted list of channel strings.

    Patterns support:
      - Explicit:  c0r0
      - Wildcard:  c*r0, c0r*, c*r*
      - Range:     c0-3r0, c0r2-5, c0-3r2-5
      - Mixed:     c*r0-3, c0-3r*

    Channels with missing or empty data are warned about for explicit requests
    and silently skipped for wildcards and ranges.

    Args:
        pattern_str (str): Comma-delimited channel patterns, e.g. 'c*r0,c0-3r*'.
        data (dict): Nested data dict where data[col][row] holds sample lists.
        exclude (str, optional): Comma-delimited patterns to exclude, using the
            same syntax. Applied after all inclusions are resolved.

    Returns:
        list: Deduplicated, sorted list of channel strings, e.g. ['c0r0', 'c0r1', ...].
    """
    pattern = re.compile(r'^c(\*|\d+-\d+|\d+)r(\*|\d+-\d+|\d+)$')
    results = set()

    def expand_spec(spec, available):
        """Expand a single col or row spec ('*', 'N-M', or 'N') to a list of indices.

        Args:
            spec (str): The spec string.
            available (list): Indices present in data for bounds-checking.

        Returns:
            tuple: (indices, is_explicit) — is_explicit is True only for a single 'N'.
        """
        if spec == '*':
            return list(available), False
        elif '-' in spec:
            a, b = sorted(int(x) for x in spec.split('-'))
            return list(range(a, b + 1)), False
        else:
            return [int(spec)], True

    # Columns that have at least one non-empty row of data
    available_cols = [c for c in data.keys() if any(data[c][r] for r in data[c].keys())]

    for pat in [p.strip() for p in pattern_str.split(',')]:
        m = pattern.match(pat)
        if not m:
            print(f"Warning: '{pat}' is not a valid channel pattern, skipping.")
            continue

        col_spec, row_spec = m.group(1), m.group(2)
        cols, col_explicit = expand_spec(col_spec, available_cols)

        for col in cols:
            if col not in data or not any(data[col][r] for r in data[col].keys()):
                if col_explicit:
                    print(f"Warning: column {col} has no data, skipping.")
                continue

            available_rows = [r for r in data[col].keys() if data[col][r]]
            rows, row_explicit = expand_spec(row_spec, available_rows)
            is_explicit = col_explicit and row_explicit

            for row in rows:
                if row not in data[col] or not data[col][row]:
                    if is_explicit:
                        print(f"Warning: c{col}r{row} has no data, skipping.")
                    continue
                results.add(f'c{col}r{row}')

    # Apply exclusions by recursively expanding the exclude pattern string
    if exclude is not None:
        results -= set(expand_channels(exclude, data))

    return sorted(results, key=lambda s: (int(s[1:s.index('r')]), int(s[s.index('r')+1:])))


def channel_timeseries(samples, fs, sq1fb_to_pA):
    """Build the calibrated time-domain series for one channel's raw samples.

    Args:
        samples (array-like): Raw streamed SQ1FB values for one channel.
        fs (float): Sample rate in Hz (sets the time axis).
        sq1fb_to_pA (float): SQ1FB -> pA conversion factor.

    Returns:
        dict with 't' (sec), 'y' (pA), 'y_ms' (mean-subtracted pA).
    """
    y = np.array(samples) * sq1fb_to_pA
    t = (1.0 / fs) * np.arange(len(y))
    return {'t': t, 'y': y, 'y_ms': y - np.mean(y)}


def compute_asd(y_ms, fs, nperseg=10):
    """Welch amplitude spectral density of a mean-subtracted series.

    Args:
        y_ms (array-like): Mean-subtracted signal.
        fs (float): Sample rate in Hz.
        nperseg (int): Number of Welch segments to divide the series into
            (more segments = smoother estimate, lower resolution).

    Returns:
        (freq, psd, asd): frequency axis (Hz), power spectral density, and
        amplitude spectral density (sqrt of psd).
    """
    welch_nperseg = max(1, int(len(y_ms) / nperseg))
    freq, psd = signal.welch(y_ms, nperseg=welch_nperseg, fs=fs)
    return freq, psd, np.sqrt(psd)


def _resolve_stream_data(stream_data):
    """Resolve the analysis functions' data argument to a StreamData instance.

    Accepts, in order of preference for scripting:
      - a ``StreamData`` instance     -> used directly (first-class path);
      - a file path str               -> loaded into a new ``StreamData``;
      - an int position               -> index into the retained registry
                                         (``-1`` = most recently loaded), the
                                         original notebook-convenience contract.
    """
    if isinstance(stream_data, StreamData):
        return stream_data
    if isinstance(stream_data, str):
        return StreamData(stream_data)
    return StreamData.get_by_position(stream_data)


def _resolve_pid_data(pid_data):
    """Resolve the plot_pid_debug data argument to a PidDebugData instance.

    Accepts a ``PidDebugData`` (used directly), a ``StreamData`` (wrapped via
    its already-decoded PID stream, no re-read), a file path str (loaded), or an
    int position into the PidDebugData registry (``-1`` = most recent).
    """
    if isinstance(pid_data, PidDebugData):
        return pid_data
    if isinstance(pid_data, StreamData):
        return pid_data.pid_data()
    if isinstance(pid_data, str):
        return PidDebugData(pid_data)
    return PidDebugData.get_by_position(pid_data)


def _resolve_fs_arg(fs, sd, col):
    """Pick fs: explicit caller value wins, else derive from the file config,
    else documented-literal fallback (with a one-time note per resolution)."""
    if fs is not None:
        return fs
    val, derived = resolve_fs(getattr(sd, 'config', {}), col=col)
    if not derived:
        print(f"Note: no fs in '{sd.file_name}' config; using default {val} Hz.")
    return val


def _resolve_sq1fb_arg(sq1fb_to_pA, sd, col):
    """Pick sq1fb_to_pA: explicit caller value wins, else derive from the file
    config for this column, else documented-literal fallback."""
    if sq1fb_to_pA is not None:
        return sq1fb_to_pA
    val, derived = resolve_sq1fb_to_pA(getattr(sd, 'config', {}), col)
    if not derived:
        print(f"Note: no SQ1FB->pA in '{sd.file_name}' config for col {col}; "
              f"using default {val}.")
    return val


def func_step_stitch(data, step=1000.0, loop_max=1000, verbose=False):
    """Return a copy with large discontinuities removed (display aid, not calibration).

    Threshold has the units of data, pA when called by the plotting helpers.
    Raw values and ASD inputs are preserved by those helpers.
    """
    result = np.asarray(data, dtype=float).copy()
    if result.ndim != 1 or not np.all(np.isfinite(result)):
        raise ValueError('Step stitching requires a finite one-dimensional array')
    if not np.isfinite(step) or step <= 0 or not isinstance(loop_max, int) or loop_max < 1:
        raise ValueError('step and loop_max must be positive')
    for _ in range(loop_max):
        if len(result) < 2:
            return result
        delta = np.diff(result)
        index = int(np.argmax(np.abs(delta)))
        if abs(delta[index]) < step:
            return result
        result[index + 1:] -= delta[index]
        if verbose:
            print(f'Stitched step at sample {index + 1}')
    if len(result) > 1 and np.any(np.abs(np.diff(result)) >= step):
        warnings.warn('Step stitching reached loop_max', RuntimeWarning, stacklevel=2)
    return result


def plot_IV_data(crstring, exclude=None, stream_data_id=-1, yoffset=2,
                 sq1fb_to_pA=None, step_stitch=False, fix_step_size=10000,
                 bias_source='channel'):
    """Plot detector response against channel-10 host-cache TES bias (uA).

    bias_source='channel' uses each observed channel's bias; 'reference' uses
    the explicitly selected reference median. Versions 0/1 retain their legacy
    implicit median fallback; version 2 leaves unobserved channel biases NaN.
    Supports original UIUC files and versioned observations. Missing
    bias is NaN and remains a gap; no time interpolation is performed. Returned
    response is pA, display is nA, and bias is aligned to each detector sample.
    This host observation is not a measurement of acquisition-time TES current.
    """
    sd = _resolve_stream_data(stream_data_id)
    channels = expand_channels(crstring, sd.data, exclude)
    if not channels:
        raise ValueError('No matching readout channels')
    if bias_source not in ('channel', 'reference'):
        raise ValueError("bias_source must be 'channel' or 'reference'")
    biases = sd.iv_bias if bias_source == 'channel' else sd.iv_reference_bias
    if not biases:
        raise ValueError('File has no aligned IV bias metadata')
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.set_title(sd.file_name)
    results = {}
    for i, channel in enumerate(channels):
        col, row = get_row_col(channel)
        y = np.asarray(sd.data[col][row], dtype=float) * _resolve_sq1fb_arg(sq1fb_to_pA, sd, col)
        bias = np.asarray(biases.get(col, {}).get(row, []), dtype=float)
        if len(bias) != len(y):
            raise ValueError(f'IV bias/sample length mismatch for {channel}')
        if not np.any(np.isfinite(bias)):
            hint = ("; choose bias_source='reference' to use the selected reference median"
                    if bias_source == 'channel' else '')
            raise ValueError(f'No {bias_source} bias observations for {channel}{hint}')
        centered = y - np.mean(y)
        display = func_step_stitch(centered, fix_step_size) if step_stitch else centered.copy()
        display -= np.mean(display)
        results[channel] = dict(y=y, y_ms=centered, bias=bias, y_display=display, bias_source=bias_source)
        ax.plot(bias, display / 1e3 - i * yoffset, label=channel)
    label = 'Reference TES' if bias_source == 'reference' else 'TES'
    ax.set_xlabel(f'{label} bias host-cache observation (uA)')
    ax.set_ylabel('TES current equivalent (nA)')
    ax.legend()
    fig.tight_layout()
    return results, sd


def plot_stream_data(crstring, exclude=None, stream_data_id=-1, yoffset=2, nperseg=10,
                     fs=None, sq1fb_to_pA=None, step_stitch=False, fix_step_size=10000):
    """
    Plot time-domain waveforms and frequency-domain ASDs for stream data channels.

    Produces a two-panel figure: left panel shows mean-subtracted waveforms offset
    vertically by yoffset; right panel shows Welch-estimated amplitude spectral
    densities (ASD) on a log-log scale.

    Args:
        crstring (str): Channel pattern string, e.g. 'c*r*' or 'c0r0-5,c1r*'.
            See expand_channels() for full syntax.
        exclude (str, optional): Channel patterns to exclude. Same syntax as crstring.
        stream_data_id: which stream data to plot. A ``StreamData`` instance or a
            file path (both first-class, best for scripts/batch), or an int
            position into the retained registry (``-1`` = most recently loaded),
            the notebook-convenience default.
        yoffset (float): Vertical separation between waveforms in the time plot (nA).
            Default is 2.
        nperseg (int): Welch method divides the time series into this many segments.
            Default is 10.
        fs (float): Sampling frequency in Hz. Default None -> derived from the
            file's tree config (TimingTx.DaqReadoutRate), falling back to the
            documented DEFAULT_FS if the file has no config.
        sq1fb_to_pA (float): Conversion from raw SQ1FB (DAC code) to pA. Default
            None -> derived per-column from the file's config
            (SQ1FbAmp.CurrentPerLsb x 1e6), falling back to DEFAULT_SQ1FB_TO_PA.

    Returns:
        dict: Results keyed by channel string. Each entry contains:
            't'    (ndarray): Time axis in seconds.
            'y'    (ndarray): Raw signal in pA.
            'y_ms' (ndarray): Mean-subtracted signal in pA.
            'freq' (ndarray): Frequency axis in Hz.
            'psd'  (ndarray): Power spectral density in pA²/Hz.
            'asd'  (ndarray): Amplitude spectral density in pA/√Hz.

    Raises:
        ValueError: If no channels match crstring after applying exclusions.
    """
    sd = _resolve_stream_data(stream_data_id)
    data = sd.data
    results = {}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 8))
    plt.suptitle(sd.file_name, fontsize=18)

    crs = expand_channels(crstring, data, exclude)
    if not crs:
        raise ValueError(f"No channels found matching '{crstring}' (exclude={exclude})")

    # Resolve unit-conversion factors: use caller overrides if given, else derive
    # from the file's embedded tree config, else documented-literal fallback.
    # sq1fb_to_pA is per-column (front-end); fs is shared. See unit_conversions.py.
    fs_val = _resolve_fs_arg(fs, sd, get_row_col(crs[0])[0])

    # --- Time domain ---
    color_cycle = make_color_cycle(len(crs))
    ylens = []
    sq1fb_used = {}
    for idx, cr in enumerate(crs):
        col, row = get_row_col(cr)
        sq1fb = _resolve_sq1fb_arg(sq1fb_to_pA, sd, col)
        sq1fb_used[cr] = sq1fb
        ts = channel_timeseries(data[col][row], fs_val, sq1fb)
        results[cr] = ts
        ylens.append(len(ts['y']))
        # Offset each channel vertically so waveforms don't overlap
        display = func_step_stitch(ts['y_ms'], fix_step_size) if step_stitch else ts['y_ms'].copy()
        display -= np.mean(display)
        ts['y_display'] = display
        ax1.plot(ts['t'], (display / 1.e3 - idx * yoffset),
                 alpha=1.0, color=next(color_cycle), label=f'{cr}')

    if len(np.unique(ylens)) != 1:
        print("Warning: some channels had different numbers of samples.")
    else:
        print(f"{np.unique(ylens)[0]} samples on all plotted channels.")

    ax1.set_xlabel('Time (sec)', fontsize=14)
    _sq1fb_label = f'{sq1fb_used[crs[0]]:.1f}'
    if len(set(sq1fb_used.values())) > 1:
        _sq1fb_label += ',...'  # per-column values differ across plotted channels
    ax1.set_ylabel(r'TES Current Eq. (nA) [SQ1FB$\rightarrow$pA=' + _sq1fb_label + ']', fontsize=14)
    ax1.set_xlim(np.min(results[crs[0]]['t']), np.max(results[crs[0]]['t']))

    # --- Frequency domain ---
    color_cycle = make_color_cycle(len(crs))
    for cr in crs:
        # nperseg sets the number of Welch segments; more segments = smoother but lower resolution
        results[cr]['freq'], results[cr]['psd'], results[cr]['asd'] = compute_asd(
            results[cr]['y_ms'], fs_val, nperseg=nperseg)
        ax2.loglog(results[cr]['freq'], results[cr]['asd'],
                   alpha=0.8, label=f'{cr}', color=next(color_cycle))

    ax2.set_ylabel(r'TES Current Eq. ASD (pA$/\sqrt{Hz}$)', fontsize=16)
    ax2.set_xlabel('Frequency (Hz)', fontsize=14)
    # Lower x limit: ~2 full cycles fit in the time span; upper: Nyquist
    tspan = np.max(results[crs[0]]['t']) - np.min(results[crs[0]]['t'])
    ax2.set_xlim(2 / tspan, fs_val / 2)

    add_channel_legend(ax2)
    plt.tight_layout()

    return results


def analyze_pair(cr1, cr2, stream_data_id=-1, yoffset=2, nperseg=10, fs=None, sq1fb_to_pA=None,
                 do_fit=False, fit_freq_min=0.02, fit_freq_max=50, show_unfiltered=True, filter_f3db_hz=1,
                 p0=[125., 0.5, 0.1], bounds_low=[0., 0., 0.], bounds_high=[np.inf, np.inf, np.inf]):
    """
    Analyze and plot two stream data channels: time domain and ASD.

    Produces a two-panel figure. Left panel shows raw and low-pass filtered
    waveforms for cr1 and cr2, plus their difference divided by √2. Right panel
    shows the ASD for each channel, their difference ASD, and the mean ASD,
    with an optional noise model fit.

    Args:
        cr1 (str): First channel, e.g. 'c0r5'.
        cr2 (str): Second channel, e.g. 'c0r6'.
        stream_data_id: which stream data to analyze. A ``StreamData`` instance
            or a file path (first-class), or an int position into the retained
            registry (``-1`` = most recently loaded). Default -1.
        yoffset (float): Vertical offset between waveforms in the time plot (nA). Default 2.
        nperseg (int): Number of Welch segments. Default 10.
        fs (float): Sampling frequency in Hz. Default None -> derived from the
            file's tree config (TimingTx.DaqReadoutRate), falling back to the
            documented DEFAULT_FS if the file has no config.
        sq1fb_to_pA (float): SQ1FB-to-pA conversion. Default None -> derived
            per-column from the file's config (SQ1FbAmp.CurrentPerLsb x 1e6),
            falling back to the documented DEFAULT_SQ1FB_TO_PA.
        do_fit (bool): Fit a 1/f + white noise model to the mean ASD. Default False.
        fit_freq_min (float): Lower frequency bound for the noise model fit in Hz. Default 0.02.
        fit_freq_max (float): Upper frequency bound for the noise model fit in Hz. Default 50.
        show_unfiltered (bool): Overlay unfiltered waveforms at half opacity. Default True.
        filter_f3db_hz (float): 3 dB cutoff of the low-pass filter in Hz. Default 1.
        p0 (list): Initial guess for noise model [white_level, n, f_knee]. Default [125, 0.5, 0.1].
        bounds_low (list): Lower bounds for noise model fit. Default [0, 0, 0].
        bounds_high (list): Upper bounds for noise model fit. Default [inf, inf, inf].

    Returns:
        dict: Results keyed by channel string. Each entry contains:
            't', 'y', 'y_ms', 'y_ms_filt', 'freq', 'psd', 'asd'.
            If do_fit=True, also includes fit parameters in the plot label.
    """
    sd = _resolve_stream_data(stream_data_id)
    data = sd.data

    # Resolve unit conversions: caller override wins, else derive from file config,
    # else documented-literal fallback. fs is shared (resolve from cr1's column).
    fs_val = _resolve_fs_arg(fs, sd, get_row_col(cr1)[0])

    # Design a 1st-order Butterworth low-pass filter for the time-domain display
    b, a = signal.butter(N=1, Wn=filter_f3db_hz, btype='low', fs=fs_val)
    zi = signal.lfilter_zi(b, a)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))
    plt.suptitle(sd.file_name, fontsize=18)
    # Use the default color cycle (only 2-3 traces so no need for make_color_cycle)
    color_cycle = plt.rcParams['axes.prop_cycle'].by_key()['color']
    results = {}

    sq1fb_used = {}
    for idx, cr in enumerate([cr1, cr2]):
        col, row = get_row_col(cr)
        sq1fb = _resolve_sq1fb_arg(sq1fb_to_pA, sd, col)
        sq1fb_used[cr] = sq1fb
        ts = channel_timeseries(data[col][row], fs_val, sq1fb)
        results[cr] = ts
        print(f"{cr} : len(y) = {len(ts['y'])}")
        # Apply low-pass filter with correct initial conditions to avoid edge transients
        results[cr]['y_ms_filt'] = signal.lfilter(b, a, results[cr]['y_ms'],
                                                   zi=zi * results[cr]['y_ms'][0])[0]
        if show_unfiltered:
            ax1.plot(results[cr]['t'], (results[cr]['y_ms'] / 1.e3 - idx * yoffset),
                     alpha=0.5, color=color_cycle[idx], label=f'{cr}')
        ax1.plot(results[cr]['t'], (results[cr]['y_ms_filt'] / 1.e3 - idx * yoffset),
                 alpha=1.0, color=color_cycle[idx], label=f'{cr}')

    # Difference channel: divided by sqrt(2) so uncorrelated noise reads as single-channel level
    if show_unfiltered:
        ax1.plot(results[cr1]['t'],
                 (results[cr2]['y_ms'] / 1.e3 - results[cr1]['y_ms'] / 1.e3) / np.sqrt(2) - (idx + 1) * yoffset,
                 alpha=0.5, color=color_cycle[idx + 1], label=f'{cr2}-{cr1}')
    ax1.plot(results[cr1]['t'],
             (results[cr2]['y_ms_filt'] / 1.e3 - results[cr1]['y_ms_filt'] / 1.e3) / np.sqrt(2) - (idx + 1) * yoffset,
             alpha=1.0, color=color_cycle[idx + 1], label=f'{cr2}-{cr1}')

    ax1.set_xlabel('Time (sec)', fontsize=14)
    _sq1fb_label = f'{sq1fb_used[cr1]:.1f}'
    if sq1fb_used[cr1] != sq1fb_used[cr2]:
        _sq1fb_label += f',{sq1fb_used[cr2]:.1f}'  # per-column values differ
    ax1.set_ylabel(r'TES Current Eq. (nA) [SQ1FB$\rightarrow$pA=' + _sq1fb_label + ']', fontsize=14)

    # --- Frequency domain ---
    for idx, cr in enumerate([cr1, cr2]):
        results[cr]['freq'], results[cr]['psd'], results[cr]['asd'] = compute_asd(
            results[cr]['y_ms'], fs_val, nperseg=nperseg)
        ax2.loglog(results[cr]['freq'], results[cr]['asd'],
                   alpha=0.8, label=f'{cr}', color=color_cycle[idx])

    # Difference ASD: divide by sqrt(2) for same normalization as time domain
    y_ms_diff = results[cr2]['y_ms'] - results[cr1]['y_ms']
    freq_diff, pxx_diff, _ = compute_asd(y_ms_diff, fs_val, nperseg=nperseg)
    asd_diff = np.sqrt(pxx_diff) / np.sqrt(2)
    ax2.loglog(freq_diff, asd_diff, alpha=0.5,
               label=f'({cr2}-{cr1})' + r'$/{\sqrt{2}}$', color=color_cycle[idx + 1])

    # Mean ASD across the two channels
    asd_mean = np.mean(np.stack([results[cr1]['asd'], results[cr2]['asd']], axis=0), axis=0)
    ax2.loglog(results[cr1]['freq'], asd_mean,
               c=color_cycle[idx + 2], label='mean asd', alpha=0.5)

    # Optional: fit a 1/f^n + white noise model to the mean ASD
    if do_fit:
        fridx = np.where((results[cr1]['freq'] > fit_freq_min) & (results[cr1]['freq'] < fit_freq_max))
        freq_fr = results[cr1]['freq'][fridx]
        asd_fit_fr = asd_mean[fridx]
        bounds = (bounds_low, bounds_high)
        popt, pcov = optimize.curve_fit(simple_noise_model, freq_fr, asd_fit_fr, p0=p0, bounds=bounds)
        wl, n, f_knee = popt
        ax2.loglog(results[cr1]['freq'], simple_noise_model(results[cr1]['freq'], *popt),
                   color=color_cycle[idx + 2], ls='--', lw=3,
                   label=(f'fit white-noise level = {wl:.2f}' +
                          r' pA/$\sqrt{Hz}$,' +
                          f' n = {n:.2f}' +
                          r', f$_{knee}$ = ' + f'{f_knee:.2f} Hz'))

    ax2.set_ylabel(r'TES Current Eq. ASD (pA$/\sqrt{Hz}$)', fontsize=16)
    ax2.set_xlabel('Frequency (Hz)', fontsize=14)
    ax2.set_xlim(np.min(results[cr1]['freq']), fs_val / 2)

    legend_font_size = 8 if do_fit else 12
    ax2.legend(loc='lower left', fontsize=legend_font_size)

    plt.tight_layout()
    return results


def simple_noise_model(freq, wl, n, f_knee):
    """
    1/f^n + white noise model for TES current noise ASD.

    Models the ASD as the sum of a white noise floor and a 1/f^n component
    that equals the white noise level at f_knee:

        ASD(f) = wl * (f_knee/f)^n + wl

    TODO: extend to include the DDS downsample filter transfer function.

    Args:
        freq (array-like): Frequency axis in Hz.
        wl (float): White noise level in pA/√Hz.
        n (float): Exponent of the 1/f component.
        f_knee (float): Knee frequency in Hz where 1/f == white noise level.

    Returns:
        ndarray: Model ASD in pA/√Hz.
    """
    A = wl * (f_knee ** n)  # amplitude of 1/f component
    return A / (freq ** n) + wl


def get_mean_raw_asd(col, idxpath, fsamp=125e6):
    """
    Compute the mean ASD across a set of raw waveform captures for one column.

    DATA MODEL: this is the RAW ADC path (data model #2, see module docstring) --
    it reads ``.npy`` waveform captures (``data.item()[col]['V@AmpIn']``, volts at
    the SA-amp input), NOT the channel-9 StreamData readout. Its rate is the ADC
    clock ``fsamp``, not the row-mux readout rate. Produced by multi_raw()/the
    WaveformCaptureReceiver, indexed by the text file multi_raw() writes.

    Reads file paths from an index file (one per line), loads each waveform,
    computes its periodogram, and averages the ASDs.

    Args:
        col (int): Column index to extract from each waveform file.
        idxpath (str): Path to the index file listing waveform .npy file paths.
        fsamp (float): ADC sampling rate in Hz. Default is 125e6 (125 MHz).

    Returns:
        tuple:
            freqs (ndarray): Frequency axis in Hz.
            mean_asd (ndarray): Mean ASD in V/√Hz.
            rms (float): RMS of the mean ASD (integral under the ASD curve).
    """
    datafiles = []
    asds = []

    # Read waveform file paths from the index file
    with open(idxpath, 'r') as file:
        for line in file:
            datafiles.append(line.strip())

    for datafile in datafiles:
        data = np.load(datafile, allow_pickle=True)
        vampin = data.item()[col]['V@AmpIn'][0]
        # Periodogram of mean-subtracted waveform gives the single-sided PSD
        freqs, Pxx_den = signal.periodogram(vampin - np.mean(vampin), fsamp, scaling='density')
        asds.append(np.sqrt(Pxx_den))

    mean_asd = np.mean(np.array(asds), axis=0)

    # RMS = sqrt of integral of PSD = sqrt(sum(ASD^2 * df))
    rms = np.sqrt(np.sum(mean_asd * mean_asd) * np.median(np.diff(freqs)))

    return freqs, mean_asd, rms


def plot_sq1curves(sq1tuneOutput, cols, rows, row_names=None,
                   compact_plot=False, figname=None):
    """Plot SQ1 curves, optionally one grid per column with named rows.

    Input rows index the tuning result, which follows the tuning row order.
    Supply row_names to display physical/logical labels without reindexing it.
    Compact plots are saved only when figname is provided, as
    sq1_tune_col_<column>_<figname>.png (the UIUC naming convention).
    """
    rows = list(rows)
    cols = list(cols)
    labels = [f'Row {row}' for row in rows] if row_names is None else list(row_names)
    if len(labels) != len(rows):
        raise ValueError('row_names must have one label per requested row')
    if not rows or not cols:
        raise ValueError('Select at least one row and column')

    def draw(ax, curve, col, label):
        ax.set_title(f'Column {col} {label}')
        for bidx, bias in enumerate(curve['biasValues']):
            linewidth = 2.0 if bidx == curve['bestIndex'] else 1.0
            peak = curve['peaks'][bidx]
            phi = curve['phinots'][bidx]
            line, = ax.plot(curve['xValues'], curve['curves'][bidx],
                            label=f'{bias:1.3f} - P-P: {peak:1.3f} - phi: {phi:.2f}',
                            linewidth=linewidth)
            ax.plot(*curve['highPoints'][bidx], '^', color=line.get_color())
            ax.plot(*curve['lowPoints'][bidx], 'v', color=line.get_color())
        ax.plot(curve['xOut'], curve['yOut'], 's', label='Tune Point')
        ax.axhline(curve['yOut'], linestyle='--')
        ax.axvline(curve['xOut'], linestyle='--')
        ax.set_xlabel('SQ1 FB (uA)')
        ax.set_ylabel('SA FB (uA)')
        ax.legend(fontsize=8)
        ax.grid(True)

    for col in cols:
        if compact_plot:
            ncols = min(4, len(rows))
            nrows = math.ceil(len(rows) / ncols)
            fig, axes = plt.subplots(nrows, ncols, squeeze=False,
                                     figsize=(5 * ncols, 4 * nrows))
            for ax, row, label in zip(axes.flat, rows, labels):
                draw(ax, sq1tuneOutput[row][col], col, label)
            for ax in list(axes.flat)[len(rows):]:
                ax.set_visible(False)
            fig.tight_layout()
            if figname is not None:
                fig.savefig(f'sq1_tune_col_{col}_{figname}.png')
            plt.show()
        else:
            for row, label in zip(rows, labels):
                fig, ax = plt.subplots(figsize=(20, 10))
                draw(ax, sq1tuneOutput[row][col], col, label)
                fig.tight_layout()
                plt.show()


def plot_pid_debug(crstring, field='accumError', exclude=None, pid_data_id=-1,
                   yoffset=0, ax=None):
    """Plot a PID-debug field timeseries for the requested channels (data model #3).

    Reads the per-(col,row) PID-debug stream (channels 0-7; see the module
    docstring and warm_tdm._DataFormats.PID_DEBUG_FIELDS) and plots one field
    versus readout index -- the servo-diagnostics counterpart to
    plot_stream_data. Use for watching accumError/pidResult/flux-jumps evolve
    while a lock settles.

    Args:
        crstring (str): channel pattern, e.g. 'c*r*' or 'c0r0-5,c1r*' (same
            expand_channels() syntax as plot_stream_data).
        field (str): which PID field to plot (default 'accumError'). Must be one
            of the decoded PID_DEBUG_FIELDS.
        exclude (str, optional): channel patterns to exclude.
        pid_data_id: a PidDebugData, a StreamData (wrapped, no re-read), a file
            path, or an int position into the PidDebugData registry (-1 = most
            recent). Default -1.
        yoffset (float): vertical offset between channels (0 = overplot).
        ax (matplotlib Axes, optional): plot target; a new figure is made if None.

    Returns:
        dict: results keyed by channel string, each {'x': readout index array,
            'y': field value array}.

    Raises:
        ValueError: if no channels match, or `field` is not a decoded PID field.
    """
    pd_obj = _resolve_pid_data(pid_data_id)
    pid = pd_obj.pid

    # expand_channels expects a data[col][row]->truthy-list shape; adapt the
    # pid[col][row][field] dict to that so the same pattern DSL applies.
    shaped = {col: {row: (fields.get(field) or [])
                    for row, fields in rows.items()}
              for col, rows in pid.items()}
    crs = expand_channels(crstring, shaped, exclude)
    if not crs:
        raise ValueError(
            f"No PID-debug channels found matching '{crstring}' (exclude="
            f"{exclude}); is field '{field}' present and PidDebugEnable was on?")

    if ax is None:
        fig, ax = plt.subplots(figsize=(12, 6))
        ax.set_title(f"PID debug: {field} ({pd_obj.file_name})")

    results = {}
    color_cycle = make_color_cycle(len(crs))
    for idx, cr in enumerate(crs):
        col, row = get_row_col(cr)
        y = np.array(pid[col][row][field])
        x = np.arange(len(y))
        results[cr] = {'x': x, 'y': y}
        ax.plot(x, y - idx * yoffset, color=next(color_cycle), label=cr)

    ax.set_xlabel('Readout index', fontsize=14)
    ax.set_ylabel(field, fontsize=14)
    add_channel_legend(ax)
    plt.tight_layout()
    return results


#def plot_timing(waveform_filename, stack_on=None, align_on=None):
#    """Plot raw waveform data overplotted by row period, for timing verification."""
#    if not os.path.exists(waveform_filename):
#        print(f"Error: waveform file '{waveform_filename}' not found.")
#        return
#
#    waveform = np.load(waveform_filename, allow_pickle=True)
#
#    # Assumes ColumnBoard[0] is connected and in control
#    cb = session.cbs[0]
#    RowPeriodCycles = cb.WarmTdmCore.Timing.TimingTx.RowPeriodCycles.value()
#    WaveformCaptureTime = cb.WarmTdmCore.Timing.TimingTx.WaveformCaptureTime.value()
#    NumRows = len(r.Group.RowReadoutOrder.get())
#
#    plt.figure()
#    vin_uV = waveform.item()[col]['V@AmpIn'][0] * 1.e6
#    ts_us = (np.arange(len(vin_uV)) + WaveformCaptureTime) * (1. / fadc) * 1e6
#    row_period_us = (1. / fadc) * 1e6 * RowPeriodCycles
#
#    # Overplot each array visit aligned to the start of its row period
#    for array_visit in range(int((np.max(ts_us) - np.min(ts_us)) / (row_period_us * NumRows))):
#        idxs = np.where(
#            (ts_us - (array_visit * row_period_us * NumRows) >= 0) &
#            ((ts_us - (array_visit * row_period_us * NumRows)) < row_period_us * NumRows)
#        )[0]
#        plt.plot(ts_us[idxs] - (array_visit * row_period_us * NumRows), vin_uV[idxs])
#
#    plt.xlim(0, row_period_us * NumRows)
#    plt.title(f'col{col}')
#    plt.xlabel('Time ($\mu$sec)')
#    plt.ylabel('V@AmpIn ($\mu$V)')
