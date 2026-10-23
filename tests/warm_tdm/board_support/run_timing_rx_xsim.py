#!/usr/bin/env python3
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
"""Run the production timing PHY test using Vivado 2024.1 vendor models.

Source Vivado settings first. Pass an output directory outside tracked sources.
Dependencies are read from the real entity/package declarations; no PHY stubs
or generated substitutes are used. Does not open or modify a build project.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--negative-control', action='store_true',
                        help='Disable compensation and require the phase assertion to fail')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    sources = {
        'surf': {p.stem.lower(): p for p in
                 (ROOT / 'firmware/submodules/surf').rglob('*.vhd') if 'tests' not in p.parts},
        'warm_tdm': {p.stem.lower(): p for p in
                     (ROOT / 'firmware/common/warm_tdm/rtl').glob('*.vhd')},
    }
    # Some SURF vendor fallback declarations have a different filename.
    for path in (ROOT / 'firmware/submodules/surf/base/ram/dummy').glob('*.vhd'):
        for unit in re.findall(r'^entity\s+(\w+)\s+is', path.read_text(), re.M | re.I):
            sources['surf'].setdefault(unit.lower(), path)
    sources['warm_tdm']['timingrxpolaritytb'] = HERE / 'TimingRxPolarityTb.vhd'
    loaded = set()
    ordered = []

    def load(lib, name):
        key = lib.lower(), name.lower()
        if key in loaded:
            return
        loaded.add(key)
        path = sources[key[0]][key[1]]
        active = re.sub(r'--[^\n]*', '', path.read_text())
        for dep_lib, dep in re.findall(r'(?:use|entity)\s+(surf|warm_tdm)\.(\w+)', active, re.I):
            load(dep_lib, dep)
        # SURF uses component binding for family/vendor-selectable RAM wrappers.
        for component in re.findall(r'\bcomponent\s+(\w+)\s+is', active, re.I):
            if component.lower() in sources[key[0]]:
                load(key[0], component)
        ordered.append((key[0], path))

    load('warm_tdm', 'TimingRxPolarityTb')
    (output / 'sources.txt').write_text(''.join(f'{lib} {path}\n' for lib, path in ordered))
    (output / 'source-hashes.json').write_text(json.dumps(
        {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for _, path in ordered},
        indent=2) + '\n')
    with (output / 'build.log').open('w') as log:
        def run(command, timeout=300):
            log.write(' '.join(map(str, command)) + '\n')
            log.flush()
            subprocess.run(command, cwd=output, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=timeout)

        run(['vivado', '-version'])
        log.flush()
        if not re.search(r'Vivado v2024\.1\b', (output / 'build.log').read_text(), re.I):
            raise RuntimeError('This regression requires Vivado 2024.1')
        vivado = Path(os.environ['XILINX_VIVADO'])
        ini = (vivado / 'data/xsim/xsim.ini').read_text()
        ini = re.sub(r'(?m)^xpm=.*$', 'xpm=xsim.dir/xpm', ini)
        (output / 'xsim.ini').write_text(ini)
        run(['xvhdl', '--2008', '--work', 'xpm',
             str(vivado / 'data/ip/xpm/xpm_VCOMP.vhd')])
        run(['xvlog', '--sv', '--work', 'xpm',
             str(vivado / 'data/ip/xpm/xpm_memory/hdl/xpm_memory.sv')])
        # Batch adjacent files by library while preserving dependency order.
        groups = []
        for lib, path in ordered:
            if not groups or groups[-1][0] != lib:
                groups.append((lib, []))
            groups[-1][1].append(str(path))
        for lib, paths in groups:
            run(['xvhdl', '--2008', '--work', lib, *paths])
        generic_args = ['-generic_top', 'COMPENSATE_G=false'] if args.negative_control else []
        run(['xelab', *generic_args, '--debug', 'typical', '-L', 'unisim', '-L', 'unimacro',
             '-L', 'secureip', '-L', 'xpm', 'warm_tdm.TimingRxPolarityTb', '-s', 'TimingRxPolarityTb'])
        log.flush()
        if 'remains a black box' in (output / 'build.log').read_text():
            raise RuntimeError('Unbound simulation component; see build.log')
        run(['xsim', 'TimingRxPolarityTb', '-runall'], timeout=600)
    transcript = (output / 'build.log').read_text()
    if args.negative_control:
        if 'Failure: Compensated word clock differs from legacy phase' not in transcript:
            raise RuntimeError('Negative control did not trigger the phase assertion')
        print(f'Negative control correctly rejected uncompensated clock; evidence: {output}')
        return
    if 'TimingRxPolarityTb PASSED' not in transcript or re.search(r'(?im)^\s*(Fatal|Error|Failure):', transcript):
        raise RuntimeError(f'Timing test did not pass; see {output / "build.log"}')
    print(f'TimingRxPolarityTb PASSED; evidence: {output}')


if __name__ == '__main__':
    main()
