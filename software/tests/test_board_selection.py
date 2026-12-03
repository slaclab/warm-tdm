#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""CLI carrier selection without loading GUI or hardware dependencies."""
import importlib.util
from pathlib import Path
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
