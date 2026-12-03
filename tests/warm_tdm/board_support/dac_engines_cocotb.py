#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Decode physical serial and parallel DAC writes independently of the FSMs."""
import os
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer, with_timeout
from cocotb.utils import get_sim_time
from cocotbext.axi import AxiLiteBus, AxiLiteMaster, AxiResp


@cocotb.test()
async def initialization_and_transaction_recovery(d):
    bicep = os.environ['BICEP'] == '1'
    fe_chips = 2 if bicep else 3
    d.rst.value = 1
    d.initrequest.value = 0
    d.outputenable.value = 0
    d.timingclk.value = 0
    d.running.value = 0
    d.stagenextrow.value = 0
    d.rowstrobe.value = 0
    master = AxiLiteMaster(AxiLiteBus.from_prefix(d, 's_axi'), d.clk, d.rst,
                           reset_active_level=True)
    cocotb.start_soon(Clock(d.clk, 8, unit='ns').start())
    timing = cocotb.start_soon(Clock(d.timingclk, 8, unit='ns').start())
    await Timer(2, unit='ns')
    # The legacy TES power-up pulse is independent of AXI reset. BICEP LDAC
    # belongs to the initialization engine until outputs are enabled.
    assert int(d.tesldacl.value) == int(bicep)
    await Timer(98, unit='ns')
    d.rst.value = 0
    await Timer(100, unit='ns')
    fe, tes, fast, row = [], [], [], []

    async def serial(prefix, chips, edge, sink):
        cs, sclk, data = (getattr(d, prefix+n) for n in ('csl', 'sclk', 'mosi'))
        prev_cs, prev_clk, bits, chip = (1 << chips)-1, 0, [], None
        # Sample between FPGA events, decode the device's actual capture edge.
        while True:
            await Timer(2, unit='ns')
            now_cs, now_clk = int(cs.value), int(sclk.value)
            if prev_cs == (1 << chips)-1 and now_cs != prev_cs:
                assert now_cs.bit_count() == chips-1
                chip = ((~now_cs) & ((1 << chips)-1)).bit_length()-1
                bits = []
            if now_cs != (1 << chips)-1 and now_clk != prev_clk and now_clk == edge:
                bits.append(int(data.value))
            if now_cs == (1 << chips)-1 and prev_cs != now_cs:
                sink.append((chip, len(bits), int(''.join(map(str, bits)), 2)))
            prev_cs, prev_clk = now_cs, now_clk

    async def parallel(prefix, chips, sink):
        prev, prev_clk, prev_sel, prev_db = 0, 0, 0, 0
        wrise = [0]*chips
        cr = [0]*chips
        fall = [-100]*chips
        sel_change = [-100]*chips
        db_change = -100
        while True:
            await Timer(2, unit='ns')
            now = get_sim_time(unit='ns')
            wrt = int(getattr(d, prefix+'wrt').value)
            clk = int(getattr(d, prefix+'clk').value)
            sel = int(getattr(d, prefix+'sel').value)
            db = int(getattr(d, prefix+'db').value)
            active = int(d.initrequest.value)
            if db != prev_db:
                if active:
                    assert all(now-t >= 1.5 for t in wrise)
                db_change = now
            for chip in range(chips):
                bit = 1 << chip
                if (prev & ~wrt) & bit:
                    if active:
                        assert now-wrise[chip] >= 3.5
                    fall[chip] = now
                if (prev_clk & ~clk) & bit:
                    if active:
                        assert now-cr[chip] >= 3.5
                    fall[chip] = now
                if (sel ^ prev_sel) & bit:
                    if active:
                        assert not (wrt & bit or clk & bit), 'IQSEL changed while a strobe was high'
                        assert now-fall[chip] >= 0.5, 'IQSEL hold after falling strobe'
                    sel_change[chip] = now
                if (wrt & ~prev) & bit:
                    if active:
                        assert now-db_change >= 2.0
                        assert now-sel_change[chip] >= 0.5
                    wrise[chip] = now
                    sink.append((chip, (sel >> chip) & 1, db))
                if (clk & ~prev_clk) & bit:
                    if active:
                        assert now-sel_change[chip] >= 0.5
                    cr[chip] = now
            prev, prev_clk, prev_sel, prev_db = wrt, clk, sel, db

    async def check_tes_load():
        was_high = True
        while True:
            await Timer(2, unit='ns')
            high = bool(int(d.tesldacl.value))
            if bicep and was_high and not high and not int(d.outputenable.value):
                assert len(tes) >= 8 and tes[-8:] == [(chip, 16, 0) for chip in range(8)]
            was_high = high

    cocotb.start_soon(check_tes_load())
    cocotb.start_soon(serial('fe', fe_chips, 0, fe))  # AD5679 samples falling SCLK
    cocotb.start_soon(serial('tes', 8, 1, tes))  # AD5542 samples rising SCLK
    cocotb.start_soon(parallel('fast', 4, fast))
    cocotb.start_soon(parallel('row', 16, row))
    await Timer(500, unit='ns')
    assert not fast and not row  # Neither controller may initialize this early.
    await Timer(1500, unit='ns')
    assert int(d.feresetl.value) == (0 if bicep else 7)
    assert int(d.feldacl.value) == (1 << fe_chips)-1
    assert int(d.tesldacl.value) == 1
    assert int(d.tesdelatch.value) == 0

    async def write_word(address, value):
        result = await master.write(address, value.to_bytes(4, 'little'))
        assert result.resp == AxiResp.OKAY

    async def read_word(address):
        result = await master.read(address, 4)
        assert result.resp == AxiResp.OKAY
        return int.from_bytes(result.data, 'little')

    # Existing control offsets and full-word write requirement survive the move.
    assert await read_word(0x1100) == 0
    assert await read_word(0x1104) == 0xFFFFFFFF
    result = await master.write(0x1100, b'\xa5')
    assert result.resp == AxiResp.DECERR
    assert await read_word(0x1100) == 0
    await write_word(0x1100, 0xA5)
    await write_word(0x1104, 0)
    assert await read_word(0x1100) == 0xA5
    assert await read_word(0x1104) == 0
    assert int(d.tesdelatch.value) == (0 if bicep else 0xA5)
    assert int(d.tesldacl.value) == int(bicep)

    async def timed_update(enabled):
        before = len(fast)
        d.running.value = 1
        d.stagenextrow.value = 1
        await Timer(8, unit='ns')
        d.stagenextrow.value = 0
        await Timer(500, unit='ns')
        d.rowstrobe.value = 1
        await Timer(8, unit='ns')
        d.rowstrobe.value = 0
        await Timer(100, unit='ns')
        d.running.value = 0
        if enabled:
            assert len(fast)-before == 8
            assert set(fast[before:]) == {(chip, sel, 16383)
                                         for chip in range(4) for sel in range(2)}
        else:
            assert len(fast) == before
        assert int(d.done.value) & 3 == 3

    if not bicep:
        # Existing one-shot behavior still starts without BICEP qualification.
        assert len(fast) == 8 and {v for _, _, v in fast} == {16383}
        assert len(row) == 32 and {v for _, _, v in row} == {8192}
        d.initrequest.value = 1
        await Timer(5, unit='us')
        d.initrequest.value = 0
        await Timer(5, unit='us')
        assert len(fast) == 8 and len(row) == 32
        assert not fe and not tes  # Legacy never starts automatic SPI writes.
        assert int(d.idle.value) == 1 and int(d.done.value) == 3
        assert int(d.error.value) == 0
        # All three legacy selects and all eight TES selects remain host-driven,
        # even with both initialization and output-enable inputs low.
        for chip in range(3):
            address = chip*1024 + (0x30+chip)*4
            await write_word(address, 0x1234+chip)
            assert await read_word(address) == 0x1234+chip
        for chip in range(8):
            await write_word(0x2000+chip*4, 0x5670+chip)
            assert await read_word(0x2000+chip*4) == 0x5670+chip
        assert fe == [(chip, 24, ((0x30+chip) << 16) | (0x1234+chip))
                      for chip in range(3)]
        assert tes == [(chip, 16, 0x5670+chip) for chip in range(8)]
        await write_word(0x1104, 1)
        assert int(d.tesldacl.value) == 1
        await timed_update(True)
        # Reset clears controls without retriggering TES power-up LDAC, while
        # the board's timed controller repeats the parallel DAC delay/programming.
        before_fast, before_row = len(fast), len(row)
        d.rst.value = 1
        await Timer(100, unit='ns')
        assert int(d.tesdelatch.value) == 0 and int(d.tesldacl.value) == 1
        assert int(d.feresetl.value) == 7 and int(d.feldacl.value) == 7
        d.rst.value = 0
        await Timer(500, unit='ns')
        assert (len(fast), len(row)) == (before_fast, before_row)
        await Timer(2, unit='us')
        assert len(fast)-before_fast == 8 and len(row)-before_row == 32
        assert {v for _, _, v in fast[before_fast:]} == {16383}
        assert {v for _, _, v in row[before_row:]} == {8192}
        assert int(d.done.value) == 3
        return
    assert not fe and not tes and not fast and not row
    denied = await master.write(0xC0, b'\x01\x00\x00\x00')
    assert denied.resp == AxiResp.SLVERR

    async def wait_done():
        for _ in range(1200):
            if int(d.done.value) == 7:
                return
            await Timer(100, unit='ns')
        assert False, f'Initialization timed out: done={d.done.value}'

    expected_fe = [(0, 24, 0x700001), (1, 24, 0x700001)] + [
        (chip, 24, (0x30+channel) << 16) for chip in range(2) for channel in range(16)]
    expected_tes = [(chip, 16, 0) for chip in range(8)]
    expected_fast = {(chip, sel, 8192) for chip in range(4) for sel in range(2)}
    expected_row = {(chip, sel, 8192) for chip in range(16) for sel in range(2)}
    d.initrequest.value = 1
    await wait_done()
    assert fe == expected_fe
    assert tes == expected_tes
    assert len(fast) == 8 and set(fast) == expected_fast
    assert len(row) == 32 and set(row) == expected_row
    assert int(d.fastclk.value) == 0 and int(d.rowclk.value) == 0
    assert int(d.tesldacl.value) == 1
    assert int(d.error.value) == 0
    # Shadow reads still use the established register map.
    readback = await master.read(0x1C0, 4)
    assert readback.resp == AxiResp.OKAY and int.from_bytes(readback.data, 'little') == 1
    assert int(d.feresetl.value) == 3 and int(d.feldacl.value) == 3
    # Saved controls remain masked through initialization and take effect only
    # with explicit output enable from the startup controller.
    assert int(d.tesdelatch.value) == 0 and int(d.tesldacl.value) == 1
    denied = await master.write(0x2000, b'\x01\x00\x00\x00')
    assert denied.resp == AxiResp.SLVERR
    await timed_update(False)

    async def set_enable_at_clock_boundary(value, old_pins, new_pins):
        # Change enable between edges: selection must hold until the next AXI
        # rising edge, then publish the new relay/LDAC pair together (TPD=1 ns).
        await FallingEdge(d.clk)
        await Timer(1, unit='ns')
        d.outputenable.value = value
        await Timer(1, unit='ns')
        assert (int(d.tesdelatch.value), int(d.tesldacl.value)) == old_pins
        await RisingEdge(d.clk)
        await Timer(2, unit='ns')
        assert (int(d.tesdelatch.value), int(d.tesldacl.value)) == new_pins

    await set_enable_at_clock_boundary(1, (0, 1), (0xA5, 0))
    await set_enable_at_clock_boundary(0, (0xA5, 0), (0, 1))
    await set_enable_at_clock_boundary(1, (0, 1), (0xA5, 0))
    await Timer(100, unit='ns')
    await timed_update(True)
    assert int(d.tesdelatch.value) == 0xA5 and int(d.tesldacl.value) == 0
    await write_word(0x1104, 1)
    assert int(d.tesldacl.value) == 1
    for chip in range(8):
        await write_word(0x2000+chip*4, 0x5670+chip)
        assert await read_word(0x2000+chip*4) == 0x5670+chip
    assert tes[8:] == [(chip, 16, 0x5670+chip) for chip in range(8)]
    for addr in (0x180, 0x1C0):  # software reset/internal reference are startup-owned
        denied = await master.write(addr, b'\x00\x00\x00\x00')
        assert denied.resp == AxiResp.SLVERR
    assert fe == expected_fe
    # The Bicep functional map uses every channel on both slow DACs. Check
    # normal host writes as well as the startup sequence with a pin decoder.
    host_fe = []
    for chip in range(2):
        for channel in range(16):
            code = 0x1200 + 16*chip + channel
            address = chip*1024 + (0x30+channel)*4
            await write_word(address, code)
            assert await read_word(address) == code
            host_fe.append((chip, 24, ((0x30+channel) << 16) | code))
    assert fe == expected_fe + host_fe

    # Revoke while a host transfer is shifting. It must finish its AXI response
    # before a subsequent initialization can acquire the serial engine.
    pending = cocotb.start_soon(master.write(0xC0, b'\x34\x12\x00\x00'))
    await Timer(500, unit='ns')
    d.initrequest.value = 0
    d.outputenable.value = 0
    result = await with_timeout(pending, 10, 'us')
    assert result.resp == AxiResp.OKAY
    await Timer(100, unit='ns')
    assert int(d.done.value) == 0 and int(d.idle.value) == 1
    assert fe[-1] == (0, 24, 0x301234)
    assert int(d.feresetl.value) == 0
    assert int(d.tesdelatch.value) == 0 and int(d.tesldacl.value) == 1
    before = len(fe), len(tes), len(fast), len(row)
    d.initrequest.value = 1
    await wait_done()
    assert fe[before[0]:] == expected_fe
    assert tes[before[1]:] == expected_tes
    assert len(fast)-before[2] == 8 and set(fast[before[2]:]) == expected_fast
    assert len(row)-before[3] == 32 and set(row[before[3]:]) == expected_row
    # Stop the timing clock: serial work may finish, but parallel done cannot
    # acknowledge a fresh request until the clock resumes.
    timing.cancel()
    d.initrequest.value = 0
    await Timer(1, unit='us')
    assert int(d.done.value) & 3 == 3  # stale completion, requiring idle handshake
    assert int(d.parallelidle.value) == 0
    timing = cocotb.start_soon(Clock(d.timingclk, 8, unit='ns').start())
    await Timer(100, unit='ns')
    assert int(d.done.value) == 0
    assert int(d.parallelidle.value) == 3

    # Also abort an automatic sequence, then require the complete sequence again.
    d.initrequest.value = 1
    await Timer(500, unit='ns')
    d.initrequest.value = 0
    await Timer(4, unit='us')
    assert int(d.done.value) == 0 and int(d.idle.value) == 1
    before_fe, before_tes = len(fe), len(tes)
    d.initrequest.value = 1
    await wait_done()
    assert fe[before_fe:] == expected_fe
    assert tes[before_tes:] == expected_tes
