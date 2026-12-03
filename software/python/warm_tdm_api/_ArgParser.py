import argparse

import warm_tdm_api
import warm_tdm

class WarmTdmArgparse(argparse.ArgumentParser):
    def __init__(self):
        super().__init__()

        self.add_argument(
            "--gui",
            action = 'store_true',
            default = False,
            help = "Launch PyDM GUI after starting the server")

        self.add_argument(
            "--docs",
            type     = str,
            required = False,
            default = '',
            help     = "Path to store generated documentation")

        self.add_argument(
            "--sim",
            action = 'store_true',
            default = False,
            help = "Run in simulation mode (disables polling, increases timeout)")

        self.add_argument(
            "--simPgpRing",
            action = 'store_true',
            default = False,
            help = "In --sim, reach the row board over the fully simulated PGP "
                   "ring through the coordinator (matches real hardware). MUST "
                   "match the GroupTb SIM_PGP_GT_C toggle the sim was built with. "
                   "Omit for the historical per-board direct-SRP bypass.")

        self.add_argument(
            "--emulate",
            action = 'store_true',
            default = False,
            help = "Run in emulation mode (no hardware)")

        self.add_argument(
            "--ip",
            type     = str,
            default = '192.168.3.11',
            help     = "IP address of the group coordinator board")

        self.add_argument(
            "--pollEn",
            action = 'store_true',
            default = False,
            help = 'Enable polling on startup')

        self.add_argument(
            "--initRead",
            action = argparse.BooleanOptionalAction,
            default = True,
            help = 'Read all registers on startup (use --no-initRead to skip; '
                   'automatically skipped for simulation and Bicep column power-up)')

        self.add_argument(
            "--rowBoards",
            type     = int,
            default  = 1,
            help     = "Number of row boards in group")

        self.add_argument(
            "--numRowSelects",
            type = int,
            default = 32,
            help = 'Number of row selects on row board')

        self.add_argument(
            "--numChipSelects",
            type = int,
            default = 0,
            help = 'Number of chip selects on row board')

        self.add_argument(
            "--rowAddrBits",
            type = int,
            default = 8,
            help = "Hardware row-address width: the deployed RTL generic "
                   "ROW_ADDR_BITS_G (3..8). The firmware row RAMs are "
                   "2**rowAddrBits deep. Default 8 (depth 256), the RTL default; "
                   "use 5 (depth 32) for the Rev1K160ColumnInt1G target. "
                   "Current Bicep targets use 7 (depth 128). "
                   "This must match the loaded bitfile.")

        self.add_argument(
            "--maxRows",
            type = int,
            default = 256,
            help = "Number of row indices the software maps/uses. A software "
                   "choice bounded by the hardware depth: 1 <= maxRows <= "
                   "2**rowAddrBits. Default 256 (full depth of an 8-bit build).")

        self.add_argument(
            "--columnBoards",
            type     = int,
            default  = 1,
            help     = "Number of column boards in group")

        self.add_argument(
            "--columnBoardType",
            choices= ['Rev1', 'Rev1AwaXe', 'Bicep'],
            default= 'Rev1',
            help = "Column hardware profile: carrier family and optional AwaXe variant. "
                   "Select the matching front-end model with --columnFrontEnd.")

        self.add_argument(
            "--rowBoardType",
            choices= ['Rev1', 'Bicep'],
            default= 'Rev1',
            help = "Row carrier family. Select the matching front-end model "
                   "with --rowFrontEnd.")

        self.add_argument(
            "--columnFrontEnd",
            choices= ['Rev1ColumnFeb', 'Rev1ColumnAwaXeFeb', 'Rev1ColumnLnTesFeb', 'BicepColumnFeb'],
            default= 'Rev1ColumnFeb',
            help = "Column analog front-end model (same name as its Python class)")

        self.add_argument(
            "--floatPid",
            action = 'store_true',
            default = False,
            help = 'Select floating-point PID for an Fp column target; omit for Int. '
                   'Must match the loaded bitfile.')

        self.add_argument(
            "--rowFrontEnd",
            choices= ['Rev1RowFeb', 'BicepRowFeb'],
            default= 'Rev1RowFeb',
            help = "Row analog front-end model (same name as its Python class)")


colBoardDict = {
    'Bicep': warm_tdm.BicepColumnBoard,
    'Rev1': warm_tdm.Rev1ColumnBoard,
    'Rev1AwaXe': warm_tdm.Rev1ColumnAwaXeBoard}


colFeDict = {
    'BicepColumnFeb': warm_tdm.BicepColumnFeb,
    'Rev1ColumnFeb': warm_tdm.Rev1ColumnFeb,
    'Rev1ColumnAwaXeFeb': warm_tdm.Rev1ColumnAwaXeFeb,
    'Rev1ColumnLnTesFeb': warm_tdm.Rev1ColumnLnTesFeb}

rowBoardDict = {
    'Bicep': warm_tdm.BicepRowBoard,
    'Rev1': warm_tdm.Rev1RowBoard}

rowFeDict = {
    'BicepRowFeb': warm_tdm.BicepRowFeb,
    'Rev1RowFeb': warm_tdm.Rev1RowFeb}


def arg_dict(args):
    if (args.columnBoardType == 'Bicep') != (args.columnFrontEnd == 'BicepColumnFeb'):
        raise ValueError('Bicep column boards require --columnFrontEnd BicepColumnFeb')
    if (args.rowBoardType == 'Bicep') != (args.rowFrontEnd == 'BicepRowFeb'):
        raise ValueError('Bicep row boards require --rowFrontEnd BicepRowFeb')
    ret = {}
    ret['pollEn'] = args.pollEn
    ret['simulation'] = args.sim
    ret['simPgpRing'] = args.simPgpRing
    ret['emulate'] = args.emulate
    ret['numRowSelects'] = args.numRowSelects
    ret['numChipSelects'] = args.numChipSelects
    # Bicep serial-DAC reads are rejected until rail-qualified initialization
    # finishes. Start its tree without bulk reads; bring-up reads follow power-up.
    ret['initRead'] = args.initRead and not args.sim and args.columnBoardType != 'Bicep'
    ret['colBoardClass'] = colBoardDict[args.columnBoardType]
    ret['colFeClass'] = colFeDict[args.columnFrontEnd]
    ret['rowBoardClass'] = rowBoardDict[args.rowBoardType]
    ret['rowFeClass'] = rowFeDict[args.rowFrontEnd]
    ret['useFloatPid'] = args.floatPid
    ret['groupConfig'] = warm_tdm_api.GroupConfig(
        columnBoards=args.columnBoards,
        rowBoards=args.rowBoards,
        maxRows=args.maxRows,
        rowAddrBits=args.rowAddrBits,
        host=args.ip)
    return ret
