#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Row-depth checks shared by the executed Rev1 and Bicep target-loader tests."""
import re

import yaml

from test_board_support import ROOT

# Checked-in presets correspond to these hardware targets. Custom simulation
# configurations remain free to choose another supported width.
SIMULATION_TARGETS = {
    'rev1-basic': ('Rev1K325ColumnInt10G', 'Rev1K325Row'),
    'bicep-basic': ('BicepK325ColumnInt1G', 'BicepK325Row'),
    'bicep-multiboard': ('BicepK325ColumnInt1G', 'BicepK325ColumnInt', 'BicepK325Row'),
}


def row_depth_catalog():
    """Read the user-facing table, including the Bicep development section."""
    catalog = {}
    for line in (ROOT/'firmware/targets/README.md').read_text().splitlines():
        cells = [cell.strip().strip('`') for cell in line.strip('|').split('|')]
        if len(cells) >= 4 and re.fullmatch(r'(Rev1|Bicep)K\d+\w+', cells[0]):
            target, top = cells[:2]
            assert target not in catalog, f'Duplicate catalog entry: {target}'
            catalog[target] = (top, int(cells[-2]), int(cells[-1]))
    return catalog


def check_row_depth(target, top, loader_output):
    """Resolve the top's default plus the final executed Tcl generic property."""
    rtl = (ROOT/f'firmware/common/warm_tdm/rtl/{top}.vhd').read_text()
    rtl = re.sub(r'--[^\n]*', '', rtl)
    default = re.search(r'ROW_ADDR_BITS_G\s*:\s*integer\s+range\s+3\s+to\s+8\s*:=\s*(\d+)', rtl)
    assert default, f'{top} must expose its row-address width'
    bits = int(default[1])
    properties = re.findall(r'^PROPERTY generic (.*)$', loader_output, re.M)
    if properties:
        override = re.search(r'\bROW_ADDR_BITS_G=(\d+)\b', properties[-1])
        if override:
            bits = int(override[1])
    assert 3 <= bits <= 8
    assert row_depth_catalog()[target] == (top, bits, 2**bits), target

    presets = ROOT/'firmware/simulations/WarmTdmSystemSim/configs'
    for preset, targets in SIMULATION_TARGETS.items():
        if target in targets:
            config = yaml.safe_load((presets/f'{preset}.yaml').read_text())
            assert config['firmware']['rowAddrBits'] == bits, (preset, target)
    return bits
