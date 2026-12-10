#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""BICEP and legacy carrier support: production RTL with no FPGA IP models."""
from pathlib import Path
import os
import re
import shutil
import signal
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SURF = ROOT / "firmware/submodules/surf"
FLAGS = ["--std=08", "-fsynopsys", "-frelaxed-rules", "-O2"]
SOURCES = [
    "base/general/rtl/StdRtlPkg.vhd",
    "base/general/rtl/TextUtilPkg.vhd",
    "axi/axi4/rtl/AxiPkg.vhd",
    "axi/axi-stream/rtl/AxiStreamPkg.vhd",
    "axi/axi-lite/rtl/AxiLitePkg.vhd",
    "protocols/ssi/rtl/SsiPkg.vhd",
    "base/sync/rtl/Synchronizer.vhd",
    "base/sync/rtl/SynchronizerVector.vhd",
]



@pytest.fixture(scope="module")
def compiled(tmp_path_factory):
    if not shutil.which("ghdl"):
        pytest.skip("GHDL is required")
    build = tmp_path_factory.mktemp("board_support")

    def command(*args):
        result = subprocess.run(["ghdl", *args], cwd=build, text=True,
                                capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr

    command("-i", *FLAGS, "--work=surf", *[str(SURF / f) for f in SOURCES])
    command("-i", *FLAGS, "--work=warm_tdm",
            *[str(ROOT / "firmware/common/warm_tdm/rtl" / f) for f in [
                "WarmTdmPkg.vhd", "TimingPkg.vhd", "WarmTdmDacStartup.vhd", "WarmTdmBoardStartup.vhd", "WarmTdmConfig.vhd", "WarmTdmPowerSync.vhd",
                "WarmTdmXadcWiring.vhd"]])
    command("-i", *FLAGS, str(HERE / "BoardSupportTb.vhd"))
    command("-m", *FLAGS, "BoardSupportTb")
    return build


@pytest.mark.parametrize("bicep", [False, True], ids=["Rev1", "Bicep"])
def test_board_support(compiled, bicep):
    run_cocotb(compiled, bicep, "BoardSupportTb", "board_support_cocotb", 4)


def run_cocotb(compiled, bicep, bench, module, case_count, *, pwr_sync_init=None):
    from cocotb_tools.config import lib_name_path
    import find_libpython

    name = "Bicep" if bicep else "Rev1"
    generic_args = []
    if pwr_sync_init is not None:
        name += f"_sync{pwr_sync_init}"
        generic_args.append(f"-gPWR_SYNC_INIT_VALUE_G={pwr_sync_init}")
    log = compiled / f"{name}.log"
    results = compiled / f"{name}.xml"
    env = dict(os.environ, LIBPYTHON_LOC=find_libpython.find_libpython(),
               PYGPI_PYTHON_BIN=sys.executable, PYTHONPATH=str(HERE),
               COCOTB_TOPLEVEL=bench.lower(), COCOTB_TEST_MODULES=module,
               TOPLEVEL_LANG="vhdl", COCOTB_RESULTS_FILE=str(results),
               BICEP=str(int(bicep)))
    if pwr_sync_init is not None:
        env["PWR_SYNC_INIT"] = str(pwr_sync_init)
    with log.open("w") as stream:
        process = subprocess.Popen([
            "ghdl", "-r", *FLAGS, bench,
            f"-gBOARD_TYPE_G={'BICEP_C' if bicep else 'REV1_C'}",
            *generic_args,
            f"--vpi={lib_name_path('vpi', 'ghdl')}",
            "--assert-level=error", "--ieee-asserts=disable", "--stop-time=500us",
        ], cwd=compiled, stdout=stream, stderr=subprocess.STDOUT,
            start_new_session=True, env=env)
        try:
            process.wait(timeout=180)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            pytest.fail(f"Simulation timed out; log: {log}")
    output = log.read_text()
    assert process.returncode == 0, output
    assert results.is_file(), output
    cases = ET.parse(results).findall(".//testcase")
    assert len(cases) == case_count, output
    assert not any(case.find(tag) is not None
                   for case in cases for tag in ("failure", "error", "skipped")), output



@pytest.mark.parametrize("invalid_map", [1, 2], ids=["duplicate", "out-of-range"])
def test_invalid_mapping_rejected(compiled, invalid_map):
    result = subprocess.run([
        "ghdl", "-r", *FLAGS, "BoardSupportTb", f"-gINVALID_MAP_G={invalid_map}",
        "--assert-level=error", "--stop-time=1ns",
    ], cwd=compiled, text=True, capture_output=True, timeout=30)
    assert result.returncode != 0
    assert "XADC channels must be distinct" in result.stdout + result.stderr


def test_shared_rtl_interfaces(tmp_path):
    """Analyze changed integrations against real child entity declarations.

    No vendor primitive behavior is supplied: this checks generics, ports and
    VHDL types, not elaboration, clock routing or timing closure.
    """
    if not shutil.which("ghdl"):
        pytest.skip("GHDL is required")
    rtl = ROOT / "firmware/common/warm_tdm/rtl"
    sources = {
        "surf": {p.stem.lower(): p for p in SURF.rglob("*.vhd") if "tests" not in p.parts},
        "warm_tdm": {p.stem.lower(): p for p in rtl.glob("*.vhd")},
    }
    complete = set()

    def analyze(path, library):
        result = subprocess.run(["ghdl", "-a", *FLAGS, f"--work={library}", str(path)],
                                cwd=tmp_path, text=True, capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr

    # Component declarations only for the primitives directly instantiated by
    # WarmTdmCommon and Timing. No simulation binding or behavioral replacement.
    unisim = tmp_path / "vcomponents.vhd"
    unisim.write_text("""
library ieee;
use ieee.std_logic_1164.all;
package vcomponents is
   component IBUFGDS is
      port (I, IB : in std_logic; O : out std_logic);
   end component;
   component IDELAYCTRL is
      port (RDY : out std_logic; REFCLK, RST : in std_logic);
   end component;
   component STARTUPE2 is
      port (CFGCLK, CFGMCLK, EOS, PREQ : out std_logic;
            CLK, GSR, GTS, KEYCLEARB, PACK, USRCCLKO, USRCCLKTS,
            USRDONEO, USRDONETS : in std_logic);
   end component;
end package;
""")
    analyze(unisim, "unisim")

    def load(library, name, full=False):
        key = library, name.lower(), full
        if key in complete:
            return
        source = sources[library][name.lower()]
        text = source.read_text()
        architecture = re.search(r"^architecture\b", text, re.M | re.I)
        if architecture and not full:
            text = text[:architecture.start()]
        # Ignore commented-out use/instantiation declarations.
        active = re.sub(r"--[^\n]*", "", text)
        for lib, package in re.findall(r"use\s+(surf|warm_tdm)\.(\w+)\.", active, re.I):
            load(lib.lower(), package)
        if full:
            for lib, entity in re.findall(r"entity\s+(surf|warm_tdm)\.(\w+)", active, re.I):
                load(lib.lower(), entity)
        path = tmp_path / f"{library}_{name}_{'rtl' if full else 'interface'}.vhd"
        path.write_text(text)
        analyze(path, library)
        complete.add(key)

    for entity in ["WarmTdmDacHandshake", "WarmTdmDacStartup", "WarmTdmBoardStartup", "SerialDacDriver", "FeSpi", "FastDacDriver", "RowDacDriver", "WarmTdmPowerSync", "WarmTdmXadcWiring", "WarmTdmConfig",
                   "TimingTx", "TimingRx", "Timing", "WarmTdmCommon", "WarmTdmCore",
                   "ColumnBoard", "Rev1ColumnAwaXeBoard", "RowBoard", "BicepColumnBoard",
                   "BicepRowBoard"]:
        load("warm_tdm", entity, full=True)
