#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Strict system-simulation configuration and reproducible HDL/manifest generation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

PROFILES = {'Rev1': {'Column': 'Rev1ColumnFeb', 'Row': 'Rev1RowFeb'},
            'Bicep': {'Column': 'BicepColumnFeb', 'Row': 'BicepRowFeb'}}
# Start with the existing, single-bank load. Other topologies need a separately
# verified software RowMap/fixture recipe before being advertised by a preset.
# (row selects, chip selects); names match WaferSimPkg's finite presets.
LOADS = {'WAFER': (32, 0), 'WAFER_32': (32, 0), 'LOAD_BOARD': (32, 0),
         'WAFER_8X10': (10, 8), 'BICEP3': (22, 0), 'NIST_50R': (10, 5), 'BA4': (10, 6)}


def keys(value, allowed, required=()):
    if not isinstance(value, dict) or set(value)-set(allowed) or set(required)-set(value):
        raise ValueError(f'Expected fields {allowed}; required {required}; got {value!r}')


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name} must be an integer in {low}..{high}')
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def resolve(raw):
    keys(raw, ('schemaVersion', 'boards', 'firmware', 'transport', 'load', 'portBase'),
         ('schemaVersion', 'boards', 'firmware', 'transport', 'load'))
    if type(raw['schemaVersion']) is not int or raw['schemaVersion'] != 1:
        raise ValueError('Unsupported schemaVersion')
    boards = raw['boards']
    if not isinstance(boards, list) or not 2 <= len(boards) <= 4:
        raise ValueError('Supported topology: one to three columns followed by one row')
    normalized = []
    for i, b in enumerate(boards):
        keys(b, ('name', 'boardType', 'role', 'frontEnd', 'coordinator'),
             ('name', 'boardType', 'role', 'frontEnd'))
        if not isinstance(b['name'], str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', b['name']):
            raise ValueError('Board names must be alphanumeric identifiers')
        role = 'Row' if i == len(boards)-1 else 'Column'
        if b['role'] != role or b['boardType'] not in PROFILES:
            raise ValueError('Unsupported board role/profile or ring order')
        if b['frontEnd'] != PROFILES[b['boardType']][role]:
            raise ValueError('Unsupported board/front-end pairing')
        coordinator = b.get('coordinator', False)
        if type(coordinator) is not bool or coordinator != (i == 0):
            raise ValueError('Only the first column must be coordinator')
        normalized.append(dict(b, coordinator=coordinator))
    if len({b['name'] for b in boards}) != len(boards):
        raise ValueError('Duplicate board names')
    if len({b['boardType'] for b in boards}) != 1:
        raise ValueError('Mixed carrier rings are not yet supported')
    fw = raw['firmware']
    keys(fw, ('pid', 'ethernet', 'rowAddrBits'), ('pid', 'ethernet', 'rowAddrBits'))
    if fw['pid'] not in ('Int', 'Fp') or fw['ethernet'] not in ('1G', '10G'):
        raise ValueError('Invalid PID/Ethernet selection')
    integer(fw['rowAddrBits'], 3, 8, 'rowAddrBits')
    if boards[0]['boardType'] == 'Bicep' and (fw['pid'], fw['ethernet'], fw['rowAddrBits']) != ('Int', '1G', 7):
        raise ValueError('Bicep currently supports Int/1G/7-bit profiles only')
    if raw['transport'] not in ('Direct', 'PgpRing'):
        raise ValueError('transport must be Direct or PgpRing')
    load = raw['load']
    keys(load, ('profile', 'detectors', 'variationSeed'), ('profile', 'detectors', 'variationSeed'))
    if load['profile'] not in LOADS:
        raise ValueError('Unsupported load profile')
    integer(load['detectors'], 1, 2, 'detectors')
    integer(load['variationSeed'], 0, 2147483647, 'variationSeed')
    rows, chips = LOADS[load['profile']]
    if (rows+chips)*load['detectors'] > 32:
        raise ValueError('Detector topology exceeds 32 physical row-select outputs')
    bits = (rows-1).bit_length() + (chips-1).bit_length() if chips else (rows-1).bit_length()
    if fw['rowAddrBits'] < bits:
        raise ValueError('Detector row addressing exceeds logical RAM depth')
    base = integer(raw.get('portBase', 10000), 1024, 44000, 'portBase')
    # Rogue stream endpoints occupy port pairs; reserve complete application
    # banks (16 ring destinations) even when a preset instantiates fewer boards.
    endpoints = []
    for i in range(len(boards)):
        srp_base = base if raw['transport'] == 'PgpRing' else base+128*i
        data_base = base+1024+128*i
        endpoints.append(dict(srp=srp_base+2*i if raw['transport'] == 'PgpRing' else srp_base, data=base+1024+2*i,
                              srpBase=base+128*i, dataBase=data_base,
                              pgp=0 if raw['transport'] == 'PgpRing' else base+2048+40*i))
    return dict(schemaVersion=1, boards=normalized, firmware=dict(fw),
                transport=raw['transport'], load=dict(load), portBase=base,
                controlPort=base+4096, endpoints=endpoints)


def load_config(path):
    return resolve(yaml.safe_load(Path(path).read_text()))


def source_identity(root):
    tracked = subprocess.check_output(['git','ls-files','-c','-z'], cwd=root).split(b'\0')
    untracked = subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'], cwd=root).split(b'\0')
    source_suffixes = {'.py','.vhd','.v','.sv','.svh','.tcl','.xdc','.c','.cc','.cpp','.h','.mk'}
    paths = set(tracked)
    for name in untracked:
        path = Path(name.decode())
        if path.suffix in source_suffixes or path.name in ('Makefile','ruckus.tcl') or (
                path.suffix in ('.yaml','.yml') and 'configs' in path.parts):
            paths.add(name)
    h = hashlib.sha256()
    for name in sorted(paths):
        if not name:
            continue
        path = root / name.decode()
        h.update(name+b'\0')
        if path.is_symlink():
            h.update(str(path.readlink()).encode())
        elif path.is_file():
            h.update(path.read_bytes())
        else:
            h.update(b'<missing-or-submodule>')
    revisions = {}
    for name in ('.', 'firmware/submodules/surf', 'firmware/submodules/ruckus'):
        revisions[name] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root/name, text=True).strip()
        h.update(revisions[name].encode())
        if name != '.':
            h.update(subprocess.check_output(['git', 'diff', 'HEAD', '--binary'], cwd=root/name))
            extra = subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'], cwd=root/name)
            for local in sorted(extra.split(b'\0')):
                path = root/name/local.decode()
                if local and path.is_file():
                    h.update(local+b'\0'+path.read_bytes())
    return dict(revisions=revisions, sourceDigest=h.hexdigest())


def build_manifest(config, root):
    identity = source_identity(root)
    manifest = dict(resolverVersion=1, config=config, configDigest=digest(config),
                    boardMap=[dict(name=b['name'], ringIndex=i,
                                   treePath=f"Group.HardwareGroup.{b['role']}Board[{i if b['role']=='Column' else 0}]")
                              for i,b in enumerate(config['boards'])], **identity)
    manifest['buildDigest'] = digest(manifest)
    return manifest


def generate(config, out, root):
    manifest = build_manifest(config, root)
    out.mkdir(parents=True, exist_ok=True)
    def write(name, text):
        path = out/name
        if not path.exists() or path.read_text() != text:
            path.write_text(text)
    manifest_path = out/'sim-manifest.json'
    if manifest_path.exists():
        try:
            previous = json.loads(manifest_path.read_text())
        except ValueError:
            previous = {}
        if {k: v for k, v in previous.items() if k != 'provenance'} == manifest and 'provenance' in previous:
            manifest['provenance'] = previous['provenance']
    write('sim-manifest.json', json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    fw, load = config['firmware'], config['load']
    lines = ['-- Generated by warm_tdm_sim.config; do not edit.',
             'library ieee; use ieee.std_logic_1164.all;',
             'library surf; use surf.StdRtlPkg.all;',
             'package WarmTdmSystemSimConfigPkg is']
    constants = dict(COLUMN_BOARDS_C=('positive', str(len(config['boards'])-1)),
                     DETECTORS_C=('positive', str(load['detectors'])),
                     ROW_ADDR_BITS_C=('positive', str(fw['rowAddrBits'])),
                     BICEP_C=('boolean', str(config['boards'][0]['boardType']=='Bicep').lower()),
                     FLOAT_PID_C=('boolean', str(fw['pid']=='Fp').lower()),
                     ETH_10G_C=('boolean', str(fw['ethernet']=='10G').lower()),
                     PGP_RING_C=('boolean', str(config['transport']=='PgpRing').lower()),
                     LOAD_C=('string', '"'+load['profile']+'"'),
                     VARIATION_SEED_C=('natural', str(load['variationSeed'])),
                     CONTROL_PORT_C=('natural', str(config['controlPort'])),
                     CONFIG_DIGEST_C=('slv(255 downto 0)', 'x"'+manifest['buildDigest']+'"'))
    for name, (kind, value) in constants.items():
        lines.append(f'   constant {name} : {kind} := {value};')
    for key in ('srpBase', 'dataBase', 'pgp'):
        vals=', '.join(str(e[key]) for e in config['endpoints'])
        lines.append(f'   constant {key.upper()}_PORTS_C : IntegerArray(0 to {len(config["boards"])-1}) := ({vals});')
    lines += ['end package;','']
    write('WarmTdmSystemSimConfigPkg.vhd','\n'.join(lines))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--digest-only', action='store_true')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    if args.digest_only:
        manifest = build_manifest(load_config(args.config), args.root)
    else:
        if args.out is None:
            parser.error('--out is required unless --digest-only is used')
        manifest = generate(load_config(args.config), args.out, args.root)
    print(manifest['buildDigest'])


if __name__ == '__main__':
    main()
