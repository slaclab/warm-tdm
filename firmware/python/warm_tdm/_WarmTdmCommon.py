#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr

import surf.axi
import surf.xilinx
import surf.devices.micron
import surf.devices.microchip
import surf.devices.ti
import surf.devices.nxp
import surf.devices.linear
import surf.devices.transceivers

import warm_tdm

class WarmTdmCommon(pr.Device):
    def __init__(self,
                 local_therm_channels       = None,
                 fe_therm_channels          = None,
                 *,
                 boardType                  = 'Rev1',
                 pacShunts                  = None,
                 localThermistorCalibration = None,
                 feThermistorCalibration    = None,
                 **kwargs):
        super().__init__(**kwargs)

        self.add(surf.axi.AxiVersion(
            offset = 0x0000))

        self.add(warm_tdm.WarmTdmConfig(
            boardType = boardType,
            offset = 0x7000))

        # XADC channel order follows the physical thermistor connectors.
        if boardType == 'Bicep':
            default_local_channels = [0, 8, 1, 9, 2, 10]
            default_fe_channels    = [3, 11]
        elif boardType == 'Rev1':
            default_local_channels = [9, 10, 1, 11, 0, 3]
            default_fe_channels    = [2, 8]

        if local_therm_channels is None:
            local_therm_channels = default_local_channels
        if fe_therm_channels is None:
            fe_therm_channels = default_fe_channels

        local_therm_channels = list(local_therm_channels)
        fe_therm_channels    = list(fe_therm_channels)

        self.add(surf.xilinx.Xadc(
            enabled = boardType == 'Bicep',
            offset = 0x00001000,
            groups = ['NoConfig'],
            auxChannels = local_therm_channels + fe_therm_channels))

        self.add(surf.devices.micron.AxiMicronN25Q(
            enabled = False,
            groups = ['NoConfig'],
            offset = 0x00002000))

        # BICEP C00 uses U19A (0x6F) for 12VA and U19B (0x6A) for 12VD.
        # Both carriers expose 0x6F at 0x3000 and 0x6A at 0x3400.
        self.add(surf.devices.linear.Ltc4151(
            name     = 'Ltc4151_Digital',
            enabled  = False,
            groups   = ['NoConfig'],
            senseRes = 0.02,
            offset   = 0x3400 if boardType == 'Bicep' else 0x3000))

        self.add(surf.devices.linear.Ltc4151(
            name     = 'Ltc4151_Analog',
            enabled  = False,
            groups   = ['NoConfig'],
            senseRes = 0.02,
            offset   = 0x3000 if boardType == 'Bicep' else 0x3400))

        # Amp Powerdown at 0x4000

        if boardType == 'Bicep':
            if pacShunts is None:
                # ML-261-704-03-C00 BOM items 97 and 115, in ohms.
                # The schematic summary table differs for R197A/B/E.
                pacShunts = (
                    (0.025, 0.025, 0.025, 0.025),  # U26: R197A/B/C, R187
                    (0.025, 0.025, 0.025, 0.050),  # U28: R197D/E/F, R237
                )
            elif len(pacShunts) != 2:
                raise ValueError('pacShunts must contain four resistances for each of U26 and U28')

            self.add(surf.devices.microchip.Pac1954(
                name           = 'Pac1954_U26',
                offset         = 0x3800,
                channelNames   = ['1.0VD', '1.8VD', '3.3VD', 'AUX_3.3V'],
                shuntResistors = pacShunts[0]))

            self.add(surf.devices.microchip.Pac1954(
                name           = 'Pac1954_U28',
                offset         = 0x3C00,
                channelNames   = ['3.5VA', '2.0VA', '5.3VA', 'NegativeConverterInput'],
                shuntResistors = pacShunts[1]))

            self.add(surf.devices.ti.Tmp451(offset=0x100000))
        elif boardType == 'Rev1':
            self.add(surf.devices.nxp.Sa56004x(
                enabled=False, groups=['NoConfig'], offset=0x100000))

#         self.add(surf.devices.microchip.Axi24LC64FT(
#             enabled = False,
#             groups = ['NoConfig'],
#             offset = 0x100000))

        self.add(surf.devices.transceivers.Sfp(
            name = 'SFP0',
            enabled = False,
            offset = 0x5000))

        self.add(surf.devices.transceivers.Sfp(
            name = 'SFP1',
            enabled = False,
            offset = 0x6000))
        

        self.add(warm_tdm.BoardTemp(
            name = 'BoardTemp',
            boardType = boardType,
            xadc = self.Xadc,
            local_therm_channels = local_therm_channels,
            fe_therm_channels = fe_therm_channels,
            sa56004x = None if boardType == 'Bicep' else self.Sa56004x,
            tmp451 = self.Tmp451 if boardType == 'Bicep' else None,
            localThermistorCalibration = localThermistorCalibration,
            feThermistorCalibration = feThermistorCalibration))

        if boardType == 'Bicep':
            self.add(warm_tdm.BoardMonitor(
                xadc=self.Xadc,
                boardTemp=self.BoardTemp,
                tmp451=self.Tmp451,
                pac1954=(self.Pac1954_U26, self.Pac1954_U28)))

            @self.command()
            def ReadMonitors():
                """Refresh both rail monitors and read paired temperature bytes."""
                return dict(
                    U26=self.Pac1954_U26.ReadMeasurements(),
                    U28=self.Pac1954_U28.ReadMeasurements(),
                    temperature=self.Tmp451.ReadTemperatures())
