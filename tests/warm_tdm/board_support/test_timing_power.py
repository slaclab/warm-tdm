#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
# Test methodology:
# - Compile unmodified production TimingTx, WarmTdmPowerSync, AXI crossbar and
#   8b10b encoder. Cocotb drives real AXI transactions and checks output edges.
# - Ideal clock/reset wiring replaces ClockManager7; no PLL/PHY equivalence is
#   claimed. CDC transport is a same-clock connection in this fixture. Row RAM
#   returns zero and rejects accesses; frequency monitors return a fixed 125 MHz.
# - Test-only architectures use declarations extracted from checked-out sources
#   in isolated libraries. No alternate production entity or build path is added.
# - Check modes/readback, rejection without side effects, divider endpoints,
#   pulse widths, mode transitions, reset and sequence synchronization.
"""Exercise production timing/power controls, excluding vendor clock/PHY IP."""
import re
import shutil
import subprocess

import pytest

from test_board_support import ROOT, HERE, SURF, FLAGS, SOURCES, run_cocotb


@pytest.fixture(scope="module")
def timing_compiled(tmp_path_factory):
    if not shutil.which("ghdl"):
        pytest.skip("GHDL is required")
    build = tmp_path_factory.mktemp("timing_power")
    rtl = ROOT / "firmware/common/warm_tdm/rtl"
    index = {p.stem: p for p in SURF.rglob("*.vhd") if "tests" not in p.parts}

    def command(*args):
        result = subprocess.run(["ghdl", *args], cwd=build, text=True,
                                capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr

    command("-a", *FLAGS, "--work=unisim", str(ROOT / "tests/common/vhdl/unisim_vcomponents.vhd"))
    command("-i", *FLAGS, "--work=surf", *[str(SURF / f) for f in SOURCES],
            *[str(index[n]) for n in ["ArbiterPkg", "AxiLiteCrossbar", "Code8b10bPkg", "Encoder8b10b"]])
    models = {
        "ClockManager7": """
   clkOut <= (others => clkIn);
   rstOut <= (others => rstIn);
   locked <= not rstIn;
""",
        "ClkOutBufDiff": """
   clkOutP <= clkIn;
   clkOutN <= not clkIn;
""",
        "SyncClockFreq": """
   freqOut <= toSlv(125000000, CNT_WIDTH_G);
   freqUpdated <= '0';
   locked <= '1';
   tooFast <= '0';
   tooSlow <= '0';
""",
        "AxiLiteAsync": """
   mAxiReadMaster <= sAxiReadMaster;
   mAxiWriteMaster <= sAxiWriteMaster;
   sAxiReadSlave <= mAxiReadSlave;
   sAxiWriteSlave <= mAxiWriteSlave;
""",
        "AxiDualPortRam": """
   dout <= (others => '0');
   axiReadSlave <= AXI_LITE_READ_SLAVE_EMPTY_DECERR_C;
   axiWriteSlave <= AXI_LITE_WRITE_SLAVE_EMPTY_DECERR_C;
   axiWrValid <= '0';
   axiWrStrobe <= (others => '0');
   axiWrAddr <= (others => '0');
   axiWrData <= (others => '0');
""",
        "TimingSerializer": """
   timingTxDataP <= '0';
   timingTxDataN <= '1';
""",
    }
    for name, body in models.items():
        library = "warm_tdm" if name == "TimingSerializer" else "surf"
        source = (rtl / f"{name}.vhd" if library == "warm_tdm" else index[name]).read_text()
        entity = source[:re.search(r"^architecture\b", source, re.M | re.I).start()]
        path = build / f"{name}_fixture.vhd"
        path.write_text(entity + f"\narchitecture fixture of {name} is\nbegin\n{body}end architecture;\n")
        command("-i", *FLAGS, f"--work={library}", str(path))
    command("-i", *FLAGS, "--work=warm_tdm", *[str(rtl / f) for f in [
        "WarmTdmPkg.vhd", "TimingPkg.vhd", "TimingTx.vhd", "WarmTdmPowerSync.vhd"]])
    command("-i", *FLAGS, str(HERE / "TimingPowerTb.vhd"))
    command("-m", *FLAGS, "TimingPowerTb")
    return build


@pytest.mark.parametrize("bicep,init", [(False, 4)] + [(True, value) for value in range(8)],
                         ids=["Rev1"] + [f"Bicep-CBA-{value:03b}" for value in range(8)])
def test_timing_power(timing_compiled, bicep, init):
    run_cocotb(timing_compiled, bicep, "TimingPowerTb", "timing_power_cocotb", 1,
               pwr_sync_init=init)


def test_legacy_sync_init_override_rejected(timing_compiled):
    result = subprocess.run([
        "ghdl", "-r", *FLAGS, "TimingPowerTb", "-gBOARD_TYPE_G=REV1_C",
        "-gPWR_SYNC_INIT_VALUE_G=7", "--assert-level=error", "--stop-time=1ns",
    ], cwd=timing_compiled, text=True, capture_output=True, timeout=30)
    assert result.returncode != 0
    assert "Legacy power-sync behavior requires" in result.stdout + result.stderr
