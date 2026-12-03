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
             'BicepColumnBoard', 'BicepColumnFeb',
             'FpgaBoardColumnFeb', 'FpgaBoardColumnAwaXeFeb',
             'FpgaBoardColumnFebLnTes', 'FpgaBoardRowFeb')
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
    for column, row in [('Rev1', 'Rev1'), ('Rev1AwaXe', 'Rev1')]:
        args = parser.parse_args(['--columnBoardType', column, '--rowBoardType', row])
        assert args.columnBoardType in parser_module.colBoardDict
        assert args.rowBoardType in parser_module.rowBoardDict
    for option, value in [('--columnBoardType', 'Rev2'),
                          ('--columnBoardType', 'FPGA'),
                          ('--columnBoardType', 'AwaXe'),
                          ('--rowBoardType', 'FPGA')]:
        with pytest.raises(SystemExit):
            parser.parse_args([option, value])


def test_bicep_column_selection(parser_module):
    parser = parser_module.WarmTdmArgparse()
    args = parser.parse_args(['--columnBoardType', 'Bicep', '--columnFrontEnd', 'BicepColFeb'])
    selected = parser_module.arg_dict(args)
    assert selected['colBoardClass'] is parser_module.colBoardDict['Bicep']
    assert selected['colFeClass'] is parser_module.colFeDict['BicepColFeb']
    assert selected['initRead'] is False
    for options in [['--columnBoardType', 'Bicep'], ['--columnFrontEnd', 'BicepColFeb']]:
        with pytest.raises(ValueError, match='Bicep column boards require'):
            parser_module.arg_dict(parser.parse_args(options))
