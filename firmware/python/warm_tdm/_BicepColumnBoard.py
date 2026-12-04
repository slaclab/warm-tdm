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

class BicepColumnBoard(pr.Device):
    def __init__(self,
                 frontEndClass=None,
                 rows=128,
                 useFloatPid=False,
                 ethPresent=True,
                 pacShunts=None,
                 localThermistorCalibration=None,
                 feThermistorCalibration=None,
                 **kwargs):
        super().__init__(**kwargs)

        if frontEndClass is None:
            frontEndClass = warm_tdm.BicepColumnFeb
        self.frontEndClass = frontEndClass

        self.add(frontEndClass(
            name = 'AnalogFrontEnd'))

        self.add(warm_tdm.WarmTdmCore(
            name = 'WarmTdmCore',
            boardType = 'Bicep',
            pacShunts = pacShunts,
            localThermistorCalibration = localThermistorCalibration,
            feThermistorCalibration = feThermistorCalibration,
            offset = 0x00000000,
            expand = True,
            ethPresent = ethPresent))

        # ADC SPI config; created before DataPath so the readout alignment
        # process (added below) can reference both it and the readout.
        self.add(surf.devices.analog_devices.Ad9681Config(
            enabled = True,
            offset = 0xC0200000))

        self.add(warm_tdm.DataPath(
            offset = 0xC1000000,
            expand = True,
            timingTx = self.WarmTdmCore.Timing.TimingTx,
            rows = rows,
            frontEnd = self.AnalogFrontEnd,
            useFloatPid = useFloatPid))

        # Software-driven FCO and per-lane IDELAY alignment. Drives the AD9681
        # test-pattern output via the SPI config while scanning input delays on
        # the AdcDdr readout, then applies the selected taps.
        self.add(surf.devices.analog_devices.Ad9681ReadoutCalibration(
            name = 'Ad9681Alignment',
            config = self.Ad9681Config,
            readout = self.DataPath.Ad9681Readout))

        # COL pp99-101: two chips, with contiguous groups of eight channels.
        self.add(warm_tdm.Ad5679R(
            name = 'Sq1BiasDac',
            offset = 0xC0800000,
            description = 'SYNC0: slow SQ1 bias P0..7 on DAC0..7, N0..7 on DAC8..15'))

        self.add(warm_tdm.Ad5679R(
            name = 'SaBiasOffsetDac',
            offset = 0xC0800400,
            description = 'SYNC1: SA bias0..7 on DAC0..7, offset0..7 on DAC8..15'))

        self.add(warm_tdm.BicepSaBiasOffset(
            name = 'SaBiasOffset',
            dac = self.SaBiasOffsetDac,
            frontEnd = self.AnalogFrontEnd))

        self.add(warm_tdm.BicepSlowSq1Bias(
            name = 'SlowSq1Bias',
            dac = self.Sq1BiasDac))

        self.add(warm_tdm.BicepTesBias(
            name = 'TesBias',
            offset = 0xC0900000,
            frontEnd = self.AnalogFrontEnd))

        self.add(warm_tdm.FastDacDriver(
            name = 'SAFb',
            offset = 0xC0600000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows))

        self.add(warm_tdm.FastDacDriver(
            name = 'SQ1Bias',
            offset = 0xC0400000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows))

        self.add(warm_tdm.FastDacDriver(
            name = 'SQ1Fb',
            offset = 0xC0500000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows))

        self.add(warm_tdm.GroupLinkVariable(
            name = 'SaFbForceCurrent',
            disp = '{:0.03f}',
            dependencies = list(self.SAFb.OverrideCurrent.values())))

        self.add(warm_tdm.GroupLinkVariable(
            name = 'Sq1BiasForceCurrent',
            disp = '{:0.03f}',
            dependencies = list(self.SQ1Bias.OverrideCurrent.values())))

        self.add(warm_tdm.GroupLinkVariable(
            name = 'Sq1FbForceCurrent',
            disp = '{:0.03f}',
            dependencies = list(self.SQ1Fb.OverrideCurrent.values())))

        # Convert ADC voltage to the SA input using the fitted front-end model.
        self.add(pr.LinkVariable(
            name = 'SaOutAdc',
            description = 'SA Signal voltage as measured at ADC, after amplification',
            variable = self.DataPath.WaveformCapture.AdcAverage,
            units = 'V',
            mode = 'RO',
            disp = '{:0.03f}'))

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
            # Stage all channels, then flush each driver once.
            with self.root.updateGroup():
                for drv in (self.SAFb, self.SQ1Fb, self.SQ1Bias):
                    for v in drv.OverrideRaw.values():
                        v.set(value=arg, write=False)
                for drv in (self.SAFb, self.SQ1Fb, self.SQ1Bias):
                    drv.writeAndVerifyBlocks()

        @self.command()
        def ZeroFastDacs():
            # Midscale, matching the rail-qualified RTL initialization.
            self.AllFastDacs(0x2000)

        @self.command()
        def InitDacAdc():
            # DAC reset/reference/zeroing belongs to rail-qualified RTL startup.
            # Explicit ADC setup only; constructing/initializing this tree does
            # not request analog power or enable outputs.
            self.Ad9681Config.enable.set(True)
            self.Ad9681Config.ReadDevice()
            self.Ad9681Config.InternalPdwnMode.setDisp('Full Power Down')
            self.Ad9681Config.InternalPdwnMode.setDisp('Chip Run')
            self.Ad9681Config.InternalPdwnMode.setDisp('Digital Reset')
            self.Ad9681Config.InternalPdwnMode.setDisp('Chip Run')

            # AdcDdrCore powers up with the PHY held in reset (CaptureReset=1).
            # Release it so the deserializers/lock FSM run before relocking.
            self.DataPath.Ad9681Readout.CaptureReset.set(False)
            self.DataPath.Ad9681Readout.Relock()
            self.DataPath.Ad9681Readout.ClearCounters()

            # Full FCO/data-lane IDELAY calibration. On success the process
            # retains and applies the selected taps; on failure it restores the
            # firmware seed delays. Run it synchronously (rather than via the
            # Process.Start() background thread) so init blocks on the result.
            # Warn but continue so bring-up finishes even if alignment is marginal.
            align = self.Ad9681Alignment
            align.Operation.setDisp('Full calibration')
            # Qualify centered taps with the deep hardware pattern tester (and
            # PN23) rather than snapshot-only checks.
            align.UsePatternTester.set(True)
            # _runCalibration is invoked directly (rather than via Start()) so
            # init blocks on the result. The Process.Start() path is what would
            # normally set _runEn=True, so set it here too; otherwise the first
            # cooperative _checkRun() aborts the scan with Outcome=STOPPED before
            # any tap is tested.
            try:
                align._runEn = True
                align._runCalibration(dev=align)
            except Exception as e:
                self._log.warning(
                    f'Ad9681 alignment did not pass: '
                    f'Outcome={align.Outcome.getDisp()}, '
                    f'Message={align.Message.get()} ({e})')
            finally:
                align._runEn = False
