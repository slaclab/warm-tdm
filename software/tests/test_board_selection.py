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
    names = ('ColumnRev1Board', 'ColumnRev1AwaXeBoard', 'RowRev1Board',
             'ColumnFpgaBoard', 'ColumnAwaXeFpgaBoard', 'RowFpgaBoard',
             'FpgaBoardColumnFeb', 'FpgaBoardColumnAwaXeFeb',
             'FpgaBoardColumnFebLnTes', 'FpgaBoardRowFeb')
    monkeypatch.setitem(sys.modules, 'warm_tdm', SimpleNamespace(**{n: object() for n in names}))
    monkeypatch.setitem(sys.modules, 'warm_tdm_api', SimpleNamespace())
    path = Path(__file__).resolve().parents[2]/'software/python/warm_tdm_api/_ArgParser.py'
    spec = importlib.util.spec_from_file_location('board_arg_parser_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cli_defaults_and_compatibility_names(parser_module):
    parser = parser_module.WarmTdmArgparse()
    args = parser.parse_args([])
    assert args.columnBoardType == args.rowBoardType == 'Rev1'
    for column, row in [('Rev1', 'Rev1'), ('Rev1AwaXe', 'Rev1'),
                        ('FPGA', 'FPGA'), ('AwaXe', 'FPGA')]:
        args = parser.parse_args(['--columnBoardType', column, '--rowBoardType', row])
        assert args.columnBoardType in parser_module.colBoardDict
        assert args.rowBoardType in parser_module.rowBoardDict
    with pytest.raises(SystemExit):
        parser.parse_args(['--columnBoardType', 'Rev2'])
