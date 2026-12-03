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
from types import ModuleType

import pytest

pr = pytest.importorskip('pyrogue')
rim = pytest.importorskip('rogue.interfaces.memory')


class ZeroMemory(rim.Slave):
    def __init__(self):
        super().__init__(4, 0x1000)

    def _doTransaction(self, transaction):
        with transaction.lock():
            if transaction.type() not in (rim.Write, rim.Post):
                transaction.setData(bytes(transaction.size()), 0)
            transaction.done()


@pytest.fixture
def drivers(monkeypatch):
    package = ModuleType('warm_tdm')
    package.__path__ = [str(Path(__file__).resolve().parents[2] / 'firmware/python/warm_tdm')]
    monkeypatch.setitem(sys.modules, 'warm_tdm', package)
    for name in ('WarmTdmConfig', 'BoardTemp', 'WarmTdmCommon', 'TimingRx',
                 'TimingTx', 'Timing', 'ComCore', 'WarmTdmCore'):
        moduleName = 'warm_tdm._' + name
        # Restore imported module state at teardown as well as the package.
        monkeypatch.delitem(sys.modules, moduleName, raising=False)
        module = importlib.import_module(moduleName)
        for key, value in vars(module).items():
            if isinstance(value, type) and value.__module__ == moduleName:
                setattr(package, key, value)
    yield package
    for name in ('WarmTdmConfig', 'BoardTemp', 'WarmTdmCommon', 'TimingRx',
                 'TimingTx', 'Timing', 'ComCore', 'WarmTdmCore'):
        sys.modules.pop('warm_tdm._' + name, None)


@pytest.mark.parametrize('bicep', [False, True])
def test_core_monitor_profile(drivers, bicep):
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    core = drivers.WarmTdmCore(boardType='Bicep' if bicep else 'Rev1', memBase=ZeroMemory())
    root.add(core)
    try:
        root.start()
        common = core.WarmTdmCommon
        assert common.Ltc4151_Digital.offset == 0x3000
        assert common.Ltc4151_Analog.offset == 0x3400
        assert ('Tmp451' in common.nodes) == bicep
        assert ('Sa56004x' in common.nodes) != bicep
        assert ('CarrierType' in common.WarmTdmConfig.nodes) == bicep
        assert ('AnaPowerOn' in core.Timing.TimingTx.nodes) != bicep
        if bicep:
            assert common.Pac1954_U26.offset == 0x3800
            assert common.Pac1954_U28.offset == 0x3C00
            assert common.Tmp451.offset == 0x100000
            assert common.Pac1954_U26.RailName[0].get() == '1.0VD'
            assert common.Pac1954_U28.RailName[3].get() == 'NegativeConverterInput'
            assert 'LocalThermistor0' not in common.BoardTemp.nodes
            for prefix, expected in (('Local', [0, 8, 1, 9, 2, 10]), ('Fe', [3, 11])):
                for i, channel in enumerate(expected):
                    node = common.BoardTemp.nodes[f'{prefix}ThermistorVoltage{i}']
                    assert node.dependencies == [common.Xadc.Aux[channel]]
            values = common.ReadMonitors()
            assert math.isnan(values['U26']['Current[0]'])
        else:
            assert common.Sa56004x.offset == 0x100000
            assert 'BoardTempSa56004' in common.BoardTemp.nodes
            assert 'LocalThermistor0' in common.BoardTemp.nodes
            assert 'Pac1954_U26' not in common.nodes
    finally:
        root.stop()


def test_rev1_compatibility_classes(drivers, monkeypatch):
    for old, new in (
        ('ColumnFpgaBoard', 'ColumnRev1Board'),
        ('RowFpgaBoard', 'RowRev1Board'),
        ('ColumnAwaXeFpgaBoard', 'ColumnRev1AwaXeBoard'),
    ):
        for name in (old, new):
            monkeypatch.delitem(sys.modules, 'warm_tdm._' + name, raising=False)
        old_class = getattr(importlib.import_module('warm_tdm._' + old), old)
        new_class = getattr(importlib.import_module('warm_tdm._' + new), new)
        assert issubclass(old_class, new_class)
        assert old_class.__init__ is new_class.__init__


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
    for prefix, channels, calibrated in (
        ('Local', local_channels, calibrate_local), ('Fe', fe_channels, calibrate_fe),
    ):
        for i, channel in enumerate(channels):
            voltage_node = common.BoardTemp.nodes[f'{prefix}ThermistorVoltage{i}']
            assert voltage_node.dependencies == [common.Xadc.Aux[channel]]
            temperature_name = f'{prefix}Thermistor{i}'
            assert (temperature_name in common.BoardTemp.nodes) == calibrated
            if calibrated:
                assert common.BoardTemp.nodes[temperature_name].dependencies == [common.Xadc.Aux[channel]]
    voltage = pr.LocalVariable(name='Voltage', value=0.5)
    convert = drivers.BoardTemp._thermistor_getter(voltage, calibration)
    assert convert(False) == pytest.approx(25)
    for value in (0.0, 1.0):
        voltage = pr.LocalVariable(name='Voltage', value=value)
        convert = drivers.BoardTemp._thermistor_getter(voltage, calibration)
        assert math.isnan(convert(False))
