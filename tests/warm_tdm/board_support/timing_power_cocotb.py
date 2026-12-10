#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
# Test methodology:
# - AXI transactions hit production TimingTx; no test-only register decode.
# - Measure pin edges in word-clock ticks, independently of DUT divider state.
# - Deliberately issue invalid and busy writes, including same-value resets,
#   then check readback and uninterrupted pulse spacing. Reset tests stop clocks.
# - PHY/PLL, analog regulation, CDC and row RAM are outside this fixture.
import itertools
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer, with_timeout
from cocotbext.axi import AxiLiteBus, AxiLiteMaster, AxiResp

BICEP = os.environ["BICEP"] == "1"
INIT_LEVELS = int(os.environ["PWR_SYNC_INIT"])
STATIC_MODES = sum(((INIT_LEVELS >> bit) & 1) << (2*bit) for bit in range(3))


async def cycles(dut, n):
    for _ in range(n):
        await RisingEdge(dut.clk)
    await Timer(2, unit="ns")


async def write(bus, addr, value, expected=AxiResp.OKAY):
    tx = await with_timeout(bus.write(addr, value.to_bytes(4, "little")), 5, "us")
    assert tx.resp == expected, (hex(addr), value, tx.resp)


async def read(bus, addr):
    tx = await with_timeout(bus.read(addr, 4), 5, "us")
    assert tx.resp == AxiResp.OKAY
    return int.from_bytes(tx.data, "little")


async def edge_intervals(dut, ticks, mask=7):
    previous = None
    edge_at = None
    intervals = []
    for tick in range(ticks):
        await cycles(dut, 1)
        level = int(dut.powerout.value) & mask
        assert level in (0, mask), "OSC channels must share phase"
        if previous is not None and level != previous:
            if edge_at is not None:
                intervals.append(tick - edge_at)
            edge_at = tick
        previous = level
    return intervals


async def idle(bus):
    await write(bus, 0x80, STATIC_MODES)
    for _ in range(40):
        if await read(bus, 0x88) & 1:
            return
    assert False, "Free-running transition did not complete"


async def stopped_clock_reset(dut, bus, clock_task):
    # Start away from the reset levels so an asynchronous transition is required.
    reset_levels = INIT_LEVELS
    for _ in range(250):
        if int(dut.powerout.value) != reset_levels:
            break
        await cycles(dut, 1)
    else:
        assert False, "OSC did not leave the reset levels"
    clock_task.cancel()
    dut.clk.value = 0
    dut.timingrst.value = 1
    await Timer(20, unit="ns")
    assert int(dut.powerout.value) == reset_levels
    cocotb.start_soon(Clock(dut.clk, 8, unit="ns").start())
    await cycles(dut, 8)  # reset remains asserted through restart
    dut.timingrst.value = 0
    await cycles(dut, 8)
    assert await read(bus, 0x80) == (STATIC_MODES)
    assert await read(bus, 0x84) == (57 if BICEP else 32)
    assert int(dut.powerout.value) == reset_levels


@cocotb.test()
async def register_and_waveform_contract(dut):
    dut.rst.value = 1
    dut.timingrst.value = 1
    clock_task = cocotb.start_soon(Clock(dut.clk, 8, unit="ns").start())
    bus = AxiLiteMaster(AxiLiteBus.from_prefix(dut, "s_axi"), dut.clk, dut.rst,
                        reset_active_level=True)
    await cycles(dut, 8)
    dut.rst.value = 0
    dut.timingrst.value = 0
    await cycles(dut, 8)
    assert await read(bus, 0x80) == (STATIC_MODES)
    assert await read(bus, 0x84) == (57 if BICEP else 32)
    assert int(dut.powerout.value) == (INIT_LEVELS)

    # Status advertises the compiled mask even when all groups are in OSC.
    # Writes must not change it, and bit zero remains the independent idle flag.
    status = await read(bus, 0x88)
    assert status == (INIT_LEVELS << 8) | 1
    await write(bus, 0x88, 0, AxiResp.DECERR)
    assert await read(bus, 0x88) == status

    if not BICEP:
        # Legacy divider range and static-A special case are retained.
        await write(bus, 0x80, 0x15)
        await cycles(dut, 8)
        assert int(dut.powerout.value) == 6
        for divider in (1, 2, 32, 63, 100):
            await write(bus, 0x84, divider)
            await write(bus, 0x80, 0x2A)
            await cycles(dut, 2*divider)
            assert await read(bus, 0x88) == (INIT_LEVELS << 8) | 1
            samples = await edge_intervals(dut, 8*divider, mask=1)
            assert samples and set(samples) == {divider}
        await stopped_clock_reset(dut, bus, clock_task)
        return

    # Independent gate truth tables for the two digital hardware populations.
    # Other masks exercise generic B/C support, without claiming board variants.
    for _ in range(3*57):
        await cycles(dut, 1)
        level = int(dut.powerout.value)
        assert level == INIT_LEVELS
        if INIT_LEVELS == 6:  # reworked digital XOR gates, ENABLE=1
            assert 1 ^ (level & 1) == 1
        elif INIT_LEVELS == 7:  # original digital AND gates, ENABLE=1
            assert 1 & (level & 1) == 1

    # All 64 combinations: invalid writes are atomic and retain readback.
    for modes in itertools.product(range(4), repeat=3):
        word = sum(mode << (2*i) for i, mode in enumerate(modes))
        valid = all(mode in ((INIT_LEVELS >> bit) & 1, 2)
                    for bit, mode in enumerate(modes))
        before = await read(bus, 0x80)
        await write(bus, 0x80, word, AxiResp.OKAY if valid else AxiResp.SLVERR)
        assert await read(bus, 0x80) == (word if valid else before)
    await idle(bus)

    # Range endpoints, zero, old divider, overflow and readback preservation.
    for divider in (0, 1, 32, 52, 63, 69, 0xFFFFFFFF):
        before = await read(bus, 0x84)
        await write(bus, 0x84, divider, AxiResp.SLVERR)
        assert await read(bus, 0x84) == before
        assert int(dut.powerout.value) == INIT_LEVELS

    for divider in range(53, 63):
        await idle(bus)
        await write(bus, 0x84, divider)
        assert await read(bus, 0x84) == divider
        await write(bus, 0x80, 0x2A)
        await cycles(dut, 2*divider)
        assert await read(bus, 0x88) == (INIT_LEVELS << 8)
        # Writes while OSC, even same-value writes, must not reset the counter.
        sampling = cocotb.start_soon(edge_intervals(dut, 12*divider))
        for attempted in (divider, 53, 62, 0, 0xFFFFFFFF):
            await write(bus, 0x84, attempted, AxiResp.SLVERR)
            assert await read(bus, 0x84) == divider
        intervals = await sampling
        assert len(intervals) >= 8 and set(intervals) == {divider}

    # Returning to static levels must complete both polarities of half-cycle.
    # Only watch pins whose static level differs from the starting level.
    from cocotb.utils import get_sim_time
    for starting_level in (0, 7):
        changing_mask = INIT_LEVELS ^ starting_level
        if not changing_mask:
            continue
        await idle(bus)
        await write(bus, 0x84, 57)
        await write(bus, 0x80, 0x2A)
        while int(dut.powerout.value) != (starting_level ^ 7):
            await cycles(dut, 1)
        while int(dut.powerout.value) != starting_level:
            await cycles(dut, 1)
        half_start = get_sim_time(unit="ns")
        stop = cocotb.start_soon(write(bus, 0x80, STATIC_MODES))
        while int(dut.powerout.value) & changing_mask == starting_level & changing_mask:
            await cycles(dut, 1)
        assert get_sim_time(unit="ns") - half_start == 57*8
        await stop
        await idle(bus)
        assert int(dut.powerout.value) == INIT_LEVELS

    # Sequence-boundary gating must still run while physical pins oscillate.
    await write(bus, 0x08, 25)  # row period
    await write(bus, 0x0C, 1)   # one logical row, every boundary starts a sequence
    await write(bus, 0x18, 1)   # hardware mode
    await write(bus, 0x1C, 2)   # PwrSyncEn
    await write(bus, 0x80, 0x2A)
    await write(bus, 0, 1)      # StartRun
    await cycles(dut, 1000)
    assert await read(bus, 0x70) > 5
    intervals = await edge_intervals(dut, 10*57)
    assert set(intervals) == {57}

    await stopped_clock_reset(dut, bus, clock_task)
