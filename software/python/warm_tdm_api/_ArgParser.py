import argparse
import sys

import warm_tdm_api
import warm_tdm

class WarmTdmArgparse(argparse.ArgumentParser):
    def __init__(self):
        super().__init__(allow_abbrev=False)

        self.add_argument(
            "--simManifest",
            help = "Generated sim-manifest.json; verifies the live simulator before startup")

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
                   "match the simulator transport. Prefer --simManifest for WarmTdmSystemSim. "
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
            default = 7,
            help = "Hardware row-address width: the deployed RTL generic "
                   "ROW_ADDR_BITS_G (3..8). The firmware row RAMs are "
                   "2**rowAddrBits deep. Software default %(default)s (depth 128), "
                   "matching the board-top defaults. "
                   "Rev1K160ColumnInt1G: 6 (depth 64). Current Bicep targets: "
                   "7 (depth 128). Check firmware/targets/README.md for each image; "
                   "set --maxRows at or below its depth. This must match the loaded bitfile.")

        self.add_argument(
            "--maxRows",
            type = int,
            default = 128,
            help = "Number of row indices the software maps/uses. A software "
                   "choice bounded by the hardware depth: 1 <= maxRows <= "
                   "2**rowAddrBits. Default %(default)s (full depth of a 7-bit build); "
                   "set this explicitly when selecting a smaller --rowAddrBits.")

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

    def parse_known_args(self, args=None, namespace=None):
        tokens = list(sys.argv[1:] if args is None else args)
        parsed, remaining = super().parse_known_args(tokens, namespace)
        if parsed.simManifest:
            structural = {'--sim', '--simPgpRing', '--emulate', '--ip', '--rowBoards',
                          '--columnBoards', '--numRowSelects', '--numChipSelects',
                          '--rowAddrBits', '--columnBoardType', '--rowBoardType',
                          '--columnFrontEnd', '--rowFrontEnd', '--floatPid'}
            conflict = structural.intersection(t.split('=')[0] for t in tokens)
            if conflict:
                self.error('--simManifest supplies structural settings; remove ' + ', '.join(sorted(conflict)))
            from warm_tdm_sim.client import read_manifest
            parsed.simulationManifest = read_manifest(parsed.simManifest)
            c = parsed.simulationManifest['config']
            parsed.sim = True
            parsed.simPgpRing = c['transport'] == 'PgpRing'
            parsed.columnBoards = len(c['boards'])-1
            parsed.rowBoards = 1
            from warm_tdm_sim.config import LOADS
            parsed.numRowSelects, parsed.numChipSelects = LOADS[c['load']['profile']]
            parsed.columnBoardType = c['boards'][0]['boardType']
            parsed.rowBoardType = c['boards'][-1]['boardType']
            parsed.columnFrontEnd = c['boards'][0]['frontEnd']
            parsed.rowFrontEnd = c['boards'][-1]['frontEnd']
            parsed.floatPid = c['firmware']['pid'] == 'Fp'
            parsed.rowAddrBits = c['firmware']['rowAddrBits']
            if not any(t.split('=')[0] == '--maxRows' for t in tokens):
                parsed.maxRows = 2**parsed.rowAddrBits
        return parsed, remaining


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
    if getattr(args, 'simManifest', None):
        from warm_tdm_sim.client import SimulationSession
        ret['simEndpoints'] = args.simulationManifest['config']['endpoints']
        ret['simulationSession'] = SimulationSession(args.simulationManifest)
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
