#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Behavior checks for actual RTL, excluding FPGA primitives and analog circuits."""
import itertools
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer, with_timeout
from cocotbext.axi import AxiLiteBus, AxiLiteMaster, AxiResp

BICEP = os.environ["BICEP"] == "1"


async def settle(dut, count=8):
    for _ in range(count):
        await RisingEdge(dut.clk)
    await Timer(2, unit="ns")


async def setup(dut):
    for name in ("rst", "locked", "railgood", "boardid", "cfgA", "cfgB", "cfgC",
                 "pulse", "thermp", "thermn", "powerclk"):
        getattr(dut, name.lower()).value = 0
    dut.tempalertl.value = 1
    dut.initidle.value = 1
    dut.initdone.value = 0
    dut.initerror.value = 0
    master = AxiLiteMaster(AxiLiteBus.from_prefix(dut, "s_axi"), dut.clk,
                           dut.rst, reset_active_level=True)
    cocotb.start_soon(Clock(dut.clk, 8, unit="ns").start())
    dut.rst.value = 1
    await settle(dut)
    dut.rst.value = 0
    await settle(dut)
    return master


async def read(master, addr):
    result = await with_timeout(master.read(addr, 4), 2, "us")
    assert result.resp == AxiResp.OKAY
    return int.from_bytes(result.data, "little")


async def write(master, addr, value, response=AxiResp.OKAY):
    result = await with_timeout(master.write(addr, value.to_bytes(4, "little")), 2, "us")
    assert result.resp == response


@cocotb.test()
async def config_reset_status_and_compatibility(dut):
    master = await setup(dut)
    assert await read(master, 0x00) == 1
    assert int(dut.anapwren.value) == 0
    assert int(dut.amppdb.value) == (0 if BICEP else 255)
    assert await read(master, 0x30) == int(BICEP)
    assert await read(master, 0x34) == (7 if BICEP else 0)
    assert await read(master, 0x38) == 0

    # Carrier identity never replaces the independent PGP ring address.
    dut.boardid.value = 5
    await settle(dut)
    assert await read(master, 0x2C) == 5
    for addr, expected in ((0x30, int(BICEP)), (0x34, 7 if BICEP else 0)):
        await write(master, addr, 0xFFFFFFFF, AxiResp.DECERR)
        assert await read(master, addr) == expected
    await write(master, 0x28, 0xA7)
    await write(master, 0x24, 0x59)
    assert int(dut.groupid.value) == 0xA7
    assert int(dut.filteren.value) == 0x59

    # Each asynchronous rail input is visible separately, including falling bits.
    for raw in [1 << i for i in range(11)] + [0x7FF, 0x555, 0]:
        await Timer(3, unit="ns")
        dut.railgood.value = raw
        await settle(dut)
        assert await read(master, 0x38) == (raw if BICEP else 0)
        assert int(dut.anapwren.value) == 0

    # Both profiles request power at reset and enable it once timing locks.
    dut.locked.value = 1
    await settle(dut)
    assert await read(master, 0) == 3
    assert int(dut.anapwren.value) == 1
    assert int(dut.amppdb.value) == (0 if BICEP else 255)
    await write(master, 0, 0)
    await settle(dut)
    assert await read(master, 0) == 0
    dut.locked.value = 0
    await settle(dut)
    await write(master, 0, 1)
    await settle(dut)
    assert await read(master, 0) == 1  # requested, not enabled
    dut.locked.value = 1
    await settle(dut)
    assert await read(master, 0) == 3
    # Status still means the enable output; it is not measured rail readiness.
    assert await read(master, 0x38) == 0
    dut.locked.value = 0
    await settle(dut)
    assert await read(master, 0) == 3  # existing sticky-enable behavior retained
    await write(master, 0, 0)
    await settle(dut)
    assert await read(master, 0) == 0
    assert int(dut.amppdb.value) == (0 if BICEP else 255)

    # Warm reset restores the power request, but keeps DAC outputs disabled.
    dut.locked.value = 1
    dut.railgood.value = 0x7FF
    dut.rst.value = 1
    await settle(dut)
    assert int(dut.anapwren.value) == 0
    dut.rst.value = 0
    await settle(dut)
    assert await read(master, 0) == 3
    assert await read(master, 0x28) == 0
    assert await read(master, 0x24) == 0
    if BICEP:
        assert await read(master, 0x3C) == 0
        assert int(dut.amppdb.value) == 0
        # Qualification and initialization proceed without a host power write.
        await settle(dut, 30)
        assert int(dut.initrequest.value) == 1
        dut.initidle.value = 0
        dut.initdone.value = 1
        await settle(dut, 24)
        assert await read(master, 0x40) & 3 == 1  # ready, outputs still disabled
        assert int(dut.dacenable.value) == 0
        assert int(dut.amppdb.value) == 0


@cocotb.test()
async def power_modes_reset_and_stopped_clock(dut):
    await setup(dut)
    # Both profiles must reach their reset levels without a power-clock edge.
    assert int(dut.powerout.value) == (6 if BICEP else 4)
    levels = [0, 1, 1] if BICEP else [0, 0, 1]
    phase = 1
    for modes in itertools.product(range(4), repeat=3):
        dut.cfga.value, dut.cfgb.value, dut.cfgc.value = modes
        for reset, pulse in ((0, 0), (0, 1), (0, 1), (1, 1), (0, 0)):
            dut.rst.value = reset
            dut.pulse.value = pulse
            await Timer(3, unit="ns")
            if reset:
                assert int(dut.powerout.value) == (6 if BICEP else 4)  # no clock edge required
            dut.powerclk.value = 1
            await Timer(3, unit="ns")
            if BICEP:
                if pulse:
                    phase ^= 1
                    levels = [phase if mode == 2 else int(i != 0) for i, mode in enumerate(modes)]
                if reset:
                    phase = 1
                    levels = [0, 1, 1]
            else:
                for i, mode in enumerate(modes):
                    if mode == 0: levels[i] = 0
                    if mode == 1: levels[i] = int(i != 0)
                    if mode == 2 and pulse: levels[i] ^= 1
                if reset: levels = [0, 0, 1]
            expected = sum(bit << i for i, bit in enumerate(levels))
            assert int(dut.powerout.value) == expected, (modes, reset, pulse)
            dut.powerclk.value = 0
            await Timer(3, unit="ns")
    dut.rst.value = 1
    await Timer(100, unit="ns")
    assert int(dut.powerout.value) == (6 if BICEP else 4)


@cocotb.test()
async def thermistor_pad_mapping(dut):
    await setup(dut)
    # Independently transcribed physical pad order, not imported RTL constants.
    channels = [0, 8, 1, 9, 2, 10, 3, 11] if BICEP else [9, 10, 1, 11, 0, 3, 2, 8]
    for side in ("p", "n"):
        for i, channel in enumerate(channels):
            dut.thermp.value = 0
            dut.thermn.value = 0
            getattr(dut, "therm" + side).value = 1 << i
            await Timer(1, unit="ns")
            assert int(getattr(dut, "aux" + side).value) == 1 << channel
            assert int(getattr(dut, "aux" + ("n" if side == "p" else "p")).value) == 0
    dut.thermp.value = 255
    dut.thermn.value = 255
    await Timer(1, unit="ns")
    assert int(dut.auxp.value) == sum(1 << i for i in channels)
    assert int(dut.auxn.value) == sum(1 << i for i in channels)


@cocotb.test()
async def dac_readiness_faults_and_recovery(dut):
    master = await setup(dut)
    # The asynchronous alert now has a synchronizer, for both profiles.
    dut.tempalertl.value = 0
    await settle(dut)
    assert await read(master, 0x18) == 0
    dut.tempalertl.value = 1
    await settle(dut)
    assert await read(master, 0x18) == 1
    if not BICEP:
        await write(master, 0x3C, 1, AxiResp.DECERR)
        assert int(dut.dacenable.value) == 1
        return

    async def power_off():
        await write(master, 0, 0)
        await settle(dut)
        assert await read(master, 0x44) == 0
        assert int(dut.dacenable.value) == 0
        dut.initdone.value = 0
        dut.initerror.value = 0
        dut.initidle.value = 1

    async def finish_init():
        await settle(dut, 30)
        assert int(dut.initrequest.value) == 1
        assert await read(master, 0x40) & 3 == 0
        dut.initidle.value = 0
        dut.initdone.value = 1
        await settle(dut, 24)
        assert await read(master, 0x40) & 3 == 1
        await write(master, 0x3C, 1)
        await settle(dut)
        assert await read(master, 0x40) & 3 == 3
        assert int(dut.amppdb.value) == 255

    dut.locked.value = 1
    await write(master, 0, 1)
    # A request made before readiness is not queued for automatic activation.
    await write(master, 0x3C, 1)
    assert await read(master, 0x3C) == 0
    await settle(dut, 16400)
    assert await read(master, 0x44) == 1  # missing rails/idle/lock timeout
    assert int(dut.initrequest.value) == 0
    await power_off()
    dut.railgood.value = 0x7FF
    # A stale done indication cannot satisfy a new initialization.
    dut.initidle.value = 0
    dut.initdone.value = 1
    await write(master, 0, 1)
    await settle(dut, 40)
    assert int(dut.initrequest.value) == 0
    dut.initidle.value = 1
    dut.initdone.value = 0
    await finish_init()

    # Loss of any rail inhibits the pads and starts a fresh idle handshake.
    dut.railgood.value = 0x7FE
    await settle(dut)
    assert int(dut.dacenable.value) == 0
    assert int(dut.initrequest.value) == 0
    assert await read(master, 0x3C) == 0
    assert await read(master, 0x44) & 4
    dut.railgood.value = 0x7FF
    await settle(dut, 40)
    assert int(dut.initrequest.value) == 0  # done is still stale
    dut.initdone.value = 0
    dut.initidle.value = 1
    await finish_init()

    # Timing loss is handled entirely by the live AXI clock domain.
    dut.locked.value = 0
    await settle(dut)
    assert int(dut.amppdb.value) == 0
    assert int(dut.initrequest.value) == 0
    assert await read(master, 0x44) & 8
    assert await read(master, 0) == 3  # analog supply retains sticky meaning
    dut.initdone.value = 0
    dut.initidle.value = 1
    dut.locked.value = 1
    await finish_init()
    await power_off()
    await write(master, 0, 1)
    await settle(dut, 16500)
    assert await read(master, 0x44) == 2  # engine completion timeout
    await power_off()
    await write(master, 0, 1)
    await settle(dut, 40)
    dut.initerror.value = 1
    await settle(dut)
    assert await read(master, 0x44) == 16
    assert int(dut.initrequest.value) == 0

    await power_off()
    dut.locked.value = 0
    await settle(dut)
    await write(master, 0, 1)
    await settle(dut, 16400)
    assert await read(master, 0) == 1  # no initial clock: supply never enabled
    assert await read(master, 0x44) == 1
