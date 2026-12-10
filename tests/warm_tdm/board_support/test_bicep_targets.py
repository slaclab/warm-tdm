#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Check physical interface coverage and execute the development target loaders.

The pin ledger is a transcription of the October schematic, not an FPGA package
model. These checks catch missing/duplicate pins, wrong bank-voltage standards,
role leakage and stale load paths; Vivado pin legality/timing remain separate.
"""
import csv
import re
import shutil
import subprocess

import pytest

from test_board_support import ROOT
from target_settings import check_row_depth, row_depth_catalog

RTL = ROOT / 'firmware/common/warm_tdm/rtl'
XDC = ROOT / 'firmware/common/warm_tdm/xdc'
TARGETS = [
    ('BicepK325Row', 'BicepRowBoard', 'row', 7),
    ('BicepK325ColumnInt', 'BicepColumnBoard', 'column', 7),
    ('BicepK325ColumnInt1G', 'BicepColumnBoard', 'coordinator', 7),
]


def port_bits(top, role):
    text = re.sub(r'--[^\n]*', '', (RTL / f'{top}.vhd').read_text())
    text = text.replace('ite(RING_ADDR_0_G, 1, 0)-1', '0' if role == 'coordinator' else '-1')
    ports = text.split('   port (', 1)[1].split('end entity', 1)[0]
    bits = set()
    for name, direction, kind, upper in re.findall(
            r'(\w+)\s*:\s*(inout|out|in)\s+(slv8Array|slv|sl)\b'
            r'(?:\((-?\d+) downto 0\))?', ports):
        if kind == 'sl':
            bits.add(name)
        elif kind == 'slv':
            bits.update(f'{name}[{i}]' for i in range(int(upper) + 1))
        else:
            bits.update(f'{name}[{lane}][{ch}]'
                        for lane in range(int(upper) + 1) for ch in range(8))
    return bits


@pytest.mark.parametrize('target,top,role,row_bits', TARGETS)
def test_physical_pin_coverage(target, top, role, row_bits):
    ledger = list(csv.DictReader((ROOT / 'docs/reference/bicep-fpga-pins.csv').open()))
    expected = {r['port']: r for r in ledger
                if r['roles'] in ('all', role) or (role == 'coordinator' and r['roles'] == 'column')}
    constraints = (XDC / f'{top}.xdc').read_text()
    if role == 'coordinator':
        # Shared SFP LOCs are loaded only when Ethernet instantiates a GT.
        sfp = (XDC / 'WarmTdmCoreSfp.xdc').read_text()
        for pin, port in re.findall(r'^set_property PACKAGE_PIN (\w+) \[get_ports \{(sfp\w+)\*\}\]$', sfp, re.M):
            constraints += f'\nset_property -dict {{ PACKAGE_PIN {pin} }} [get_ports {{ {port}[0] }}]'
    matches = re.findall(r'set_property -dict \{ ([^}]+) \} \[get_ports \{ ([^}]+) \}\]', constraints)
    actual = {port: dict(zip(props.split()[::2], props.split()[1::2]))
              for props, port in matches}
    assert len(actual) == len(matches), 'Duplicate port assignment'
    exposed = port_bits(top, role)
    assert set(actual) == exposed == set(expected)
    assert len({props['PACKAGE_PIN'] for props in actual.values()}) == len(actual)
    for port, props in actual.items():
        row = expected[port]
        assert props['PACKAGE_PIN'] == row['pin'], port
        if row['bank'] == '115':
            assert 'IOSTANDARD' not in props
        else:
            assert props['IOSTANDARD'] == row['io_standard']
            assert props['IOSTANDARD'] in ({'LVDS', 'LVCMOS18'} if int(row['bank']) >= 32 else {'LVCMOS33'})

    # Independent schematic anchors: native clock polarity and rail ordering.
    assert actual['timingRxClkP']['PACKAGE_PIN'] == 'AA4'
    assert actual['timingRxClkN']['PACKAGE_PIN'] == 'AB4'
    assert [actual[f'railGood[{i}]']['PACKAGE_PIN'] for i in range(11)] == [
        'D24', 'F22', 'E23', 'G22', 'E25', 'D25', 'J26', 'H26', 'H21', 'G21', 'H23']
    assert ('sfp0TxP[0]' in actual) == (role == 'coordinator')
    assert not any(port.endswith('[1]') and port.startswith('pgp') for port in actual)
    assert ('adcChP[1][7]' in actual) == (role != 'row')
    if role != 'row':
        assert actual['adcChP[0][1]']['PACKAGE_PIN'] == 'AE18'
        assert actual['adcChP[1][0]']['PACKAGE_PIN'] == 'AF14'
        assert {p for p in actual if p.startswith('feDacSyncB')} == {'feDacSyncB[0]', 'feDacSyncB[1]'}


@pytest.mark.parametrize('target,top,role,row_bits', TARGETS)
def test_target_loaders(tmp_path, target, top, role, row_bits):
    if not shutil.which('tclsh'):
        pytest.skip('Tcl is required')
    # Execute the real loader, replacing Vivado/dependency operations only.
    fixture = tmp_path / 'target.tcl'
    fixture.write_text(r'''
rename source originalSource
proc source args {}
proc loadRuckusTcl {path} {
    if {![file exists "$path/ruckus.tcl"]} {error "Missing loader: $path"}
    puts "RUCKUS $path"
}
proc loadConstraints args {
    array set opts $args
    if {![info exists opts(-path)]} {error "Only explicit constraint files allowed"}
    if {![file exists $opts(-path)]} {error "Missing XDC: $opts(-path)"}
    puts "XDC [file tail $opts(-path)]"
}
proc get_filesets args {return sources_1}
proc current_fileset args {return sources_1}
proc get_property args {return {BUILD_INFO_G=ruckus_build_info}}
proc set_property {name value object} {puts "PROPERTY $name $value"}
set ::env(TOP_DIR) [lindex $argv 0]
set ::env(RUCKUS_PROC_TCL) "$::env(TOP_DIR)/submodules/ruckus/vivado/proc.tcl"
set ::DIR_PATH "$::env(TOP_DIR)/targets/[lindex $argv 1]"
originalSource "$::DIR_PATH/ruckus.tcl"
''')
    result = subprocess.run(['tclsh', str(fixture), str(ROOT / 'firmware'), target],
                            text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    output = result.stdout
    loaded = re.findall(r'^XDC (.+)$', output, re.M)
    expected = ['BicepCore.xdc']
    if role != 'row':
        expected.append('BicepAdc.xdc')
    if role == 'coordinator':
        expected.append('BicepCore_1g.xdc')
    expected.append(f'{top}.xdc')
    if role == 'coordinator':
        expected.append('WarmTdmCoreSfp.xdc')
    assert loaded == expected
    assert f'PROPERTY top {top}' in output
    assert 'PROPERTY generic BUILD_INFO_G=ruckus_build_info ' in output
    assert f'ROW_ADDR_BITS_G={row_bits}' in output
    assert "PWR_SYNC_INIT_G=3'b110" in output
    assert check_row_depth(target, top, output) == row_bits
    if role != 'row':
        assert f'RING_ADDR_0_G={str(role == "coordinator").lower()}' in output
        assert 'ETH_10G_G=false' in output
    assert 'common/warm_tdm' in output
    makefile = (ROOT / f'firmware/targets/{target}/Makefile').read_text()
    assert 'XC7K325TFFG676-2' in makefile and 'target: prom' in makefile
    prom = (ROOT / f'firmware/targets/{target}/vivado/promgen.tcl').read_text()
    assert '"spix1"' in prom and '"256"' in prom


def test_bicep_row_depth_catalog_coverage():
    assert {name for name in row_depth_catalog() if name.startswith('Bicep')} == {
        target for target, _, _, _ in TARGETS}


@pytest.mark.parametrize('vector', [False, True])
def test_sfp_constraints_support_legacy_and_bicep(tmp_path, vector):
    """Execute the shared SFP XDC for the two actual top-level port shapes."""
    if not shutil.which('tclsh'):
        pytest.skip('Tcl is required')
    fixture = tmp_path / 'sfp.tcl'
    fixture.write_text(r'''
set suffix [lindex $argv 1]
set exposed [list sfp0TxP$suffix sfp0TxN$suffix sfp0RxP$suffix sfp0RxN$suffix]
proc get_ports {names} {
    set result {}
    foreach pattern $names {
        foreach name $::exposed {
            if {[string match $pattern $name]} {lappend result $name}
        }
    }
    return $result
}
proc set_property {property pin port} {puts "$pin [lindex $port 0]"}
source [lindex $argv 0]
''')
    suffix = '[0]' if vector else ''
    result = subprocess.run(
        ['tclsh', str(fixture), str(XDC / 'WarmTdmCoreSfp.xdc'), suffix],
        text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        f'K2 sfp0TxP{suffix}', f'K1 sfp0TxN{suffix}',
        f'L4 sfp0RxP{suffix}', f'L3 sfp0RxN{suffix}']


@pytest.mark.parametrize('target,top,role,row_bits', TARGETS)
def test_physical_drc_severity_survives_ruckus_defaults(tmp_path, target, top, role, row_bits):
    """Execute ruckus messaging, including its final target override."""
    if not shutil.which('tclsh'):
        pytest.skip('Tcl is required')
    fixture = tmp_path / 'messages.tcl'
    fixture.write_text(r'''
rename source originalSource
proc source args {
    set path [lindex $args end]
    if {[file tail $path] ni {env_var.tcl proc.tcl}} {uplevel 1 [list originalSource $path]}
}
proc VersionCompare args {return 1}
proc set_msg_config args {}
proc get_drc_checks checks {return $checks}
proc set_property {name value checks} {
    foreach check $checks {set ::severity($check) $value}
}
proc SourceTclFile path {source $path}
set ::env(RUCKUS_DIR) [lindex $argv 0]
set VIVADO_DIR [lindex $argv 1]
source "$::env(RUCKUS_DIR)/vivado/messages.tcl"
foreach check {NSTD-1 UCIO-1 CFGBVS-1} {
    if {$::severity($check) ne "Error"} {error "$check was downgraded"}
    puts "$check $::severity($check)"
}
''')
    result = subprocess.run(
        ['tclsh', str(fixture), str(ROOT / 'firmware/submodules/ruckus'),
         str(ROOT / 'firmware/targets' / target / 'vivado')],
        text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        'NSTD-1 Error', 'UCIO-1 Error', 'CFGBVS-1 Error']


@pytest.mark.parametrize('target,top,role,row_bits', TARGETS)
def test_cdc_clock_groups(tmp_path, target, top, role, row_bits):
    """Execute XDC against a clock tree; check separation without self-cuts.

    Also check status exceptions against RTL-derived hierarchy and modeled
    scalar/vector register names. Vivado netlist discovery remains separate.
    """
    if not shutil.which('tclsh'):
        pytest.skip('Tcl is required')

    def instance_path(*entities):
        labels = []
        for parent, child in zip(entities, entities[1:]):
            source = (RTL/f'{parent}.vhd').read_text()
            match = re.search(rf'(\w+)\s*:\s*entity\s+(?:warm_tdm|surf)\.{child}\b', source)
            assert match, f'{parent} must instantiate {child}'
            labels.append(match[1])
        return '/'.join(labels)

    # Follow actual instance labels, so an RTL move/rename invalidates stale XDC.
    application = 'RowBoard' if role == 'row' else 'ColumnBoard'
    common = (top, application, 'WarmTdmCore', 'WarmTdmCommon')
    rail_path = instance_path(*common, 'WarmTdmBoardStartup', 'SynchronizerVector')
    alert_path = instance_path(*common, 'WarmTdmConfig', 'Synchronizer')
    fixture = tmp_path / 'clocks.tcl'
    fixture.write_text(r'''
proc get_ports args {return [lindex $args end]}
proc get_pins args {
    if {"-regexp" ni $args} {return [lindex $args end]}
    set result {}
    foreach pin $::statusPins {
        if {[regexp [lindex $args end] $pin]} {lappend result $pin}
    }
    return $result
}
proc create_clock args {}
proc create_generated_clock args {}
proc set_input_jitter args {}
proc set_false_path args {
    array set opts $args
    set expected $::alertFirst
    if {$opts(-from) eq "railGood*"} {set expected $::railFirst}
    if {[lsort $opts(-to)] ne [lsort $expected]} {
        error "Status exception must select every first-stage D pin only: $args"
    }
}
proc get_clocks args {
    set result {}
    foreach clock [lindex $args end] {
        lappend result $clock
        if {[lsearch -exact $args -include_generated_clocks] >= 0} {
            switch $clock {
                gtRefClk0 {
                    lappend result fabRefClk0 axilClk pgpClk dnaDivClk locClkInvR icapClk idelayClk timingTxBitClk timingTxWordClk
                    if {$::role eq "coordinator"} {lappend result ethClk ethClkDiv2}
                }
                timingRxClk {lappend result timingRxBitClk timingRxWordClk}
                adcDClk0 {lappend result adcBitClk0 adcWordClk0}
                adcDClk1 {lappend result adcBitClk1 adcWordClk1}
                dnaDivClk {lappend result locClkInvR}
            }
        }
    }
    return $result
}
proc set_clock_groups args {
    if {[lindex $args 0] ne "-asynchronous"} {error "Expected asynchronous groups"}
    set seen {}
    set groups {}
    foreach {option clocks} [lrange $args 1 end] {
        if {$option ne "-group" || ![llength $clocks]} {error "Invalid clock group"}
        foreach clock $clocks {
            if {$clock in $seen} {error "Clock in opposing groups: $clock"}
            lappend seen $clock
        }
        lappend groups $clocks
    }
    for {set i 0} {$i < [llength $groups]} {incr i} {
        for {set j [expr {$i+1}]} {$j < [llength $groups]} {incr j} {
            foreach a [lindex $groups $i] {
                foreach b [lindex $groups $j] {puts "CUT $a $b"}
            }
        }
    }
}
set xdc [lindex $argv 0]
set role [lindex $argv 1]
set railPrefix [lindex $argv 2]
set alertPrefix [lindex $argv 3]
set statusPins {}
set railFirst {}
set alertFirst {}
for {set stage 0} {$stage < 3} {incr stage} {
    for {set rail 0} {$rail < 11} {incr rail} {
        set pin [format {%s/GEN.SYNC_RST.crossDomainSyncReg_reg[%d][%d]/D} $railPrefix $rail $stage]
        lappend statusPins $pin
        if {$stage == 0} {lappend railFirst $pin}
    }
    set pin [format {%s/GEN.SYNC_RST.crossDomainSyncReg_reg[%d]/D} $alertPrefix $stage]
    lappend statusPins $pin
    if {$stage == 0} {lappend alertFirst $pin}
}
source "$xdc/BicepCore.xdc"
if {$role ne "row"} {source "$xdc/BicepAdc.xdc"}
if {$role eq "coordinator"} {source "$xdc/BicepCore_1g.xdc"}

# Exercise the checkpoint audit's endpoint guard with a complete pin set,
# then remove one rail endpoint and require a failure before report generation.
set audit [lindex $argv 4]
set argv [list fixture.dcp [lindex $argv 5]]
foreach command {open_checkpoint close_design report_cdc report_exceptions
                 report_timing_summary report_methodology write_xdc
                 report_clock_interaction report_bus_skew} {
    proc $command args {}
}
source $audit
set statusPins [lrange $statusPins 1 end]
if {![catch {source $audit} message] || ![string match {Expected 11 rail*} $message]} {
    error "Audit did not reject a missing rail endpoint: $message"
}
''')
    audit = ROOT/'tests/warm_tdm/board_support/audit_bicep_cdc.tcl'
    result = subprocess.run(['tclsh', str(fixture), str(XDC), role, rail_path, alert_path,
                             str(audit), str(tmp_path/'audit')],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    endpoints = (tmp_path/'audit/status-input-endpoints.txt').read_text().splitlines()
    assert len(endpoints) == len(set(endpoints)) == 12
    cuts = {frozenset(line.split()[1:]) for line in result.stdout.splitlines()
            if line.startswith('CUT ')}
    domains = ['axilClk', 'pgpClk', 'timingTxWordClk', 'timingRxWordClk',
               'dnaDivClk', 'icapClk']
    for i, a in enumerate(domains):
        for b in domains[i+1:]:
            assert frozenset((a, b)) in cuts, (a, b)
    for a, b in [('timingTxBitClk', 'timingTxWordClk'),
                 ('timingRxBitClk', 'timingRxWordClk'),
                 ('dnaDivClk', 'locClkInvR')]:
        assert frozenset((a, b)) not in cuts, (a, b)
    if role != 'row':
        for adc in ['adcWordClk0', 'adcWordClk1']:
            for other in domains:
                assert frozenset((adc, other)) in cuts, (adc, other)
        assert frozenset(('adcWordClk0', 'adcWordClk1')) in cuts
        assert frozenset(('adcBitClk0', 'adcWordClk0')) not in cuts
        assert frozenset(('adcBitClk1', 'adcWordClk1')) not in cuts
    if role == 'coordinator':
        assert frozenset(('ethClk', 'axilClk')) in cuts
        assert frozenset(('ethClk', 'timingRxWordClk')) in cuts
        assert frozenset(('ethClk', 'adcWordClk0')) in cuts
        assert frozenset(('ethClk', 'ethClkDiv2')) not in cuts
