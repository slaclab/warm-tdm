#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Configuration and real behavioral model tests; no vendor-IP emulation."""
from pathlib import Path
import copy
import json
import re
import shutil
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'software/python'))
from warm_tdm_sim.config import load_config, resolve, generate
from warm_tdm_sim.client import read_manifest, check_identity

PRESETS = ROOT/'firmware/simulations/WarmTdmSystemSim/configs'


@pytest.mark.parametrize('preset', ['rev1-basic', 'bicep-basic', 'bicep-multiboard'])
def test_generation(tmp_path, preset):
    config = load_config(PRESETS/(preset+'.yaml'))
    manifest = generate(config, tmp_path, ROOT)
    stamp = (tmp_path/'WarmTdmSystemSimConfigPkg.vhd').stat().st_mtime_ns
    assert generate(config, tmp_path, ROOT) == manifest
    assert (tmp_path/'WarmTdmSystemSimConfigPkg.vhd').stat().st_mtime_ns == stamp
    assert read_manifest(tmp_path/'sim-manifest.json') == manifest
    manifest['provenance'] = {'tool': 'test-only elaboration evidence'}
    (tmp_path/'sim-manifest.json').write_text(json.dumps(manifest))
    assert generate(config, tmp_path, ROOT)['provenance'] == manifest['provenance']
    check_identity(manifest, manifest['buildDigest'])
    with pytest.raises(RuntimeError, match='no DUT initialization'):
        check_identity(manifest, '0'*64)
    changed = copy.deepcopy(config)
    changed['load']['variationSeed'] = 42
    assert generate(changed, tmp_path, ROOT)['buildDigest'] != manifest['buildDigest']


@pytest.mark.parametrize('change', [
    lambda c: c.update(schemaVersion=True),
    lambda c: c.update(transport='pgpring'),
    lambda c: c.update(portBase=65500),
    lambda c: c.update(unknown=True),
    lambda c: c['boards'][0].update(coordinator='true'),
    lambda c: c['boards'][1].update(coordinator=True),
    lambda c: c['boards'][1].update(name=c['boards'][0]['name']),
    lambda c: c['boards'][0].update(frontEnd='Rev1ColumnFeb'),
    lambda c: c['boards'][1].update(boardType='Rev1', frontEnd='Rev1RowFeb'),
    lambda c: c['firmware'].update(pid='Fp'),
    lambda c: c['firmware'].update(ethernet='10G'),
    lambda c: c['firmware'].update(rowAddrBits=5),
    lambda c: c['load'].update(detectors=2),
    lambda c: c['load'].update(variationSeed=-1),
])
def test_rejections(change):
    raw = yaml.safe_load((PRESETS/'bicep-basic.yaml').read_text())
    change(raw)
    with pytest.raises(ValueError):
        resolve(raw)


def test_endpoints_and_pid():
    raw = yaml.safe_load((PRESETS/'rev1-basic.yaml').read_text())
    raw['firmware']['pid'] = 'Fp'
    config = resolve(raw)
    assert config['firmware']['pid'] == 'Fp'
    assert [e['srp'] for e in config['endpoints']] == [10000,10128]
    raw['transport'] = 'PgpRing'
    config = resolve(raw)
    assert [e['srp'] for e in config['endpoints']] == [10000,10002]
    ports = {config['controlPort'], *(e['srp'] for e in config['endpoints']), *(e['data'] for e in config['endpoints'])}
    assert len(ports) == 5
    raw['portBase'] = 20000
    other = resolve(raw)
    assert not ports.intersection({other['controlPort'], *(e['srp'] for e in other['endpoints']), *(e['data'] for e in other['endpoints'])})


def compiler(build):
    if not shutil.which('ghdl'):
        pytest.skip('GHDL required')
    root = ROOT
    generate(load_config(PRESETS/'bicep-basic.yaml'), build, root)
    sources = {
        'surf': {p.stem.lower(): p for p in (root/'firmware/submodules/surf').rglob('*.vhd')
                 if 'tests' not in p.parts},
        'warm_tdm': {p.stem.lower(): p for p in (root/'firmware/common/warm_tdm').rglob('*.vhd')},
    }
    sources['warm_tdm']['warmtdmsystemsimconfigpkg'] = build/'WarmTdmSystemSimConfigPkg.vhd'
    sources['warm_tdm']['warmtdmsystemsim'] = root/'firmware/simulations/WarmTdmSystemSim/tb/WarmTdmSystemSim.vhd'
    complete = set()

    def analyze(text, name, lib):
        path = build/(lib+'_'+name+'.vhd')
        path.write_text(text)
        result = subprocess.run(
            ['ghdl', '-a', '--std=08', '-fsynopsys', '-frelaxed-rules', '--work='+lib, str(path)],
            cwd=build, text=True, capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout+result.stderr

    def load(lib, name, full=False):
        name = name.lower()
        key = (lib, name, full)
        if key in complete or (not full and (lib, name, True) in complete):
            return
        source = sources[lib][name].read_text()
        architecture = re.search(r'^architecture\b', source, re.M | re.I)
        if architecture and not full:
            source = source[:architecture.start()]
        active = re.sub(r'--[^\n]*', '', source)
        for library, package in re.findall(r'use\s+(surf|warm_tdm)\.(\w+)\.', active, re.I):
            load(library.lower(), package)
        if full:
            for library, entity in re.findall(r'entity\s+(surf|warm_tdm)\.(\w+)', active, re.I):
                load(library.lower(), entity)
        analyze(source, name+('_rtl' if full else ''), lib)
        complete.add(key)

    analyze('package vcomponents is end package;', 'vcomponents','unisim')
    load('surf','StdRtlPkg')
    analyze('library surf; use surf.StdRtlPkg.all; package BuildInfoPkg is constant BUILD_INFO_C : BuildInfoType := BUILD_INFO_DEFAULT_SLV_C; end package;', 'BuildInfoPkg','ruckus')
    return load, analyze


def test_interfaces(tmp_path):
    load, _ = compiler(tmp_path)
    for name in ['I2cRegSlave','Pac1954Model','Tmp451Model']:
        load('surf', name, True)
    for name in ['Ad9767','Ad5679R','Ad5542Model','BicepRowFebModel','BicepColumnFebModel',
                 'Rev1RowBoardSim','Rev1ColumnBoardSim','BicepRowBoardSim',
                 'BicepColumnBoardSim','Rev1ColumnBoardTb','SystemSimControl','WarmTdmSystemSim']:
        load('warm_tdm', name, True)


def test_behavior(tmp_path):
    load, analyze = compiler(tmp_path)
    for name in ['Synchronizer','ClkRst','SpiSlave','I2cSlave','I2cRegSlave',
                 'Pac1954Model','Tmp451Model']:
        load('surf',name,True)
    for name in ['Ad9767','Ad5679R','Ad5542Model','BicepRowFebModel']:
        load('warm_tdm',name,True)
    analyze((HERE/'SystemSimModelsTb.vhd').read_text(),'SystemSimModelsTb','work')
    elaborated = subprocess.run(['ghdl','-e','--std=08','-fsynopsys','-frelaxed-rules','SystemSimModelsTb'], cwd=tmp_path, text=True, capture_output=True, timeout=120)
    assert elaborated.returncode == 0, elaborated.stdout+elaborated.stderr
    result = subprocess.run(['ghdl','-r','--std=08','-fsynopsys','-frelaxed-rules',
        'SystemSimModelsTb','--assert-level=error','--ieee-asserts=disable','--stop-time=10ms'],
        cwd=tmp_path,text=True,capture_output=True,timeout=120)
    assert result.returncode == 0, result.stdout+result.stderr
    assert 'System simulation model checks passed' in result.stdout


def test_make_configuration_selection(tmp_path):
    """Exercise make overrides without invoking Ruckus/Vivado or its git refresh."""
    simulation = PRESETS.parent
    stub = tmp_path/'ruckus.mk'
    stub.write_text(f'PROJECT = stale-project\nOUT_DIR := {tmp_path}/$(PROJECT)\n')
    makefile = tmp_path/'Makefile'
    makefile.write_text((simulation/'Makefile').read_text().replace(
        'include ../../submodules/ruckus/system_vivado.mk', f'include {stub}'))
    result = subprocess.run(
        ['make', '-f', str(makefile), 'sim_config', 'PROJECT=stale-command-line',
         'SIM_CONFIG=configs/bicep-basic.yaml', f'SIM_PYTHON={sys.executable}'],
        cwd=simulation, text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stdout+result.stderr
    manifests = list(tmp_path.glob('WarmTdmSystemSim-*/sim-manifest.json'))
    assert len(manifests) == 1
    manifest = read_manifest(manifests[0])
    assert manifests[0].parent.name == 'WarmTdmSystemSim-'+manifest['buildDigest']
    assert manifest['config']['boards'][0]['boardType'] == 'Bicep'
    assert str(PRESETS/'bicep-basic.yaml') in result.stdout
