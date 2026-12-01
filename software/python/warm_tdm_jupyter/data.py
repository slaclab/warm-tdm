from .client import Client
from .streamreader import StreamReader

import os
import time
import numpy as np #only used for the take_IV function Sho added

class StreamData:
    """
    A class that manages the loading and caching of stream data from files.

    This class represents a single stream data file and its associated data. When an
    instance of this class is created, it attempts to load the data from the specified
    file path. If the file is not found, it raises a `FileNotFoundError`. The loaded
    data is stored in the `data` attribute of the instance.

    The class maintains a list of all created instances, allowing for easy retrieval
    of instances by their index or file name.

    Attributes:
        _instances (list): A list of all created `StreamData` instances.
        index (int): The index of the instance in the `_instances` list.
        file_path (str): The full path to the stream data file.
        file_name (str): The name of the stream data file.
        data (numpy.ndarray): The loaded stream data, or `None` if the file was not found.
        iv_bias_current_frames (list): TES bias records aligned to retained readout frames;
            missing interior records are interpolated.
        tes_biases (list): One TES bias value per retained readout frame.

    Methods:
        load_data(): Loads the stream data from the file specified by `file_path`.
        get_by_index(index): Retrieves a `StreamData` instance by its index.
        get_by_file_name(file_name): Retrieves a `StreamData` instance by its file name.
    """
    _instances = []

    def __init__(self, file_path):
        self.index = len(StreamData._instances)
        self.file_path = file_path
        self.file_name = os.path.basename(self.file_path)
        self.iv_bias_current_frames = []
        self.tes_biases = []

        # Try to load the data from the file
        if os.path.exists(self.file_path):
            self.load_data()
        elif self.file_path:
            raise FileNotFoundError(f"File '{self.file_path}' does not exist.")
        else:
            self.data = None

        # Add the instance to the _instances list
        StreamData._instances.append(self)

    def load_data(self):
        """
        Loads the stream data from the file specified by `file_path`.
        """
        sr = StreamReader()
        sr.readStream(self.file_path)
        self.data = sr.data
        self.iv_bias_current_frames = sr.iv_bias_current_frames
        self.tes_biases = [
            frame['tes_bias']
            for frame in self.iv_bias_current_frames
            if 'tes_bias' in frame
        ]

    def __repr__(self):
        return f"<StreamData(index={self.index}, file_path='{self.file_path}', file_name='{self.file_name}')>"

    @classmethod
    def get_by_index(cls, index):
        """
        Retrieve a `StreamData` instance by its index.

        Args:
            index (int): The index of the `StreamData` instance to retrieve.

        Returns:
            StreamData: The `StreamData` instance with the specified index.
        """
        return cls._instances[index]

    @classmethod
    def get_by_file_name(cls, file_name):
        """
        Retrieve a `StreamData` instance by its file name.

        Args:
            file_name (str): The file name of the `StreamData` instance to retrieve.

        Returns:
            StreamData: The `StreamData` instance with the specified file name.

        Raises:
            ValueError: If no `StreamData` instance is found with the specified file name.
        """
        for obj in cls._instances:
            if obj.file_name == file_name:
                return obj
        raise ValueError(f"No StreamData instance found with file name '{file_name}'")

# Need to add outputdir=None feature
def take_raw(col, outputdir=None, synch=False, fadc=125e6, decimation=0,
             check_delay_sec=0.1, timeout_sec=90.0):
    """
    Capture raw waveform data from a single column of the detector.

    Args:
        col (int): The column number to capture data from.
        synch (bool, optional): If True, trigger a synchronized waveform capture. Otherwise, trigger an asynchronous capture.
        fadc (float, optional): The FADC sampling rate in Hz. Default is 125e6 (125 MHz).
        decimation (int, optional): The decimation factor to apply to the waveform data. Default is 0 (no decimation).
        check_delay_sec (float, optional): The time in seconds to wait between checks for the saved waveform file. Default is 0.1 (100 ms).
        timeout_sec (float, optional): Maximum time in seconds to wait for the waveform file. Default is 90 seconds.

    Returns:
        str: The full path to the saved waveform file.
    """
    if check_delay_sec <= 0:
        raise ValueError("check_delay_sec must be positive")
    if timeout_sec <= 0:
        raise ValueError("timeout_sec must be positive")

    receiver = Client.hwg.WaveformCaptureReceiver

    # Get the last saved raw dataset filename
    last_raw0 = receiver.LastSavedFileName.get()
    #print(f'last_raw0 = {last_raw0}')

    # Determine the column board to use
    cb = Client.cbs[col // 8]

    millisecond_timestamp = receiver.MillisecondTimestamp
    previous_millisecond_timestamp = millisecond_timestamp.get()
    last_raw = None

    try:
        millisecond_timestamp.set(True)

        # Set the output directory if not provided
        if outputdir is None:
            outputdir = Client.sessiondir

        receiver.SavedFilePath.set(outputdir)
        receiver.SaveData.set(True)

        # Configure the waveform capture settings
        cb.DataPath.WaveformCapture.AllChannels.set(False)
        cb.DataPath.WaveformCapture.SelectedChannel.set(col % 8)
        cb.DataPath.WaveformCapture.Decimation.set(decimation)
        receiver.PlotColumn.set(col % 8)
        receiver.PlotWaveform.set(True)

        # Trigger the waveform capture
        if synch:
            cb.WarmTdmCore.Timing.TimingTx.WaveformCapture()
        else:
            cb.DataPath.WaveformCapture.CaptureWaveform()

        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            last_raw = receiver.LastSavedFileName.get()
            if (
                last_raw
                and last_raw != last_raw0
                and os.path.isfile(last_raw)
                and os.path.getsize(last_raw) > 0
            ):
                return last_raw

            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(check_delay_sec, remaining))

        raise TimeoutError(
            f"No new waveform file for column {col} within {timeout_sec} seconds; "
            f"last reported file: {last_raw!r}"
        )
    finally:
        try:
            receiver.SaveData.set(False)
        finally:
            # Restore the prior setting; standalone calls normally restore False,
            # while multi_raw keeps it enabled across its capture loop.
            millisecond_timestamp.set(previous_millisecond_timestamp)

def multi_raw(col, nraw, synch=False, decimation=0):
    """
    Capture fast waveforms for multiple columns in a column board.

    This function captures fast waveforms for the specified number of columns on the column
    board (cb). It creates a new directory named "raw_CTIME", where CTIME is the integer
    current time, and saves the waveform files to that directory. Waveforms are indexed
    in that directory in a text file named "raw_CTIME.txt".

    Parameters:
    col (int): The column to take fast waveforms on.
    nraw (int): Number of raw waveforms to take on this column. Must be nonzero.
    synch (bool, optional): Whether to trigger synchronized captures. Default is False.
    decimation (int, optional): The decimation factor. Default is 0.

    Returns:
    str: The full path to the index file containing the saved waveform file paths.
    """
    ctime = int(time.time())
    save_dir = os.path.join(Client.sessiondir, f'raw_{ctime}')
    os.makedirs(save_dir, exist_ok=True)

    # Enable msec timestamping for hi cadence waveform acquisition
    millisecond_timestamp = Client.hwg.WaveformCaptureReceiver.MillisecondTimestamp
    previous_millisecond_timestamp = millisecond_timestamp.get()
    millisecond_timestamp.set(True)

    wfs = []
    try:
        for ii in range(nraw):
            wfs.append(take_raw(col=col, outputdir=save_dir, synch=synch))
    finally:
        # Restore the previous timestamping mode even if capture fails/interrupted
        millisecond_timestamp.set(previous_millisecond_timestamp)
    idxfn = f'raw_{ctime}.txt'
    idxfp = os.path.join(save_dir, idxfn)
    with open(idxfp, 'w') as f:
        for wf in wfs:
            f.write(f"{wf}\n")

    print(f"{nraw} waveforms indexed to {idxfp} for column {col}.")
    return idxfp

def take_data(acq_time_sec,start_delay_sec=1.):
    was_running=True
    # If not running, start running.
    cb0=Client.cbs[0]
    # If running, end the run.
    if not cb0.WarmTdmCore.Timing.TimingTx.Running.get():
        was_running=False
        cb0.WarmTdmCore.Timing.TimingTx.StartRun()
        time.sleep(start_delay_sec)

    r=Client.client.root
    r.DataWriter.AutoName()
    r.DataWriter.DataFile.set(
        os.path.join(os.path.abspath(Client.sessiondir),r.DataWriter.DataFile.get()))

    data_filename=r.DataWriter.DataFile.get()
    print(f'Open file {data_filename}')
    r.DataWriter.Open()
    print(f'Acquire data for {acq_time_sec} sec ...')
    time.sleep(acq_time_sec)
    print(f'Close file {data_filename}')
    r.DataWriter.Close()

    if not was_running:
        # Maybe the user had a reason for not running.  Return system
        # to them in that state.
        cb0.WarmTdmCore.Timing.TimingTx.EndRun()

    return data_filename


def take_IV_curve(cols,start=10,stop=0,step=1,step_t=0.05,kick=500,kick_t=2,kick_wait=120,\
                  square_wave_on=True, sw_scale=5,sw_len=1,start_delay_sec=1.):
    """
    cols: list of ints
    step: float, a positive value leads to a IV curve with decreasing bias (normal)
    sw_scale: multiple of step size to do a square wave of

    During the IV ramp, channel 10 records a per-frame snapshot of the DAC-derived
    TES bias-current readbacks alongside every decoded sample in that frame. Use
    board_index, readout_count, and sample_index to align the values with channel 9.

    all inputs in units of:
    time = seconds (s)
    current = micro-Amps (uA)
    """
    was_running=True
    # If not running, start running.
    cb0=Client.cbs[0]
    # If running, end the run.
    if not cb0.WarmTdmCore.Timing.TimingTx.Running.get():
        was_running=False
        cb0.WarmTdmCore.Timing.TimingTx.StartRun()
        time.sleep(start_delay_sec)

    r=Client.client.root
    r.DataWriter.AutoName()
    r.DataWriter.DataFile.set(
        os.path.join(os.path.abspath(Client.sessiondir),r.DataWriter.DataFile.get()))

    data_filename=r.DataWriter.DataFile.get()

    ### Prepping the IV Curve
    biases = np.arange(start,stop,step*-1.0)
    #print(f'IV curve will take bias values of: {biases}')
    cb = r.Group.HardwareGroup.ColumnBoard[0]
    #rb = r.Group.HardwareGroup.RowBoard[0]
    for bl in cols:
        cb.TesBias.BiasCurrent[bl].set(start)

    #save log
    log_name= f'{data_filename[:-4]}_IV_log.log'
    log_info = []
    log_info.append(f'fname:{data_filename}')
    log_info.append(f'cols:{str(cols)}')
    log_info.append(f'start:{start}')
    log_info.append(f'stop:{stop}')
    log_info.append(f'step:{step}')
    log_info.append(f'step_t:{step_t}')
    log_info.append(f'kick:{kick}')
    log_info.append(f'kick_t:{kick_t}')
    log_info.append(f'kick_wait:{kick_wait}')
    log_info.append(f'square_wave_on:{square_wave_on}')
    log_info.append(f'sw_scale:{sw_scale}')
    log_info.append(f'sw_len:{sw_len}')
    for bias in biases:
        log_info.append(bias)
    log_info.append(stop)
    np.savetxt(log_name,log_info,fmt='%s')
    print(f'saved log to {log_name}')

    #kick
    print('kicking TESs')
    for bl in cols:
        cb.TesBias.BiasCurrent[bl].set(kick)
    time.sleep(kick_t)
    for bl in cols:
        cb.TesBias.BiasCurrent[bl].set(start)    
    time.sleep(kick_wait)


    ###

    print(f'Open file {data_filename}')
    r.Group.HardwareGroup.IVReadbackColumns.set(list(cols))
    r.Group.HardwareGroup.IVReadbackEnable.set(True)
    try:
        print(f'data should take {len(biases)*step_t+sw_len*4}s in total')
        r.DataWriter.Open()
        ### Taking the IV curve
        

        #square wave before
        if square_wave_on:
            for bl in cols:
                cb.TesBias.BiasCurrent[bl].set(start+sw_scale*step)
            time.sleep(sw_len)
            for bl in cols:
                cb.TesBias.BiasCurrent[bl].set(start)
            time.sleep(sw_len)

        #ramp
        for bias in biases:
            for bl in cols:
                cb.TesBias.BiasCurrent[bl].set(bias)
            time.sleep(step_t)
        #end
        for bl in cols:
            cb.TesBias.BiasCurrent[bl].set(stop)

        #square wave after
        if square_wave_on:
            time.sleep(sw_len)
            for bl in cols:
                cb.TesBias.BiasCurrent[bl].set(stop+sw_scale*step)
            time.sleep(sw_len)
            for bl in cols:
                cb.TesBias.BiasCurrent[bl].set(stop)
    finally:
        try:
            if r.DataWriter.IsOpen.get():
                r.DataWriter.Close()
                print(f'Close file {data_filename}')
        finally:
            try:
                r.Group.HardwareGroup.IVReadbackEnable.set(False)
            finally:
                if not was_running:
                    # Maybe the user had a reason for not running.  Return system
                    # to them in that state.
                    cb0.WarmTdmCore.Timing.TimingTx.EndRun()

    return data_filename


def take_IV_curve_2(cols, start=10, stop=0, ramp_duration_sec=1.0,
                    kick=500, kick_t=2, kick_wait=120, start_delay_sec=1.0,
                    readback_cols=None):
    """
    Record an IV sweep using TesBiasWaveformProcess instead of stepped bias writes.

    `cols` contains physical channel numbers on column board 0 to drive. The
    waveform process ramps them from `start` to `stop` over `ramp_duration_sec`,
    in either direction using a one-shot ramp. `readback_cols` independently
    selects the TES-bias channels whose median is attached to each detector
    readout frame; it defaults to `cols`.

    Unlike `take_IV_curve`, this function has no per-point dwell (`step_t`) or
    before/after square-wave segments. Its ramp is software-updated at the
    waveform process's configured SoftwareClock rate.
    """
    cols = list(cols)
    if not cols:
        raise ValueError("cols must contain at least one channel")
    if len(set(cols)) != len(cols):
        raise ValueError("cols must not contain duplicate channels")
    if any(not isinstance(col, (int, np.integer)) or col < 0 or col >= 8 for col in cols):
        raise ValueError("cols must contain channel numbers from 0 through 7")
    if not np.isfinite(start) or not np.isfinite(stop) or start == stop:
        raise ValueError("start and stop must be finite and different")
    if not np.isfinite(ramp_duration_sec) or ramp_duration_sec <= 0:
        raise ValueError("ramp_duration_sec must be positive")
    if any(
        not np.isfinite(duration) or duration < 0
        for duration in (kick_t, kick_wait, start_delay_sec)
    ):
        raise ValueError("wait durations must be finite and non-negative")

    readback_cols = cols if readback_cols is None else list(readback_cols)
    if not readback_cols:
        raise ValueError("readback_cols must contain at least one channel")
    if len(set(readback_cols)) != len(readback_cols):
        raise ValueError("readback_cols must not contain duplicate channels")
    if any(
        not isinstance(col, (int, np.integer)) or col < 0 or col >= 8
        for col in readback_cols
    ):
        raise ValueError("readback_cols must contain channel numbers from 0 through 7")

    r = Client.client.root
    group = r.Group
    hardware_group = group.HardwareGroup
    cb0 = hardware_group.ColumnBoard[0]
    waveform_process = group.TesBiasWaveformProcess
    data_writer = r.DataWriter

    if waveform_process.Running.get():
        raise RuntimeError("TesBiasWaveformProcess is already running")
    if data_writer.IsOpen.get():
        raise RuntimeError("DataWriter is already open")
    software_clock_hz = waveform_process.SoftwareClock.get()
    if not np.isfinite(software_clock_hz) or software_clock_hz <= 0:
        raise ValueError("TesBiasWaveformProcess SoftwareClock must be finite and positive")

    column_map = group.ColumnMap.get()
    if len(column_map) != 8 or any(item["board"] != 0 for item in column_map):
        raise NotImplementedError(
            "take_IV_curve_2 currently supports a single 8-channel column board")

    logical_index_by_channel = {
        item["channel"]: index for index, item in enumerate(column_map)
    }
    logical_indices = [logical_index_by_channel[col] for col in cols]

    generators = [
        waveform_process.tesBiasWaveformGenerator[index]
        for index in range(len(column_map))
    ]
    previous_generator_settings = [
        (
            generator.Mode.get(),
            generator.Frequency.get(),
            generator.TESBiasLow.get(),
            generator.TESBiasHigh.get(),
            generator.RampUp.get(),
        )
        for generator in generators
    ]
    previous_bypass_col_tune_enable = waveform_process.BypassColTuneEnable.get()
    original_biases = {
        col: cb0.TesBias.BiasCurrent[col].get() for col in cols
    }
    mode_enum = generators[0].Mode.enum
    mode_values = {name: value for value, name in mode_enum.items()}
    if "None" not in mode_values or "OneRamp" not in mode_values:
        raise RuntimeError("TesBiasWaveformProcess must expose None and OneRamp modes")

    was_running = cb0.WarmTdmCore.Timing.TimingTx.Running.get()
    data_filename = None
    process_started = False
    data_writer_opened = False
    operation_completed = False

    try:
        if not was_running:
            cb0.WarmTdmCore.Timing.TimingTx.StartRun()
            time.sleep(start_delay_sec)

        data_writer.AutoName()
        data_writer.DataFile.set(
            os.path.join(os.path.abspath(Client.sessiondir), data_writer.DataFile.get()))
        data_filename = data_writer.DataFile.get()

        for generator in generators:
            generator.Mode.set(mode_values["None"])
        waveform_process.BypassColTuneEnable.set(True)
        ramp_low = min(start, stop)
        ramp_high = max(start, stop)
        ramp_up = start < stop
        for index in logical_indices:
            generator = generators[index]
            generator.TESBiasLow.set(ramp_low)
            generator.TESBiasHigh.set(ramp_high)
            generator.Frequency.set(1.0 / ramp_duration_sec)
            generator.RampUp.set(ramp_up)
            generator.Mode.set(mode_values["OneRamp"])

        for col in cols:
            cb0.TesBias.BiasCurrent[col].set(start)

        for col in cols:
            cb0.TesBias.BiasCurrent[col].set(kick)
        time.sleep(kick_t)
        for col in cols:
            cb0.TesBias.BiasCurrent[col].set(start)
        time.sleep(kick_wait)

        log_name = f'{data_filename[:-4]}_IV_log.log'
        log_info = [
            f'fname:{data_filename}',
            f'cols:{cols}',
            f'readback_cols:{readback_cols}',
            f'start:{start}',
            f'stop:{stop}',
            f'direction:{"up" if ramp_up else "down"}',
            f'ramp_duration_sec:{ramp_duration_sec}',
            f'kick:{kick}',
            f'kick_t:{kick_t}',
            f'kick_wait:{kick_wait}',
        ]
        np.savetxt(log_name, log_info, fmt='%s')

        hardware_group.IVReadbackColumns.set(readback_cols)
        hardware_group.IVReadbackEnable.set(True)
        data_writer.Open()
        data_writer_opened = True
        process_started = True
        waveform_process.Start()
        time.sleep(ramp_duration_sec + 1.0 / software_clock_hz)
        if not waveform_process.Running.get():
            raise RuntimeError("TesBiasWaveformProcess stopped before completing the ramp")

        # Stop collecting bias readbacks before the process restores its
        # starting bias on Stop.
        hardware_group.IVReadbackEnable.set(False)
        waveform_process.Stop()
        stop_deadline = time.monotonic() + 5.0
        while waveform_process.Running.get():
            if time.monotonic() >= stop_deadline:
                raise TimeoutError("TesBiasWaveformProcess did not stop in time")
            time.sleep(0.01)
        process_started = False

        for col in cols:
            cb0.TesBias.BiasCurrent[col].set(stop)
        operation_completed = True
    finally:
        try:
            hardware_group.IVReadbackEnable.set(False)
        finally:
            try:
                if process_started and waveform_process.Running.get():
                    waveform_process.Stop()
                    stop_deadline = time.monotonic() + 5.0
                    while waveform_process.Running.get():
                        if time.monotonic() >= stop_deadline:
                            raise TimeoutError("TesBiasWaveformProcess did not stop in time")
                        time.sleep(0.01)
            finally:
                try:
                    if not operation_completed and not waveform_process.Running.get():
                        for col, bias in original_biases.items():
                            cb0.TesBias.BiasCurrent[col].set(bias)
                finally:
                    try:
                        if data_writer_opened and data_writer.IsOpen.get():
                            data_writer.Close()
                    finally:
                        try:
                            for generator, settings in zip(generators, previous_generator_settings):
                                mode, frequency, low, high, ramp_up = settings
                                generator.Mode.set(mode)
                                generator.Frequency.set(frequency)
                                generator.TESBiasLow.set(low)
                                generator.TESBiasHigh.set(high)
                                generator.RampUp.set(ramp_up)
                        finally:
                            try:
                                waveform_process.BypassColTuneEnable.set(
                                    previous_bypass_col_tune_enable)
                            finally:
                                if not was_running:
                                    cb0.WarmTdmCore.Timing.TimingTx.EndRun()

    return data_filename


#def check_timing(cols=None):
#    """
#    """
#    # If specific columns to check not specified, do all enabled columns
#    if cols is None:
#        col_list=Client.client.root.Group.ColTuneEnable.get()
#        cols = [col for col,enabled in enumerate(col_list) if enabled]
#
#    for col in cols:
#        rawfn=take_raw(col, synch=True, decimation=0)
#        print(rawfn)
