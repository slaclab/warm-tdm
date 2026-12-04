#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Production startup engines; inferred SPI shadow RAM, parallel table fixtures.

The parallel table fixture returns nonzero values deliberately: BICEP startup
must initialize independently of prior host/DSP table writes. AXI CDC is wired
through in this fixture; physical CDC and implementation require Vivado.
"""
import re
import shutil
import subprocess
import pytest
from test_board_support import ROOT, HERE, SURF, FLAGS, SOURCES, run_cocotb


@pytest.fixture(scope='module')
def engines_compiled(tmp_path_factory):
    if not shutil.which('ghdl'):
        pytest.skip('GHDL is required')
    build = tmp_path_factory.mktemp('dac_engines')
    rtl = ROOT / 'firmware/common/warm_tdm/rtl'
    index = {p.stem: p for p in SURF.rglob('*.vhd') if 'tests' not in p.parts}

    def command(*args):
        result = subprocess.run(['ghdl', *args], cwd=build, text=True,
                                capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr

    command('-a', *FLAGS, '--work=unisim', str(ROOT/'tests/common/vhdl/unisim_vcomponents.vhd'))
    names = ['ArbiterPkg', 'AxiLiteCrossbar', 'AxiLiteRegs', 'SpiMaster', 'AxiSpiMaster',
             'DualPortRam', 'TrueDualPortRamInferred', 'LutRam', 'PwrUpRst', 'RstSync']
    command('-i', *FLAGS, '--work=surf', *[str(SURF/f) for f in SOURCES],
            *[str(index[n]) for n in names])
    models = {
        'AxiLiteAsync': '''
   mAxiReadMaster <= sAxiReadMaster;
   mAxiWriteMaster <= sAxiWriteMaster;
   sAxiReadSlave <= mAxiReadSlave;
   sAxiWriteSlave <= mAxiWriteSlave;
''',
        'AxiDualPortRam': '''
   dout <= (others => '1');
   axiReadSlave <= AXI_LITE_READ_SLAVE_EMPTY_DECERR_C;
   axiWriteSlave <= AXI_LITE_WRITE_SLAVE_EMPTY_DECERR_C;
   axiWrValid <= '0';
   axiWrStrobe <= (others => '0');
   axiWrAddr <= (others => '0');
   axiWrData <= (others => '0');
''',
    }
    for name, body in models.items():
        source = index[name].read_text()
        entity = source[:re.search(r'^architecture\b', source, re.M|re.I).start()]
        path = build / f'{name}_fixture.vhd'
        path.write_text(entity + f'architecture fixture of {name} is\nbegin\n{body}end architecture;\n')
        command('-i', *FLAGS, '--work=surf', str(path))
    command('-i', *FLAGS, '--work=warm_tdm', *[str(rtl/f'{n}.vhd') for n in
            ['WarmTdmPkg', 'TimingPkg', 'WarmTdmDacHandshake', 'FastDacDriver', 'RowDacDriver', 'SerialDacDriver', 'FeSpi']])
    command('-i', *FLAGS, str(HERE/'DacEnginesTb.vhd'))
    command('-m', *FLAGS, 'DacEnginesTb')
    return build


@pytest.mark.parametrize("bicep", [False, True], ids=["Rev1", "Bicep"])
def test_dac_engines(engines_compiled, bicep):
    run_cocotb(engines_compiled, bicep, 'DacEnginesTb', 'dac_engines_cocotb', 1)


@pytest.fixture(scope='module')
def handshake_compiled(tmp_path_factory):
    if not shutil.which('ghdl'):
        pytest.skip('GHDL is required')
    build = tmp_path_factory.mktemp('dac_handshake')
    rtl = ROOT / 'firmware/common/warm_tdm/rtl'
    commands = [
        ['-i', *FLAGS, '--work=surf', *[str(SURF/f) for f in SOURCES],
         str(SURF/'base/general/rtl/PwrUpRst.vhd'),
         str(SURF/'base/sync/rtl/RstSync.vhd')],
        ['-i', *FLAGS, '--work=warm_tdm', str(rtl/'WarmTdmPkg.vhd'),
         str(rtl/'WarmTdmDacHandshake.vhd')],
        ['-i', *FLAGS, str(HERE/'DacHandshakeTb.vhd')],
        ['-m', *FLAGS, 'DacHandshakeTb'],
    ]
    for command in commands:
        result = subprocess.run(['ghdl', *command], cwd=build, text=True,
                                capture_output=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr
    return build


@pytest.mark.parametrize('board_type', ['REV1_C', 'BICEP_C'])
@pytest.mark.parametrize('engines', [1, 4], ids=['row', 'column'])
def test_dac_handshake(handshake_compiled, board_type, engines):
    result = subprocess.run([
        'ghdl', '-r', *FLAGS, 'DacHandshakeTb',
        f'-gBOARD_TYPE_G={board_type}', f'-gNUM_TIMING_DACS_G={engines}',
        '--assert-level=error', '--stop-time=20us',
    ], cwd=handshake_compiled, text=True, capture_output=True, timeout=30)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert 'DacHandshakeTb PASSED' in output, output
