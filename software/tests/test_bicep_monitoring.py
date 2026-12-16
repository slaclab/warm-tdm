#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Real Rogue monitoring/core trees; import only their production dependencies.

No GUI, amplifier models or full board constructor is needed for this check.
Memory emulation verifies tree/block construction, not physical device behavior.
"""
import importlib
import math
from pathlib import Path
import sys
import threading
from types import ModuleType

import pytest

pr = pytest.importorskip('pyrogue')
rim = pytest.importorskip('rogue.interfaces.memory')


class MonitorMemory(rim.Slave):
    def __init__(self):
        super().__init__(4, 0x1000)
        self.values = {}
        self.accesses = []
        self.fail = None

    def _doTransaction(self, transaction):
        with transaction.lock():
            address = transaction.address()
            writing = transaction.type() in (rim.Write, rim.Post)
            self.accesses.append((writing, address))
            if address == self.fail:
                transaction.error('Injected monitor failure')
                return
            if not writing:
                data = b''.join(self.values.get(address+i, 0).to_bytes(4, 'little')
                                for i in range(0, transaction.size(), 4))
                transaction.setData(data, 0)
            transaction.done()


@pytest.fixture
def drivers(monkeypatch):
    package = ModuleType('warm_tdm')
    package.__path__ = [str(Path(__file__).resolve().parents[2] / 'firmware/python/warm_tdm')]
    monkeypatch.setitem(sys.modules, 'warm_tdm', package)
    for name in ('WarmTdmConfig', 'BoardTemp', 'BoardMonitor', 'WarmTdmCommon', 'TimingRx',
                 'TimingTx', 'Timing', 'ComCore', 'WarmTdmCore'):
        moduleName = 'warm_tdm._' + name
        # Restore imported module state at teardown as well as the package.
        monkeypatch.delitem(sys.modules, moduleName, raising=False)
        module = importlib.import_module(moduleName)
        for key, value in vars(module).items():
            if isinstance(value, type) and value.__module__ == moduleName:
                setattr(package, key, value)
    yield package
    for name in ('WarmTdmConfig', 'BoardTemp', 'BoardMonitor', 'WarmTdmCommon', 'TimingRx',
                 'TimingTx', 'Timing', 'ComCore', 'WarmTdmCore'):
        sys.modules.pop('warm_tdm._' + name, None)


@pytest.mark.parametrize('bicep', [False, True])
def test_core_monitor_profile(drivers, bicep):
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    memory = MonitorMemory()
    core = drivers.WarmTdmCore(boardType='Bicep' if bicep else 'Rev1', memBase=memory)
    root.add(core)
    try:
        root.start()
        common = core.WarmTdmCommon
        # The RTL exposes 0x6F first and 0x6A second on both carriers.
        # Feed distinct 12-bit current codes through the two hardware slots.
        for base, code in ((0x3000, 1070), (0x3400, 570)):
            memory.values[base] = code >> 4
            memory.values[base + 4] = (code & 0xF) << 4
        common.Ltc4151_Digital.enable.set(True)
        common.Ltc4151_Analog.enable.set(True)
        assert common.Ltc4151_Digital.Iin.get() == pytest.approx(0.570 if bicep else 1.070)
        assert common.Ltc4151_Analog.Iin.get() == pytest.approx(1.070 if bicep else 0.570)
        assert ('Tmp451' in common.nodes) == bicep
        assert ('BoardMonitor' in common.nodes) == bicep
        assert ('Sa56004x' in common.nodes) != bicep
        assert ('CarrierType' in common.WarmTdmConfig.nodes) == bicep
        assert ('AnaPowerOn' in core.Timing.TimingTx.nodes) != bicep
        if bicep:
            assert common.Pac1954_U26.offset == 0x3800
            assert common.Pac1954_U28.offset == 0x3C00
            assert common.Tmp451.offset == 0x100000
            assert common.Pac1954_U26.RailName[0].get() == '1.0VD'
            assert common.Pac1954_U28.RailName[3].get() == 'NegativeConverterInput'
            assert 'LocalThermistor0' in common.BoardTemp.nodes
            assert 'FeThermistor0' in common.BoardMonitor.Temperatures.nodes
            for prefix, expected in (('Local', [0, 8, 1, 9, 2, 10]), ('Fe', [3, 11])):
                for i, channel in enumerate(expected):
                    node = common.BoardTemp.nodes[f'{prefix}ThermistorVoltage{i}']
                    assert node.dependencies == [common.Xadc.Aux[channel]]
            for base in (0x3800, 0x3C00):
                for channel in range(4):
                    memory.values[base+4*(0x0B+channel)] = 0x8000  # 50 mV
                    memory.values[base+4*(0x13+channel)] = 0x4000  # 25 mV average
                    memory.values[base+4*(0x17+channel)] = 0x40000000
            values = common.ReadMonitors()
            # C00 BOM items 97/115: 50 mV gives 2 A except at R237 (1 A).
            for chip, expected in (('U26', [2, 2, 2, 2]), ('U28', [2, 2, 2, 1])):
                monitor = common.nodes[f'Pac1954_{chip}']
                for channel, current in enumerate(expected):
                    assert values[chip][f'Current[{channel}]'] == pytest.approx(current)
                    assert values[chip][f'Power[{channel}]'] == pytest.approx(16*current)
                    assert monitor.CurrentAverage[channel].get() == pytest.approx(current/2)
            rails = common.BoardMonitor.ReadMeasurements()['rails']
            assert [rail['Current'] for rail in rails] == pytest.approx([2, 2, 2, 2, 2, 2, 2, 1])
        else:
            assert common.Sa56004x.offset == 0x100000
            assert 'BoardTempSa56004' in common.BoardTemp.nodes
            assert 'LocalThermistor0' in common.BoardTemp.nodes
            assert 'Pac1954_U26' not in common.nodes
    finally:
        root.stop()


@pytest.mark.parametrize('calibrate_local,calibrate_fe', [(True, False), (False, True), (True, True)])
def test_thermistor_calibration(drivers, calibrate_local, calibrate_fe):
    calibration = dict(excitation=1.0, seriesResistance=10000,
                       nominalResistance=10000, beta=3750)
    local_channels = [10, 2, 9, 1, 8, 0]
    fe_channels = [11, 3]
    common = drivers.WarmTdmCommon(
        boardType='Bicep', local_therm_channels=local_channels, fe_therm_channels=fe_channels,
        localThermistorCalibration=calibration if calibrate_local else None,
        feThermistorCalibration=calibration if calibrate_fe else None)
    for prefix, channels in (
        ('Local', local_channels), ('Fe', fe_channels),
    ):
        for i, channel in enumerate(channels):
            voltage_node = common.BoardTemp.nodes[f'{prefix}ThermistorVoltage{i}']
            assert voltage_node.dependencies == [common.Xadc.Aux[channel]]
            temperature_name = f'{prefix}Thermistor{i}'
            assert common.BoardTemp.nodes[temperature_name].dependencies == [common.Xadc.Aux[channel]]

    voltage = pr.LocalVariable(
        name = 'Voltage',
        value = 0.5)

    convert = drivers.BoardTemp._thermistor_getter(voltage, calibration)
    assert convert(False) == pytest.approx(25)
    for value in (0.0, 1.0):
        voltage = pr.LocalVariable(
            name = 'Voltage',
            value = value)

        convert = drivers.BoardTemp._thermistor_getter(voltage, calibration)
        assert math.isnan(convert(False))


@pytest.mark.parametrize('override', [False, True])
def test_bicep_thermistor_temperature_snapshot(drivers, override):
    memory = MonitorMemory()
    custom = dict(excitation=0.8, seriesResistance=15000,
                  nominalResistance=10000, beta=3950)
    common = drivers.WarmTdmCommon(
        boardType='Bicep', memBase=memory,
        localThermistorCalibration=custom if override else None,
        feThermistorCalibration=custom if override else None)
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    root.add(common)
    try:
        root.start()
        expected = {}
        for prefix, channels, temperatures, excitation, pullup in (
            ('Local', [0, 8, 1, 9, 2, 10], [20, 25, 30, 35, 40, 45], 1.0, 10000),
            ('Fe', [3, 11], [25, 40], 3.3, 56200),
        ):
            if override:
                excitation, pullup = 0.8, 15000
            for index, (channel, temperature) in enumerate(zip(channels, temperatures)):
                # Generate ADC codes independently from nominal circuit values.
                resistance = 10000 * math.exp((3950 if override else 3750) * (
                    1/(temperature+273.15) - 1/298.15))
                voltage = excitation * resistance / (pullup+resistance)
                memory.values[0x1240+4*channel] = round(voltage*4096) << 4
                expected[f'{prefix}Thermistor{index}'] = temperature

        values = common.BoardMonitor.ReadMeasurements()['temperatures']
        for name, temperature in expected.items():
            assert values[name] == pytest.approx(temperature, abs=0.05)
            assert common.BoardTemp.nodes[name].get(read=False) == values[name]
            assert common.BoardMonitor.Temperatures.nodes[name].units == 'degC'

        # A shorted input remains unavailable, rather than displaying absolute zero.
        memory.values[0x1240] = 0
        values = common.BoardMonitor.ReadMeasurements()['temperatures']
        assert math.isnan(values['LocalThermistor0'])
    finally:
        root.stop()


def test_board_live_readings_and_failure_recovery(drivers):
    memory = MonitorMemory()
    calibration = dict(excitation=1.0, seriesResistance=10000,
                       nominalResistance=10000, beta=3750)
    common = drivers.WarmTdmCommon(
        boardType='Bicep', memBase=memory, pacShunts=[[0.01]*4, None],
        local_therm_channels=[10, 2, 9, 1, 8, 0],
        localThermistorCalibration=calibration)
    root = pr.Root(pollEn=False, initRead=False, initWrite=False, timeout=1)
    root.add(common)
    try:
        root.start()
        view = common.BoardMonitor
        assert memory.accesses == []
        assert not {'SnapshotValid', 'LastUpdate', 'LastError'} & view.nodes.keys()
        assert math.isnan(view.Rails[0].BusVoltage.get(read=False))
        assert math.isnan(view.Temperatures.BoardTempTmp451.get(read=False))

        for chip, base in enumerate((0x3800, 0x3C00)):
            for channel in range(4):
                memory.values[base+4*(0x07+channel)] = 2048*(4*chip+channel+1)
                memory.values[base+4*(0x0B+channel)] = 0x8000
                memory.values[base+4*(0x17+channel)] = 0x40000000
        memory.values.update({
            0x100000: 35, 0x100054: 0x40,
            0x100004: 41, 0x100040: 0x80,
            0x1200: 2500 << 4, 0x1204: 1365 << 4,
            0x1208: 2458 << 4, 0x1218: 1366 << 4,
        })
        for channel in (0, 8, 1, 9, 2, 10, 3, 11):
            memory.values[0x1240+4*channel] = (1024+64*channel) << 4
        memory.values[0x1268] = 2048 << 4  # custom local connector 0 = VAUX10

        result = view.ReadMeasurements()
        assert [rail['BusVoltage'] for rail in result['rails']] == list(range(1, 9))
        assert result['rails'][0]['Current'] == pytest.approx(5)
        assert result['rails'][0]['Power'] == pytest.approx(80)
        assert math.isnan(result['rails'][4]['Current'])
        assert result['rails'][7]['RailName'] == 'NegativeConverterInput'
        assert result['temperatures']['BoardTempTmp451'] == 35.25
        assert result['temperatures']['FpgaTempTmp451'] == 41.5
        assert result['temperatures']['FpgaTempXadc'] == pytest.approx(2500*503.975/4096-273.15)
        assert result['temperatures']['LocalThermistorVoltage0'] == 0.5
        assert result['temperatures']['LocalThermistor0'] == pytest.approx(25)
        assert math.isfinite(result['temperatures']['FeThermistor0'])
        assert result['fpgaSupplies']['VccInt'] == pytest.approx(1365*3/4096)
        assert result['fpgaSupplies']['VccAux'] == pytest.approx(2458*3/4096)
        assert result['fpgaSupplies']['VccBram'] == pytest.approx(1366*3/4096)
        assert view.Temperatures.BoardTempTmp451.units == 'degC'
        assert view.Rails[0].Current.units == 'A'
        # Only REFRESH_V writes; no configuration writes or accumulator reset.
        assert [address for writing, address in memory.accesses if writing] == [0x387C, 0x3C7C]
        assert (False, 0x3898) not in memory.accesses  # PAC alert status
        assert (False, 0x100008) not in memory.accesses  # TMP status

        # Cached access remains free of I/O, including listener evaluation.
        memory.accesses.clear()
        assert view.Rails[0].BusVoltage.get(read=False) == 1
        assert memory.accesses == []

        memory.values[0x381C] = 4096  # next U26 channel 1 reading = 2 V
        assert view.Rails[0].BusVoltage.get(read=True) == 2
        assert [address for writing, address in memory.accesses if writing] == [0x387C]
        assert all(0x3800 <= address < 0x3C00 for _, address in memory.accesses)

        # Bulk reads of a view refresh each acquisition block once.
        memory.accesses.clear()
        view.ReadDevice(True)
        assert [address for writing, address in memory.accesses if writing] == [0x387C, 0x3C7C]
        tmp_reads = [address for writing, address in memory.accesses if address >= 0x100000]
        assert tmp_reads == [0x10000C, 0x100000, 0x100054, 0x100004, 0x100040]

        memory.accesses.clear()
        view.Rails[0].ReadDevice(True)
        assert [address for _, address in memory.accesses if address >= 0x3800] == [
            0x3870, 0x387C, 0x388C, 0x3890, 0x381C, 0x382C, 0x385C]
        assert [address for writing, address in memory.accesses if writing] == [0x387C]

        memory.accesses.clear()
        view.Rails[0].readAndWaitBlocks(variable=view.Rails[0].BusVoltage)
        assert [address for writing, address in memory.accesses if writing] == [0x387C]

        # An ancestor read visits the sensors directly. The linked overview
        # must not repeat their acquisitions or latch a second set of values.
        memory.accesses.clear()
        common.ReadDevice(True)
        assert [address for writing, address in memory.accesses if writing] == [0x387C, 0x3C7C]
        assert [address for _, address in memory.accesses if address >= 0x100000] == tmp_reads

        # One failed source does not roll back successful acquisitions from others.
        memory.values[0x381C] = 6144
        memory.fail = 0x100000
        with pytest.raises(Exception, match='Injected monitor failure'):
            view.Temperatures.BoardTempTmp451.get(read=True)
        assert view.Rails[0].BusVoltage.get(read=True) == 3
        assert math.isnan(view.Temperatures.BoardTempTmp451.get(read=False))

        memory.fail = None
        result = view.ReadMeasurements()
        assert result['rails'][0]['BusVoltage'] == 3

        common.Xadc.enable.set(False)
        memory.accesses.clear()
        with pytest.raises(RuntimeError, match='Xadc is disabled'):
            view.ReadMeasurements()
        assert memory.accesses == []
    finally:
        root.stop()


@pytest.mark.parametrize('kind', ['pac', 'tmp', 'xadc', 'thermistor'])
def test_board_native_polling(drivers, kind):
    memory = MonitorMemory()
    common = drivers.WarmTdmCommon(boardType='Bicep', memBase=memory)
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    root.add(common)
    updated = threading.Event()
    try:
        root.start()
        view = common.BoardMonitor
        # XADC has its own default polls. Isolate the requested view variable.
        for raw in common.find(typ=pr.RemoteVariable):
            raw.setPollInterval(0)

        if kind == 'pac':
            node = view.Rails[0].BusVoltage
            memory.values[0x381C] = 2048
            expected = 1.0
        elif kind == 'tmp':
            node = view.Temperatures.BoardTempTmp451
            memory.values[0x100000] = 25
            memory.values[0x100054] = 0x80
            expected = 25.5
        elif kind == 'xadc':
            node = view.FpgaSupplies.VccInt
            memory.values[0x1204] = 1365 << 4
            expected = 1365 * 3 / 4096
        else:
            node = view.Temperatures.LocalThermistor0
            memory.values[0x1240] = 2048 << 4
            expected = 25.0

        def on_update(path, value):
            if value.value == pytest.approx(expected):
                updated.set()

        node.addListener(on_update)
        node.setPollInterval(0.05)
        root.PollEn.set(True)
        assert updated.wait(3), f'{kind} did not publish a fresh poll value'
        root.PollEn.set(False)

        with root.pollBlock():
            assert node.get(read=False) == pytest.approx(expected)
            accesses = list(memory.accesses)
            memory.accesses.clear()
            node.get(read=False)
            node.value()
            assert memory.accesses == []

        if kind == 'pac':
            sequence = [0x3870, 0x387C, 0x388C, 0x3890, 0x381C]
            assert [address for _, address in accesses] == sequence * (len(accesses) // len(sequence))
            assert [address for writing, address in accesses if writing]
            assert all(address == 0x387C for writing, address in accesses if writing)
            assert all(0x3800 <= address < 0x3C00 for _, address in accesses)
            assert common.Pac1954_U26.BusVoltageRaw[0].pollInterval == 0.05
        elif kind == 'tmp':
            sequence = [0x10000C, 0x100000, 0x100054]
            assert [address for _, address in accesses] == sequence * (len(accesses) // len(sequence))
            assert not any(writing for writing, _ in accesses)
            assert common.Tmp451.LocalHighByte.pollInterval == 0.05
        else:
            assert not any(writing for writing, _ in accesses)
    finally:
        root.stop()


def test_legacy_rogue_rejects_only_boards_requiring_sensors(drivers, monkeypatch):
    monkeypatch.delattr(pr, 'pollWithReadBlocks', raising=False)
    memory = MonitorMemory()
    drivers.WarmTdmCommon(boardType='Rev1', memBase=memory)
    with pytest.raises(RuntimeError, match=r'Pac1954 requires pyrogue\.pollWithReadBlocks'):
        drivers.WarmTdmCommon(boardType='Bicep', memBase=memory)
    assert memory.accesses == []
