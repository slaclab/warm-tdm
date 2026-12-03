#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Decode carrier WRT/IQSEL pins into bank/channel names, then compare RS wiring.

Expected connector wiring comes from BICEP ROW PDF p81 and the existing Rev1
contract, independently of WarmTdmPkg's numeric maps. AD9767 IQSEL high selects
port 1 (even bank channel), low selects port 2 (odd bank channel).
"""
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer
from cocotbext.axi import AxiLiteBus, AxiLiteMaster, AxiResp

BANKS = ('SAFB', 'SQ1FB', 'SQ1BIAS', 'AUX')


def connector_output(rs, bicep):
    if bicep:
        return BANKS[rs // 8], 7 - rs % 8
    return ('AUX', 'SQ1FB', 'SQ1BIAS', 'SAFB')[rs % 4], 7 - rs // 4


@cocotb.test()
async def physical_row_paths(d):
    bicep = os.environ['BICEP'] == '1'
    for name in ('rst', 'initrequest', 'outputenable', 'running', 'startrun',
                 'stagenextrow', 'rowstrobe', 'logicalrow', 'nextlogicalrow'):
        getattr(d, name).value = 0
    cocotb.start_soon(Clock(d.clk, 10, unit='ns').start())
    cocotb.start_soon(Clock(d.timingclk, 8, unit='ns').start())
    master = AxiLiteMaster(AxiLiteBus.from_prefix(d, 's_axi'), d.clk, d.rst)
    writes = []
    latches = {}
    outputs = {}
    clock_edges = []

    async def observe_pins():
        prev_wrt = prev_clk = prev_sel = 0
        while True:
            await RisingEdge(d.timingclk)
            await Timer(2, unit='ns')  # TPD_G = 1 ns
            wrt, clk, sel, code = (int(getattr(d, n).value)
                                   for n in ('dacwrt', 'dacclk', 'dacsel', 'dacdb'))
            if bicep:
                changed = sel ^ prev_sel
                assert not changed & (wrt | clk | prev_wrt | prev_clk), 'IQSEL changed at a strobe edge'
            for chip in range(16):
                if (wrt & ~prev_wrt) & (1 << chip):
                    channel = 2*(chip % 4) + (0 if sel & (1 << chip) else 1)
                    key = BANKS[chip // 4], channel
                    writes.append((*key, code))
                    latches[key] = code
                if (clk & ~prev_clk) & (1 << chip):
                    for channel in (2*(chip % 4), 2*(chip % 4)+1):
                        key = BANKS[chip // 4], channel
                        if key in latches:
                            outputs[key] = latches[key]
            if clk & ~prev_clk:
                clock_edges.append(clk)
            prev_wrt, prev_clk, prev_sel = wrt, clk, sel

    monitor = cocotb.start_soon(observe_pins())

    async def write(address, value):
        result = await master.write(address, value.to_bytes(4, 'little'))
        assert result.resp == AxiResp.OKAY

    async def read(address):
        result = await master.read(address, 4)
        assert result.resp == AxiResp.OKAY
        return int.from_bytes(result.data, 'little')

    async def pulse(signal):
        await FallingEdge(d.timingclk)
        signal.value = 1
        await FallingEdge(d.timingclk)
        signal.value = 0

    async def settle():
        await Timer(500, unit='ns')

    expected_initial = {(bank, channel, 0x2000) for bank in BANKS for channel in range(8)}

    async def check_initialization(start):
        for _ in range(150):
            await Timer(8, unit='ns')
            if int(d.initdone.value):
                break
        assert int(d.initdone.value)
        await Timer(80, unit='ns')
        assert len(writes[start:]) == 32
        assert set(writes[start:]) == expected_initial
        assert outputs == {(bank, ch): value for bank, ch, value in expected_initial}

    d.rst.value = 1
    await Timer(200, unit='ns')
    d.rst.value = 0
    await settle()
    assert not writes
    d.initrequest.value = 1
    await check_initialization(0)
    d.outputenable.value = 1
    await write(0x04, 2)  # Use a nonzero row board address.
    await write(0x00, 1)  # MANUAL

    # All 32 ManualSet outputs; the characterization command leaves tables intact.
    for rs in range(32):
        start = len(writes)
        await write(0x18, ((0x100+rs) << 8) | rs)
        await settle()
        assert writes[start:] == [(*connector_output(rs, bicep), 0x100+rs)]
        assert outputs[connector_output(rs, bicep)] == 0x100+rs
        assert await read(0x4000+rs*4) == 0x2000
        assert await read(0x5000+rs*4) == 0x2000

    on_codes = [0x500+rs for rs in range(32)]
    off_codes = [0x1100+rs for rs in range(32)]
    # Each FasOn/FasOff write in MANUAL mode actuates that physical RS output.
    for base, codes in ((0x4000, on_codes), (0x5000, off_codes)):
        for rs, code in enumerate(codes):
            start = len(writes)
            await write(base+rs*4, code)
            await settle()
            assert writes[start:] == [(*connector_output(rs, bicep), code)]
            assert outputs[connector_output(rs, bicep)] == code
            assert await read(base+rs*4) == code

    # Manual logical-row commands exercise both RowMap bytes, then filtering.
    await write(0x1000+17*4, ((0x40 | 25) << 8) | (0x40 | 6))
    for register, codes in ((0x10, on_codes), (0x14, off_codes)):
        start = len(writes)
        await write(register, 17)
        await settle()
        assert writes[start:] == [(*connector_output(rs, bicep), codes[rs]) for rs in (6, 25)]
    await write(0x1000+18*4, ((0x20 | 7) << 8) | (0x80 | 5))  # other board / disabled
    for register in (0x10, 0x14):
        start = len(writes)
        await write(register, 18)
        await settle()
        assert writes[start:] == []

    # Non-identity logical map, exercising every RS and high slots 96..127.
    physical_rows = [(i*7) % 32 for i in range(32)]
    for i, rs in enumerate(physical_rows):
        await write(0x1000+(96+i)*4, 0x8000 | 0x40 | rs)
    await write(0x00, 0)  # TIMING
    d.running.value = 1
    await pulse(d.startrun)
    for i, rs in enumerate(physical_rows):
        start, clocks_before = len(writes), len(clock_edges)
        previous_outputs = dict(outputs)
        d.logicalrow.value = 96+i-1 if i else 0
        d.nextlogicalrow.value = 96+i
        await pulse(d.stagenextrow)
        await settle()
        expected = [] if i == 0 else [(*connector_output(physical_rows[i-1], bicep), off_codes[physical_rows[i-1]])]
        expected.append((*connector_output(rs, bicep), on_codes[rs]))
        assert writes[start:] == expected
        assert len(clock_edges) == clocks_before, 'DAC clocked before row strobe'
        assert outputs == previous_outputs
        await pulse(d.rowstrobe)
        await Timer(150, unit='ns')
        assert outputs == {connector_output(n, bicep): (on_codes[n] if n == rs else off_codes[n])
                           for n in range(32)}
    d.running.value = 0
    await settle()

    # Board-level inhibition applies equally to the mapping's manual path.
    await write(0x00, 1)
    d.outputenable.value = 0
    await settle()
    start = len(writes)
    await write(0x18, (0x234 << 8) | 31)
    await write(0x4000, 0x456)
    await settle()
    assert len(writes) == start
    d.outputenable.value = 1
    await settle()
    assert len(writes) == start, 'Disabled writes replayed after enabling'

    # Initialization and timing reset cover every DAC exactly once, independent
    # of the connector permutation and previously programmed RowMap/Fas tables.
    d.outputenable.value = 0
    d.initrequest.value = 0
    await settle()
    assert not int(d.initdone.value)
    start = len(writes)
    d.initrequest.value = 1
    await check_initialization(start)
    start = len(writes)
    d.rst.value = 1
    await Timer(200, unit='ns')
    d.rst.value = 0
    await check_initialization(start)
    assert not monitor.done()
