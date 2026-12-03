#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Bicep row tree and physical-RS register access using real Rogue memory."""
import numpy as np
import pytest

pr = pytest.importorskip('pyrogue')
rim = pytest.importorskip('rogue.interfaces.memory')
pytest.importorskip('sympy')
pytest.importorskip('scipy')

import warm_tdm
from test_bicep_column import ColumnMemory


@pytest.fixture
def row():
    memory = ColumnMemory()
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    calibration = dict(excitation=1.0, seriesResistance=10000,
                       nominalResistance=10000, beta=3750)
    board = warm_tdm.BicepRowBoard(
        name='Row', rows=128, memBase=memory,
        pacShunts=[[0.01]*4, [0.02]*4],
        localThermistorCalibration=calibration,
        feThermistorCalibration=calibration)
    root.add(board)
    root.start()
    try:
        assert not memory.writes
        yield board, memory
    finally:
        root.stop()


def test_row_tree_and_startup(row):
    board, memory = row
    common = board.WarmTdmCore.WarmTdmCommon
    assert 'Tmp451' in common.nodes and 'Sa56004x' not in common.nodes
    assert 'CarrierType' in common.WarmTdmConfig.nodes
    assert 'DacOutputEnable' in common.WarmTdmConfig.nodes
    assert 'LocalThermistor0' in common.BoardTemp.nodes
    assert 'FeThermistor0' in common.BoardTemp.nodes
    assert len(board.AnalogFrontEnd.Amp) == 32
    assert board.AnalogFrontEnd.Type.value() == 'BicepRowFeb'
    assert board.RowDacDriver.offset == 0xC1000000
    assert board.SsiPrbsRx.offset == 0xC0200000
    assert board.SsiPrbsTx.offset == 0xC0201000
    assert not board.WarmTdmCore.Timing.TimingTx.enable.value()
    board.initialize()
    assert not memory.writes


def test_physical_rs_addresses_and_logical_map(row):
    board, memory = row
    driver = board.RowDacDriver
    driver.Mode.set(1)
    for rs in range(32):
        memory.writes.clear()
        result = driver.manual_set(address=rs, current=20.0+rs)
        code = result['code']
        assert memory.writes == [(0xC1000018, (code << 8) | rs)]
        assert result['address'] == rs
        driver.FasOn.Current.set(value=20.0+rs, index=rs)
        driver.FasOff.Current.set(value=-20.0-rs, index=rs)
        assert memory.values[0xC1004000+4*rs] == code
        assert memory.values[0xC1005000+4*rs] < 8192
    # Logical slots remain independent of physical RS/DAC channel numbering.
    driver.RowMap.set(value=0x801F, index=127)
    assert memory.values[0xC1001000+4*127] == 0x801F
    memory.writes.clear()
    board.ZeroFastDacs()
    assert all(memory.values[0xC1005000+4*rs] == 8192 for rs in range(32))
    assert all(address == 0xC1000000 or 0xC1005000 <= address < 0xC1005080
               for address, value in memory.writes)


def test_nominal_row_conversion_and_bleeder_loading(row):
    board, _ = row
    codes = np.array([0, 8191, 8192, 16383])
    for amp in board.AnalogFrontEnd.Amp.values():
        # Independent nodal solution: two 49.9k bleeders form a 99.8k
        # differential load in parallel with the external 120-ohm loop.
        vsource = (2*codes-16383)/16384 * 0.020 * 24.9 * 5.02
        parallel_load = 1/(1/120.0 + 1/99800.0)
        vload = vsource * parallel_load/(2*(1000+3*49.9)+parallel_load)
        expected = vload/120.0*1e6
        np.testing.assert_allclose(amp.dacToOutCurrent(codes), expected)
        np.testing.assert_allclose(amp.dacToLoadVoltage(codes), vload)
        for current in (-500.0, 0.0, 500.0):
            actual = amp.dacToOutCurrent(amp.outCurrentToDac(current))
            assert abs(actual-current) <= abs(amp.currentPerLsb())
    amp = board.AnalogFrontEnd.Amp[0]
    before = amp.OutR.get()
    amp.BleedR.set(10000.0)
    assert amp.OutR.get() > before
    assert amp.BleedR in amp.CurrentPerLsb.dependencies
    legacy = warm_tdm.Rev1RowFeb()
    assert legacy.Amp[0].IOUTFS.value() == pytest.approx(0.0192)
    assert legacy.Amp[0].rout() == pytest.approx(2*(1000+3*49.9)+120)
