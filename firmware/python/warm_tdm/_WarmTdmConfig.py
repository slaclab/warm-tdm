#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr

import warm_tdm

class WarmTdmConfig(pr.Device):
    def __init__(self, *, boardType='Rev1', **kwargs):
        super().__init__(**kwargs)

        self.add(pr.RemoteVariable(
            name = 'AnaPwrEn',
            offset = 0x00,
            bitOffset = 0,
            bitSize = 1,
            base = pr.Bool))

        self.add(pr.RemoteVariable(
            name = 'AnaPwrStatus',
            mode = 'RO',
            offset = 0x00,
            bitOffset = 1,
            bitSize = 1,
            enum = {
                0: 'Disabled',
                1: 'Enabled'}))

        self.add(pr.RemoteVariable(
            name = 'TempAlert',
            mode = 'RO',
            offset = 0x18,
            bitOffset = 0,
            bitSize = 1,
            enum = {
                0: 'True',
                1: 'False'}))

        self.add(pr.RemoteVariable(
            name = 'LedEn',
            mode = 'RW',
            offset = 0x14,
            bitOffset = 0,
            bitSize = 1,
            enum = {
                0: 'Disabled',
                1: 'Enabled'}))
        

        self.add(pr.RemoteVariable(
            name = 'AsicReset',
            offset = 0x20,
            bitOffset = 0,
            bitSize = 1,
            base = pr.Bool))

        self.add(pr.RemoteVariable(
            name = 'AdcFilterEn',
            offset = 0x24,
            bitSize = 8,
            base = pr.UInt,
            disp = '{:08b}'))

        # Software-assigned Group id stamped into the self-describing data-frame
        # header (header byte 2). 0 until the multi-Group model is defined
        # (issue #80); the register exists now so the meaning can be assigned
        # later without a firmware change.
        self.add(pr.RemoteVariable(
            name = 'GroupId',
            offset = 0x28,
            bitSize = 8,
            base = pr.UInt))

        # Read-only: the PGP ring address this board discovered at link-up (the
        # frame-header boardId). Software has no other view of it.
        self.add(pr.RemoteVariable(
            name = 'BoardId',
            mode = 'RO',
            offset = 0x2C,
            bitSize = 3,
            base = pr.UInt))

        # Opt-in until board constructors provide the complete BICEP profile.
        # Older firmware has no registers at these offsets; do not probe them
        # as part of the default legacy tree's ReadAll.
        if boardType == 'Bicep':
            self.add(pr.RemoteVariable(
                name = 'CarrierType',
                mode = 'RO',
                offset = 0x30,
                bitSize = 8,
                enum = {
                    0: 'Rev1',
                    1: 'Bicep'},
                groups = ['NoConfig'],
                description = 'Compiled carrier profile; independent of PGP BoardId.'))

            self.add(pr.RemoteVariable(
                name = 'CarrierCapabilities',
                mode = 'RO',
                offset = 0x34,
                bitSize = 32,
                base = pr.UInt,
                disp = '0x{:08x}',
                groups = ['NoConfig'],
                description = 'Bit 0: rail-good inputs. Bit 1: guarded static/OSC regulator SYNC. '
                              'Bit 2: rail-qualified DAC startup.'))

            self.add(pr.RemoteVariable(
                name = 'RailGood',
                mode = 'RO',
                offset = 0x38,
                bitSize = 11,
                base = pr.UInt,
                disp = '0x{:03x}',
                groups = ['NoConfig'],
                description = 'Synchronized raw rail-good levels; not DAC initialization readiness. '
                              'Bits 0..10: 1.0VD, 1.8VD, 1.2MGT, 3.3VD, 3.5VA, '
                              '3.3VA, 2.0VA, 1.8VA, 5.3VA, -5.3VA, -3.3VA.'))

            self.add(pr.RemoteVariable(
                name = 'DacOutputEnable',
                mode = 'RW',
                offset = 0x3C,
                bitSize = 1,
                base = pr.Bool,
                groups = ['NoConfig'],
                description = 'Explicit enable after DacReady. Cleared on loss of readiness; '
                              'early requests are discarded. Never restore from a saved configuration.'))

            for name, bit in (('DacReady', 0), ('DacOutputsEnabled', 1), ('DacInitRequest', 2)):
                self.add(pr.RemoteVariable(
                    name = name,
                    mode = 'RO',
                    offset = 0x40,
                    bitOffset = bit,
                    bitSize = 1,
                    base = pr.Bool,
                    groups = ['NoConfig']))

            self.add(pr.RemoteVariable(
                name = 'DacStartupState',
                mode = 'RO',
                offset = 0x40,
                bitOffset = 8,
                bitSize = 3,
                enum = {
                    0: 'Off',
                    1: 'Qualify',
                    2: 'Initialize',
                    3: 'Settle',
                    4: 'Ready',
                    5: 'Fault'},
                groups = ['NoConfig']))

            self.add(pr.RemoteVariable(
                name = 'DacStartupFault',
                mode = 'RO',
                offset = 0x44,
                bitSize = 6,
                base = pr.UInt,
                disp = '0x{:02x}',
                groups = ['NoConfig'],
                description = 'Sticky bits: 0 qualification/idle timeout, 1 initialization timeout, '
                              '2 rail loss, 3 timing loss, 4 SPI initialization error, 5 completion lost. '
                              'Clear by disabling analog power. Loss faults reinitialize automatically; '
                              'timeout/error requires power off/on. Outputs always need explicit enable.'))
