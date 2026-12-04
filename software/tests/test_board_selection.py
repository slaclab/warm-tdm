#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""CLI carrier selection without loading GUI or hardware dependencies."""
import ast
import importlib.util
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import pytest


@pytest.fixture
def parser_module(monkeypatch):
    names = ('Rev1ColumnBoard', 'Rev1ColumnAwaXeBoard', 'Rev1RowBoard',
             'BicepColumnBoard', 'BicepColumnFeb', 'BicepRowBoard', 'BicepRowFeb',
             'Rev1ColumnFeb', 'Rev1ColumnAwaXeFeb',
             'Rev1ColumnLnTesFeb', 'Rev1RowFeb')
    monkeypatch.setitem(sys.modules, 'warm_tdm', SimpleNamespace(**{n: object() for n in names}))
    monkeypatch.setitem(sys.modules, 'warm_tdm_api', SimpleNamespace(GroupConfig=SimpleNamespace))
    path = Path(__file__).resolve().parents[2]/'software/python/warm_tdm_api/_ArgParser.py'
    spec = importlib.util.spec_from_file_location('board_arg_parser_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cli_board_names_and_defaults(parser_module):
    parser = parser_module.WarmTdmArgparse()
    args = parser.parse_args([])
    assert args.columnBoardType == args.rowBoardType == 'Rev1'
    assert args.columnFrontEnd == 'Rev1ColumnFeb'
    assert args.rowFrontEnd == 'Rev1RowFeb'
    for column, row in [('Rev1', 'Rev1'), ('Rev1AwaXe', 'Rev1')]:
        args = parser.parse_args(['--columnBoardType', column, '--rowBoardType', row])
        assert args.columnBoardType in parser_module.colBoardDict
        assert args.rowBoardType in parser_module.rowBoardDict
    for option, value in [('--columnBoardType', 'Rev2'),
                          ('--columnBoardType', 'FPGA'),
                          ('--columnBoardType', 'AwaXe'),
                          ('--rowBoardType', 'FPGA'),
                          ('--columnFrontEnd', 'FpgaColFeb'),
                          ('--columnFrontEnd', 'FpgaColAwaXeFeb'),
                          ('--columnFrontEnd', 'FpgaColFebLnTes'),
                          ('--columnFrontEnd', 'BicepColFeb'),
                          ('--rowFrontEnd', 'FpgaRowFeb')]:
        with pytest.raises(SystemExit):
            parser.parse_args([option, value])


def test_row_depth_defaults_and_guidance(parser_module):
    root = Path(__file__).resolve().parents[2]
    path = root/'software/python/warm_tdm_api/_GroupConfig.py'
    spec = importlib.util.spec_from_file_location('group_config_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = module.GroupConfig(columnBoards=1, rowBoards=1)
    parser = parser_module.WarmTdmArgparse()
    args = parser.parse_args([])
    assert (args.rowAddrBits, args.maxRows) == (config.rowAddrBits, config.maxRows)
    help_text = ' '.join(parser.format_help().split())
    config_doc = ' '.join(module.GroupConfig.__doc__.split())
    default_claim = f'Software default {args.rowAddrBits} (depth {config.rowAddrDepth})'
    assert default_claim in help_text
    assert default_claim in config_doc
    assert f'Default {args.maxRows} (full depth of a {args.rowAddrBits}-bit build)' in help_text

    # Advertised board-top defaults must agree with the actual entity defaults,
    # even when a target overrides them and would hide a changed RTL default.
    for top in ('ColumnBoard', 'RowBoard', 'Rev1ColumnAwaXeBoard',
                'BicepColumnBoard', 'BicepRowBoard'):
        rtl = (root/f'firmware/common/warm_tdm/rtl/{top}.vhd').read_text()
        bits = int(re.search(r'ROW_ADDR_BITS_G\s*:[^;]+:=\s*(\d+)', rtl)[1])
        assert args.rowAddrBits == bits
        assert args.maxRows == 2**bits

    # Direct construction must use the same depth as the CLI/GroupConfig path.
    # Read signatures without importing the hardware/GUI dependency stack.
    for path in (root/'firmware/python/warm_tdm').glob('*.py'):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == '__init__':
                defaults = dict(zip([arg.arg for arg in node.args.args][-len(node.args.defaults):],
                                    node.args.defaults))
                for name, expected in (('rows', args.maxRows), ('maxRows', args.maxRows),
                                       ('rowAddrBits', args.rowAddrBits)):
                    if name in defaults:
                        assert ast.literal_eval(defaults[name]) == expected, (path.name, name)

    # Target-loader tests reconcile this catalog with executed Tcl settings.
    catalog = (root/'firmware/targets/README.md').read_text()
    target = 'Rev1K160ColumnInt1G'
    row = re.search(rf'^\| `{target}` \| `\w+` \| (\d+) \| (\d+) \|$', catalog, re.M)
    assert row
    bits, depth = map(int, row.groups())
    assert f'{target}: {bits} (depth {depth})' in help_text
    assert f'{target}: {bits} (depth {depth})' in config_doc
    for line in catalog.splitlines():
        if line.startswith('| `BicepK'):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            bits, depth = map(int, cells[-2:])
            assert f'Current Bicep targets: {bits} (depth {depth})' in help_text

    # The documented command selects a valid software extent for the bitfile.
    args = parser.parse_args(['--rowAddrBits', row[1], '--maxRows', row[2]])
    config = module.GroupConfig(columnBoards=1, rowBoards=1,
                               rowAddrBits=args.rowAddrBits, maxRows=args.maxRows)
    assert config.maxRows == config.rowAddrDepth


@pytest.mark.parametrize('board,front_end', [
    ('Rev1', 'Rev1ColumnFeb'),
    ('Rev1', 'Rev1ColumnLnTesFeb'),
    ('Rev1AwaXe', 'Rev1ColumnAwaXeFeb'),
])
def test_rev1_front_end_selection(parser_module, board, front_end):
    parser = parser_module.WarmTdmArgparse()
    args = parser.parse_args(['--columnBoardType', board, '--columnFrontEnd', front_end])
    selected = parser_module.arg_dict(args)
    assert selected['colFeClass'] is getattr(parser_module.warm_tdm, front_end)
    assert selected['rowFeClass'] is parser_module.warm_tdm.Rev1RowFeb


def test_bicep_column_selection(parser_module):
    parser = parser_module.WarmTdmArgparse()
    args = parser.parse_args(['--columnBoardType', 'Bicep', '--columnFrontEnd', 'BicepColumnFeb'])
    selected = parser_module.arg_dict(args)
    assert selected['colBoardClass'] is parser_module.colBoardDict['Bicep']
    assert selected['colFeClass'] is parser_module.colFeDict['BicepColumnFeb']
    assert selected['initRead'] is False
    for options in [['--columnBoardType', 'Bicep'], ['--columnFrontEnd', 'BicepColumnFeb']]:
        with pytest.raises(ValueError, match='Bicep column boards require'):
            parser_module.arg_dict(parser.parse_args(options))


def test_bicep_row_selection(parser_module):
    parser = parser_module.WarmTdmArgparse()
    for column in ([], ['--columnBoardType', 'Bicep', '--columnFrontEnd', 'BicepColumnFeb']):
        args = parser.parse_args(column + [
            '--rowBoardType', 'Bicep', '--rowFrontEnd', 'BicepRowFeb',
            '--rowAddrBits', '7', '--maxRows', '128'])
        selected = parser_module.arg_dict(args)
        assert selected['rowBoardClass'] is parser_module.rowBoardDict['Bicep']
        assert selected['rowFeClass'] is parser_module.rowFeDict['BicepRowFeb']
        assert selected['groupConfig'].maxRows == 128
    for options in [['--rowBoardType', 'Bicep'], ['--rowFrontEnd', 'BicepRowFeb']]:
        with pytest.raises(ValueError, match='Bicep row boards require'):
            parser_module.arg_dict(parser.parse_args(options))


def test_manifest_selection(parser_module, tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root/'software/python'))
    from warm_tdm_sim.config import load_config, generate
    preset = root/'firmware/simulations/WarmTdmSystemSim/configs/bicep-multiboard.yaml'
    manifest = generate(load_config(preset), tmp_path, root)
    parser = parser_module.WarmTdmArgparse()
    options = ['--simManifest', str(tmp_path/'sim-manifest.json')]
    args = parser.parse_args(options)
    selected = parser_module.arg_dict(args)
    assert args.columnBoards == 2 and args.rowBoards == 1
    assert args.sim and args.simPgpRing and not args.floatPid
    assert args.maxRows == 128 and args.rowAddrBits == 7
    assert selected['colBoardClass'] is parser_module.warm_tdm.BicepColumnBoard
    assert selected['rowFeClass'] is parser_module.warm_tdm.BicepRowFeb
    assert selected['simEndpoints'] == manifest['config']['endpoints']
    assert selected['simulationSession'].root is None
    assert parser.parse_args(options+['--maxRows', '32']).maxRows == 32
    for override in (['--sim'], ['--emulate'], ['--floatPid'], ['--rowBoards=1'],
                     ['--rowAddrBits', '7'], ['--columnFrontEnd', 'BicepColumnFeb']):
        with pytest.raises(SystemExit):
            parser.parse_args(options+override)
