#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
# Test methodology:
# - Extract the two production TimingTx frequency-monitor instantiations and
#   elaborate them with real SURF SyncClockFreq, synchronizers and inferred RAM.
# - Deliberately different reference/word frequencies stress the asynchronous
#   constraint policy. Check destination-edge updates and progress. Production
#   clocks are related 125 MHz derivatives; this is not a model of their PLL
#   phase/skew and a bypass failure here does not prove historical hardware failure.
# - Scale the declared reference frequency to shorten the measurement window;
#   this checks CDC integration, not frequency calibration, metastability or STA.
"""Check TimingTx frequency results cross into the register bank's domain."""
import shutil
import subprocess

import pytest

from test_board_support import ROOT, SURF, FLAGS


def test_timing_frequency_cdc(tmp_path):
    if not shutil.which("ghdl"):
        pytest.skip("GHDL is required")
    names = [
        "StdRtlPkg", "TextUtilPkg", "Synchronizer", "SynchronizerVector",
        "RstSync", "SynchronizerFifo", "SyncClockFreq", "FifoAsync",
        "FifoWrFsm", "FifoRdFsm", "FifoOutputPipeline",
        "SimpleDualPortRam", "SimpleDualPortRamInferred",
    ]
    index = {p.stem: p for p in SURF.rglob("*.vhd") if "tests" not in p.parts}
    source = (ROOT / "firmware/common/warm_tdm/rtl/TimingTx.vhd").read_text()
    instances = []
    for label in ("U_SyncClockFreq_REF", "U_SyncClockFreq_WORD"):
        instances.append(label + source.split(label, 1)[1].split(";", 1)[0] + ";")
    bench = tmp_path / "TimingFrequencyCdcTb.vhd"
    bench.write_text("""
library ieee;
use ieee.std_logic_1164.all;
library surf;
use surf.StdRtlPkg.all;
entity TimingFrequencyCdcTb is end entity;
architecture test of TimingFrequencyCdcTb is
   constant TPD_G : time := 1 ns;
   constant AXIL_CLK_FREQ_G : real := 12500.0;
   signal axilClk, wordClk, timingRefClk : sl := '0';
   signal refClkFreq, wordClkFreq : slv(31 downto 0);
   signal refChanges, wordChanges : natural := 0;
begin
   axilClk <= not axilClk after 4 ns;
   wordClk <= not wordClk after 5 ns;
   timingRefClk <= not timingRefClk after 6 ns;
""" + "\n".join(instances) + """
   process (refClkFreq) is
   begin
      if now > 100 ns and refClkFreq'event then
         assert wordClk = '1' and wordClk'last_event = TPD_G
            report "Reference frequency changed outside destination clock edge" severity failure;
         refChanges <= refChanges + 1;
      end if;
   end process;
   process (wordClkFreq) is
   begin
      if now > 100 ns and wordClkFreq'event then
         assert wordClk = '1' and wordClk'last_event = TPD_G
            report "Word frequency changed outside destination clock edge" severity failure;
         wordChanges <= wordChanges + 1;
      end if;
   end process;
   process is
   begin
      wait for 20 us;
      assert refChanges > 1 and wordChanges > 1
         report "Both frequency monitors must deliver changing results" severity failure;
      report "Frequency CDC passed";
      std.env.stop;
      wait;
   end process;
end architecture;
""")

    def command(*args):
        result = subprocess.run(["ghdl", *args], cwd=tmp_path, text=True,
                                capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout + result.stderr

    command("-i", *FLAGS, "--work=surf", *[str(index[n]) for n in names])
    command("-i", *FLAGS, str(bench))
    command("-m", *FLAGS, "TimingFrequencyCdcTb")
    output = command("-r", *FLAGS, "TimingFrequencyCdcTb", "--assert-level=error",
                     "--ieee-asserts=disable", "--stop-time=21us")
    assert "Frequency CDC passed" in output
