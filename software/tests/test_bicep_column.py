#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Real Rogue column tree and transactions; no FPGA or analog hardware required."""
import math

import numpy as np
import pytest

pr = pytest.importorskip('pyrogue')
rim = pytest.importorskip('rogue.interfaces.memory')
pytest.importorskip('sympy')
pytest.importorskip('scipy')

import warm_tdm


class ColumnMemory(rim.Slave):
    def __init__(self):
        super().__init__(4, 0x1000)
        self.values = {}
        self.writes = []
        self.fail = None

    def _doTransaction(self, transaction):
        with transaction.lock():
            address = transaction.address()
            if address == self.fail:
                transaction.error('Injected DAC write failure')
                return
            if transaction.type() in (rim.Write, rim.Post):
                data = bytearray(transaction.size())
                transaction.getData(data, 0)
                for i in range(0, len(data), 4):
                    value = int.from_bytes(data[i:i+4], 'little')
                    self.values[address+i] = value
                    self.writes.append((address+i, value))
            else:
                data = b''.join(self.values.get(address+i, 0).to_bytes(4, 'little')
                                for i in range(0, transaction.size(), 4))
                transaction.setData(data, 0)
            transaction.done()


@pytest.fixture
def column():
    memory = ColumnMemory()
    root = pr.Root(pollEn=False, initRead=False, initWrite=False, timeout=1)
    board = warm_tdm.ColumnBicepBoard(name='Column', rows=4, ethPresent=False, memBase=memory)
    root.add(board)
    root.start()
    try:
        assert not memory.writes
        yield board, memory
    finally:
        root.stop()


def test_column_tree_and_startup(column):
    board, memory = column
    assert 'SaBiasDac' not in board.nodes and 'SaOffsetDac' not in board.nodes
    assert board.Sq1BiasDac.offset == 0xC0800000
    assert board.SaBiasOffsetDac.offset == 0xC0800400
    assert board.TesBias.offset == 0xC0900000
    assert 'DacOutputEnable' in board.WarmTdmCore.WarmTdmCommon.WarmTdmConfig.nodes
    assert board.AnalogFrontEnd.Sq1BiasSource.get() == 'Fast'
    board.initialize()
    assert not memory.writes, 'Board initialization must not issue legacy DAC/power writes'


def test_all_sa_and_slow_sq1_channel_addresses(column):
    board, memory = column
    for i in range(8):
        memory.writes.clear()
        board.SaBiasOffset.BiasVoltage[i].set(0.25+i/16)
        board.SaBiasOffset.OffsetVoltage[i].set(0.5+i/16)
        assert memory.writes == [
            (0xC08004C0+4*i, round((0.25+i/16)*65536/2.5)),
            (0xC08004E0+4*i, round((0.5+i/16)*65536/2.5))]
        board.SlowSq1Bias.Voltage[i].set(-0.5)
        assert memory.values[0xC08000C0+4*i] == 0
        assert memory.values[0xC08000E0+4*i] == round(0.5*65536/2.5)
        assert board.SlowSq1Bias.Voltage[i].get() == pytest.approx(-0.5, abs=2.5/65536)
        board.SlowSq1Bias.Voltage[i].set(0.75)
        assert memory.values[0xC08000E0+4*i] == 0
        assert memory.values[0xC08000C0+4*i] == round(0.75*65536/2.5)
    assert all(not 0xC0800800 <= a < 0xC0900000 for a, _ in memory.writes)


def test_sa_conversion_and_offset_polarity(column):
    board, _ = column
    for i in range(8):
        amp = board.AnalogFrontEnd.Channel[i].SAAmp
        board.SaBiasOffset.BiasCurrent[i].set(40.0)
        expected_dac = 40e-6*(2*14990+120)/2
        assert board.SaBiasOffset.BiasVoltage[i].get() == pytest.approx(expected_dac, abs=2.5/65536)
        assert board.SaBiasOffset.BiasCurrent[i].get() == pytest.approx(40, abs=0.003)
        assert amp.RF3.get() == 3650
        # Independent three-stage forward equation, with physical offset legs +/-V.
        vin, offset = 0.003, 0.4
        g1, g2, g3 = 1+200/40.2, 1+100/21+100/402, 3.65
        adc = g3*(vin*g1*g2 - 2*offset*100/402)
        assert amp.ampVin(adc, offset, -offset) == pytest.approx(vin)
        board.SaBiasOffset.OffsetVoltage[i].set(offset)
    assert board.SaBiasOffset.OffsetVoltagePArray.get() == pytest.approx(np.full(8, 0.4), abs=2.5/65536)
    assert board.SaBiasOffset.OffsetVoltageNArray.get() == pytest.approx(np.full(8, -0.4), abs=2.5/65536)


@pytest.mark.parametrize('delatch', [False, True])
def test_all_tes_channels_and_load_order(column, delatch):
    board, memory = column
    rset = 1/(1/1240+1/412) if delatch else 1240
    for i in range(8):
        board.TesBias.Delatch[i].set(delatch)
        memory.writes.clear()
        current = 200+25*i
        board.TesBias.BiasCurrent[i].set(current)
        assert memory.writes == [
            (0xC0901000+4*i, round(current*1e-6*2*rset/2.5*65536)),
            (0xC0900104, 0), (0xC0900104, 1)]
        assert board.TesBias.BiasCurrent[i].get(read=True) == pytest.approx(current, abs=0.1)
    assert memory.values[0xC0900100] & 0xff == (0xff if delatch else 0)


def test_tes_staging_and_failed_write(column):
    board, memory = column
    for i in range(8):
        board.TesBias.BiasCurrent[i].set(100+i, write=False)
    assert not memory.writes
    board.TesBias.writeAndVerifyBlocks()
    assert memory.writes[-2:] == [(0xC0900104, 0), (0xC0900104, 1)]
    assert {a for a, _ in memory.writes if 0xC0901000 <= a < 0xC0901020} == {
        0xC0901000+4*i for i in range(8)}
    memory.writes.clear()
    memory.fail = 0xC0901000
    with pytest.raises(Exception, match='Injected DAC write failure'):
        board.TesBias.BiasCurrent[0].set(300)
    assert not any(a == 0xC0900104 for a, _ in memory.writes)


def test_tes_range_and_compliance(column):
    board, memory = column
    amp = board.AnalogFrontEnd.Channel[0].TesBiasAmp
    assert amp.maxCurrent(False) == pytest.approx(2.5*(65535/65536)/2480*1e6)
    rset = 1/(1/1240+1/412)
    assert amp.maxCurrent(True) == pytest.approx(5/(rset+1000+120)*1e6)
    for value in [-1, math.nan, math.inf, 2000]:
        with pytest.raises(ValueError):
            board.TesBias.BiasCurrent[0].set(value)
    for value in [-0.1, math.nan, 2.6]:
        with pytest.raises(ValueError):
            board.TesBias.DacVoltage[0].set(value)
    assert not memory.writes
    board.TesBias.DacVoltage[0].set(2.5)
    assert memory.values[0xC0901000] == 65535


def test_fast_dac_models_and_channel_order(column):
    board, memory = column
    for name, base, shunt in [('SAFb', 0xC0600000, 3480),
                              ('SQ1Fb', 0xC0500000, 1000),
                              ('SQ1Bias', 0xC0400000, 4990)]:
        driver = getattr(board, name)
        for i in range(8):
            model = getattr(board.AnalogFrontEnd.Channel[i], name+'Amp')
            resistance = 2*(149.7+shunt)+120
            slope = 2*0.020/16384*24.9*5.02/resistance*1e6
            assert model.currentPerLsb() == pytest.approx(slope)
            assert model.outCurrentToDac(model.dacToOutCurrent(10000)) in (9999, 10000)
            driver.OverrideRaw[i].set(9000+i)
            assert driver.OverrideRaw[i].get() == 9000+i
            assert driver.OverrideRaw[i].address == base+0x8000+4*i


def test_rev1_conversion_defaults_unchanged():
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    front = warm_tdm.FpgaBoardColumnFeb()
    root.add(front)
    root.start()
    try:
        assert front.Channel[0].SAAmp.RF3.get() == 3660
        assert front.Channel[0].SAFbAmp.IOUTFS.get() == pytest.approx(0.0192)
        assert front.Channel[0].SQ1FbAmp.ShuntR.get() == 7680
        assert front.Channel[0].SQ1BiasAmp.ShuntR.get() == 15400
    finally:
        root.stop()


def test_float_pid_column_tree():
    root = pr.Root(pollEn=False, initRead=False, initWrite=False)
    memory = ColumnMemory()
    board = warm_tdm.ColumnBicepBoard(rows=4, useFloatPid=True, ethPresent=False, memBase=memory)
    root.add(board)
    root.start()
    try:
        assert isinstance(board.DataPath.AdcDsp[0], warm_tdm.AdcDspFp)
        assert not memory.writes
    finally:
        root.stop()
