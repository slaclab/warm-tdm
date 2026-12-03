#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr

import surf
import surf.devices.analog_devices

import numpy as np

import warm_tdm



class Rev1ColumnAwaXeBoard(pr.Device):
    def __init__(self,
                 frontEndClass,
#                 loading={},
                 rows=256,
                 ethPresent=True,
                 **kwargs):
        super().__init__(**kwargs)

        self.add(frontEndClass(
            name='AnalogFrontEnd'))

        self.add(warm_tdm.WarmTdmCore(
            name = 'WarmTdmCore',
            boardType = 'Rev1',
            offset = 0x00000000,
            expand = True,
            ethPresent = ethPresent))

        self.add(warm_tdm.DataPath(
            offset = 0xC1000000,
            expand = True,
            timingTx = self.WarmTdmCore.Timing.TimingTx,
            rows=rows,
            frontEnd=self.AnalogFrontEnd))

        # AwaXe ASIC takes over channels 0 and 1
        self.add(warm_tdm.AwaXeI2c(
            name = 'AwaXe',
            offset = 0xC8000000))

        self.add(warm_tdm.Ad5679R(
            name = 'SaBiasDac',
            hidden = False,
            offset = 0xC0800400))

        self.add(warm_tdm.Ad5679R(
            name = 'SaOffsetDac',
            hidden = False,
            offset = 0xC0800800))

        self.add(warm_tdm.SaBiasOffsetAwaXe(
            name = 'SaBiasOffset',
            awaXe = self.AwaXe,
            saBiasDac = self.SaBiasDac,
            saOffsetDac = self.SaOffsetDac,
            frontEnd = self.AnalogFrontEnd))

        self.add(warm_tdm.Ad5679R(
            name = 'TesBiasDac',
            hidden = False,
            offset = 0xC0800000))

        self.add(warm_tdm.TesBiasAwaXe(
            name = 'TesBias',
            offset = 0xC0900100,
            enabled = False,
            awaXe = self.AwaXe,
            dac = self.TesBiasDac,
            frontEnd = self.AnalogFrontEnd))

        # SAFb and SQ1Bias get swapped on schematic.
        self.add(warm_tdm.FastDacDriver(
            name = 'SAFb',
            offset = 0xC0600000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows,
        ))

        self.add(warm_tdm.FastDacDriver(
            name = 'SQ1Bias',
            offset = 0xC0400000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows,
        ))

        self.add(warm_tdm.FastDacDriver(
            name = 'SQ1Fb',
            offset =0xC0500000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows,
        ))

        self.add(warm_tdm.GroupLinkVariable(
            name = 'SaFbForceCurrent',
            dependencies = list(self.SAFb.OverrideCurrent.values())))

        self.add(warm_tdm.GroupLinkVariable(
            name = 'Sq1BiasForceCurrent',
            dependencies = [self.AwaXe.Ch0Dac300C, self.AwaXe.Ch1Dac300C] +
            list(self.SQ1Bias.OverrideCurrent.values())[2:8]))

        self.add(warm_tdm.GroupLinkVariable(
            name = 'Sq1FbForceCurrent',
            dependencies = list(self.SQ1Fb.OverrideCurrent.values())))


        self.add(surf.devices.analog_devices.Ad9681Config(
            enabled = True,
            offset = 0xC0200000))

        #########################################
        # Compute SA Out based on amplifier config
        #########################################
        self.add(pr.LinkVariable(
            name = 'SaOutAdc',
            description = 'SA Signal voltage as measured at ADC, after amplification',
            variable = self.DataPath.WaveformCapture.AdcAverage,
            units = 'V',
            mode = 'RO',
            disp = '{:0.03f}'))

        cols = list(range(8))

        def _saOutGet(*, read=True, index=-1):
            with self.root.updateGroup():
                adcs = self.SaOutAdc.get(read=read, index=index)
                offsetsP = self.SaBiasOffset.OffsetVoltagePArray.get(read=read, index=index)
                offsetsN = self.SaBiasOffset.OffsetVoltageNArray.get(read=read, index=index)
                if index == -1:
                    ret = np.array([self.AnalogFrontEnd.Channel[i].SAAmp.ampVin(adcs[i], offsetsP[i], offsetsN[i]) * 1e3 for i in range(8)])
                    return ret
                else:
                    ret = self.AnalogFrontEnd.Channel[index].SAAmp.ampVin(adcs, offsetsP, offsetsN) * 1e3
                    return ret

        def _saOutNormGet(*, read=True, index=-1):
            with self.root.updateGroup():
                adcs = self.SaOutAdc.get(read=read, index=index)
                offset = 0.0
                if index == -1:
                    ret = np.array([self.AnalogFrontEnd.Channel[i].SAAmp.ampVin(adcs[i], offset) * 1e3 for i in range(8)])
                    return ret
                else:
                    ret = self.AnalogFrontEnd.Channel[index].SAAmp.ampVin(adcs, offset) * 1e3
                    return ret


        self.add(pr.LinkVariable(
            name = 'SaOut',
            description = 'Calculated SA Signal value given ADC voltage, Amplifier model and Offset value',
            dependencies = [self.SaOutAdc, *[x for x in self.SaBiasOffset.OffsetVoltage.values()]],
            units = 'mV',
            disp = '{:0.03f}',
            linkedGet = _saOutGet))

        self.add(pr.LinkVariable(
            name = 'SaOutNorm',
            description = 'Calculated SA Signal value given ADC voltage with offset=0',
            dependencies = [self.SaOutAdc],
            units = 'mV',
            disp = '{:0.03f}',
            linkedGet = _saOutNormGet))


        @self.command()
        def AllFastDacs(arg):
            # Broadcast a raw DAC code to every SAFb/SQ1Fb/SQ1Bias override
            # channel. Stage all writes (write=False) inside one updateGroup(),
            # then flush each driver once, so this is a handful of batched
            # transactions instead of 24 individual write+publish cycles.
            # (The nodes are OverrideRaw[*], not a nonexistent 'Override'.)
            with self.root.updateGroup():
                for drv in (self.SAFb, self.SQ1Fb, self.SQ1Bias):
                    for v in drv.OverrideRaw.values():
                        v.set(value=arg, write=False)
                for drv in (self.SAFb, self.SQ1Fb, self.SQ1Bias):
                    drv.writeAndVerifyBlocks()


        @self.command()
        def ZeroFastDacs():
            # Drive every fast-DAC output (SAFb/SQ1Fb/SQ1Bias) to zero current.
            # 0x2000 is offset-binary midscale, which the bipolar output amps
            # translate to 0 uA into the SQUIDs.  Provides a software re-arm for
            # the startup zeroing in case the one-shot firmware init landed
            # before the analog rails settled (the board has no rail PGOOD).
            self.AllFastDacs(0x2000)

        @self.command()
        def InitDacAdc():
            self.Ad9681Config.enable.set(True)
            self.Ad9681Config.ReadDevice()
            self.Ad9681Config.InternalPdwnMode.setDisp('Full Power Down')
            self.Ad9681Config.InternalPdwnMode.setDisp('Chip Run')
            self.Ad9681Config.InternalPdwnMode.setDisp('Digital Reset')
            self.Ad9681Config.InternalPdwnMode.setDisp('Chip Run')

            self.DataPath.Ad9681Readout.Relock()
            self.DataPath.Ad9681Readout.LostLockCountReset()

            self.SaBiasDac.ZeroVoltages()
            self.TesBiasDac.ZeroVoltages()

    def initialize(self):
        self.InitDacAdc()
