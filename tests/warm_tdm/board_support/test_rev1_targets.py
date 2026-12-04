#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Execute renamed Rev1 build loaders and check release catalog resolution."""
import re
import shutil
import subprocess

import pytest

from test_board_support import ROOT
from target_settings import SIMULATION_TARGETS, check_row_depth, row_depth_catalog

TARGETS = [
    'Rev1K160ColumnFp', 'Rev1K160ColumnInt1G',
    'Rev1K325ColumnFp', 'Rev1K325ColumnInt',
    'Rev1K325ColumnFp1G', 'Rev1K325ColumnInt1G',
    'Rev1K325ColumnFp10G', 'Rev1K325ColumnInt10G',
    'Rev1K325ColumnAwaXeInt10G',
    'Rev1K160Row', 'Rev1K160Row1G', 'Rev1K325Row',
]


@pytest.mark.parametrize('target', TARGETS)
def test_rev1_loader(tmp_path, target):
    if not shutil.which('tclsh'):
        pytest.skip('Tcl is required')
    fixture = tmp_path / 'target.tcl'
    fixture.write_text(r'''
rename source originalSource
proc source args {}
proc loadRuckusTcl path {
    if {![file exists "$path/ruckus.tcl"]} {error "Missing loader: $path"}
}
proc loadConstraints args {
    array set opts $args
    if {![file exists $opts(-path)]} {error "Missing XDC: $opts(-path)"}
    puts "XDC [file tail $opts(-path)]"
}
proc get_filesets args {return [lindex $args 0]}
proc current_fileset args {return sources_1}
proc get_runs args {return impl_1}
proc get_property args {return {BUILD_INFO_G=ruckus_build_info}}
proc set_property {name value object} {
    puts "PROPERTY $name $value"
    if {$name eq "top" && $object eq "sim_1"} {puts "SIMTOP $value"}
}
set ::env(TOP_DIR) [lindex $argv 0]
set ::env(RUCKUS_DIR) "$::env(TOP_DIR)/submodules/ruckus"
set ::DIR_PATH "$::env(TOP_DIR)/targets/[lindex $argv 1]"
originalSource "$::DIR_PATH/ruckus.tcl"
if {[file exists "$::DIR_PATH/vivado/sources.tcl"]} {
    originalSource "$::DIR_PATH/vivado/sources.tcl"
}
''')
    result = subprocess.run(['tclsh', str(fixture), str(ROOT/'firmware'), target],
                            text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    identity = re.fullmatch(r'Rev1K(160|325)(Column|Row)(?:AwaXe)?(?:Int|Fp)?(?:1G|10G)?', target)
    assert identity is not None
    part, role = identity.groups()
    makefile = (ROOT/f'firmware/targets/{target}/Makefile').read_text()
    assert f'XC7K{part}T' in makefile
    top = 'RowBoard' if role == 'Row' else 'ColumnBoard'
    pinout = 'Rev1RowBoard' if role == 'Row' else 'Rev1ColumnBoard'
    if 'AwaXe' in target:
        top = pinout = 'Rev1ColumnAwaXeBoard'
    assert f'PROPERTY top {top}\n' in result.stdout
    assert f'XDC {pinout}.xdc\n' in result.stdout
    assert (ROOT/f'firmware/common/warm_tdm/rtl/{top}.vhd').is_file()
    assert 'Bicep' not in result.stdout

    # Ruckus runs this hook after the target loader. A stale simulation top can
    # otherwise survive every synthesis-top/catalog check above.
    sim_tops = re.findall(r'^SIMTOP (\w+)$', result.stdout, re.M)
    if role == 'Row':
        assert sim_tops == [], 'Row simulation belongs to WarmTdmSystemSim'
    for sim_top in sim_tops:
        source = ROOT/f'firmware/common/warm_tdm/sim/{sim_top}.vhd'
        assert source.is_file(), f'Missing simulation top: {sim_top}'
        assert re.search(rf'entity\s+{sim_top}\s+is\b', source.read_text(), re.I)

    # Resolve inherited defaults too: the suffix must describe the compiled role.
    rtl = (ROOT/f'firmware/common/warm_tdm/rtl/{top}.vhd').read_text()
    check_row_depth(target, top, result.stdout)
    if 'AwaXe' not in target:
        # Vivado treats the Tcl enum literal as a string (48 bits), not the
        # one-bit VHDL enum. Rev1 tops must inherit their typed RTL default.
        assert 'BOARD_TYPE_G=' not in result.stdout
        assert re.search(r'BOARD_TYPE_G\s*:\s*WarmTdmBoardType\s*:=\s*REV1_C', rtl)
    generics = dict(re.findall(r'(\w+_G)\s*:\s*boolean\s*:=\s*(true|false)', rtl))
    generics.update(re.findall(r'(\w+_G)=(true|false)', result.stdout))
    coordinator = target.endswith(('1G', '10G'))
    assert (generics['RING_ADDR_0_G'] == 'true') == coordinator
    ethernet_xdc = re.findall(r'^XDC WarmTdmCore_(\w+)\.xdc$', result.stdout, re.M)
    if coordinator:
        speed = '10g' if target.endswith('10G') else '1g'
        assert ethernet_xdc == [speed]
        assert (generics['ETH_10G_G'] == 'true') == (speed == '10g')
    else:
        assert ethernet_xdc == []
    if role == 'Column':
        if 'AwaXe' in target:
            # This top inherits the fixed-point DataPath default.
            data_path = (ROOT/'firmware/common/warm_tdm/rtl/DataPath.vhd').read_text()
            assert re.search(r'USE_FLOAT_PID_G\s*:\s*boolean\s*:=\s*false', data_path)
            assert 'AwaXeInt' in target
        else:
            assert (generics['USE_FLOAT_PID_G'] == 'true') == ('Fp' in target)


@pytest.mark.parametrize('target', ['Rev1K325ColumnFp10G', 'Rev1K325ColumnInt10G'])
@pytest.mark.parametrize('script', ['run_power_analysis.tcl', 'gen_saif.tcl'])
def test_power_hook_default_checkpoint(tmp_path, target, script):
    """Run the actual path-selection code against a fresh-build directory shape."""
    if not shutil.which('tclsh'):
        pytest.skip('Tcl is required')
    hook = tmp_path/f'firmware/targets/{target}/vivado/{script}'
    hook.parent.mkdir(parents=True)
    hook.write_text((ROOT/f'firmware/targets/{target}/vivado/{script}').read_text())
    checkpoint = tmp_path/f'firmware/build/{target}/{target}_project.runs/impl_1/ColumnBoard_routed.dcp'
    checkpoint.parent.mkdir(parents=True)
    checkpoint.touch()
    activity = tmp_path/'activity.vcd'
    activity.touch()
    fixture = tmp_path/'power.tcl'
    fixture.write_text('''
proc open_checkpoint path {
    if {![file exists $path]} {error "Missing checkpoint: $path"}
    puts "CHECKPOINT $path"
    exit 0
}
set script [lindex $argv 0]
set argv [lrange $argv 1 end]
set argc [llength $argv]
source $script
''')
    result = subprocess.run(['tclsh', str(fixture), str(hook), str(activity)],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f'CHECKPOINT {checkpoint}\n' in result.stdout


def test_release_catalog_and_aggregate_targets():
    targets = ROOT/'firmware/targets'
    result = subprocess.run(['make', '-s', '-C', str(targets), 'list'],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    catalog = (ROOT/'firmware/releases.yaml').read_text()
    release_targets = re.findall(r'^  (\w+):\s*\n    ImageDir:', catalog, re.M)
    assert len(release_targets) == 8
    assert set(result.stdout.split()) == set(release_targets)
    for name in release_targets:
        assert name in TARGETS
        assert f'ImageDir: targets/{name}/images' in catalog
        assert (targets/name/'Makefile').is_file()


def test_row_depth_catalog_covers_targets_and_presets():
    catalog = row_depth_catalog()
    targets = ROOT/'firmware/targets'
    assert set(catalog) == {p.parent.name for p in targets.glob('*/Makefile')}
    assert {name for name in catalog if name.startswith('Rev1')} == set(TARGETS)
    presets = ROOT/'firmware/simulations/WarmTdmSystemSim/configs'
    assert set(SIMULATION_TARGETS) == {p.stem for p in presets.glob('*.yaml')}
    for names in SIMULATION_TARGETS.values():
        assert set(names) <= set(catalog)
