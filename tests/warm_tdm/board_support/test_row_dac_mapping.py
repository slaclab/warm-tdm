#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Physical RS mapping with real SURF AXI/CDC/RAM and an independent pin decoder."""
import re
import shutil
import subprocess

import pytest

from test_board_support import ROOT, HERE, SURF, FLAGS, SOURCES, run_cocotb


@pytest.fixture(scope='module')
def row_compiled(tmp_path_factory):
    if not shutil.which('ghdl'):
        pytest.skip('GHDL is required')
    build = tmp_path_factory.mktemp('row_dac_mapping')
    rtl = ROOT/'firmware/common/warm_tdm/rtl'
    index = {p.stem: p for p in SURF.rglob('*.vhd') if 'tests' not in p.parts}

    def command(*args):
        result = subprocess.run(['ghdl', *args], cwd=build, text=True,
                                capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr

    names = ['ArbiterPkg', 'AxiLiteCrossbar', 'AxiLiteAsync', 'AxiDualPortRam',
             'RstSync', 'RegisterVector', 'SynchronizerFifo', 'FifoAsync',
             'FifoWrFsm', 'FifoRdFsm', 'FifoOutputPipeline',
             'SimpleDualPortRam', 'SimpleDualPortRamInferred',
             'DualPortRam', 'TrueDualPortRamInferred', 'LutRam']
    command('-i', *FLAGS, '--work=surf', *[str(SURF/f) for f in SOURCES],
            *[str(index[n]) for n in names])
    # AxiDualPortRam's unused vendor/block-RAM branch needs a declaration.
    # Fail if selected: the production row memories must use inferred LUT RAM.
    source = index['TrueDualPortRam'].read_text()
    entity = source[:re.search(r'^architecture\b', source, re.M | re.I).start()]
    guard = build/'TrueDualPortRam_guard.vhd'
    guard.write_text(entity + '''architecture guard of TrueDualPortRam is
begin
   assert false report "Unexpected vendor/block RAM in row mapping test" severity failure;
end architecture;
''')
    command('-i', *FLAGS, '--work=surf', str(guard))
    command('-i', *FLAGS, '--work=warm_tdm', *[str(rtl/f'{n}.vhd') for n in
            ('WarmTdmPkg', 'TimingPkg', 'RowDacDriver')])
    command('-i', *FLAGS, str(HERE/'RowDacMappingTb.vhd'))
    command('-m', *FLAGS, 'RowDacMappingTb')
    return build


@pytest.mark.parametrize('bicep', [False, True], ids=['Rev1', 'Bicep'])
def test_row_output_mapping(row_compiled, bicep):
    run_cocotb(row_compiled, bicep, 'RowDacMappingTb', 'row_dac_mapping_cocotb', 1)
