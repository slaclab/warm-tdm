#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import math

import pyrogue as pr


class BoardTemp(pr.Device):
    """Board sensors plus six local and two front-end thermistor channels."""

    def __init__(self,
                 xadc,
                 local_therm_channels,
                 fe_therm_channels,
                 sa56004x                   = None,
                 *,
                 boardType                  = 'Rev1',
                 tmp451                     = None,
                 localThermistorCalibration = None,
                 feThermistorCalibration    = None,
                 **kwargs):
        super().__init__(**kwargs)

        self.xadc = xadc
        self.sa56004x = sa56004x
        self.tmp451 = tmp451
        self._boardType = boardType

        if boardType == 'Bicep':
            if tmp451 is None or sa56004x is not None:
                raise ValueError('Bicep BoardTemp requires TMP451 only')
            localThermistorCalibration = self._validate_thermistor_calibration(localThermistorCalibration)
            feThermistorCalibration = self._validate_thermistor_calibration(feThermistorCalibration)
        elif sa56004x is None or tmp451 is not None:
            raise ValueError('Rev1 BoardTemp requires SA56004 only')

        if len(local_therm_channels) != 6 or len(fe_therm_channels) != 2:
            raise ValueError('BoardTemp requires six local and two front-end thermistor channels')

        # Keep physical connector indices separate from XADC channel numbers.
        local0 = xadc.Aux[local_therm_channels[0]]
        local1 = xadc.Aux[local_therm_channels[1]]
        local2 = xadc.Aux[local_therm_channels[2]]
        local3 = xadc.Aux[local_therm_channels[3]]
        local4 = xadc.Aux[local_therm_channels[4]]
        local5 = xadc.Aux[local_therm_channels[5]]
        fe0    = xadc.Aux[fe_therm_channels[0]]
        fe1    = xadc.Aux[fe_therm_channels[1]]

        self.add(pr.LinkVariable(
            name         = 'FpgaTempXadc',
            mode         = 'RO',
            variable     = xadc.Temperature,
        ))

        if boardType == 'Bicep':
            self.add(pr.LinkVariable(
                name         = 'FpgaTempTmp451',
                mode         = 'RO',
                variable     = tmp451.RemoteTemperature,
            ))

            self.add(pr.LinkVariable(
                name         = 'BoardTempTmp451',
                mode         = 'RO',
                variable     = tmp451.LocalTemperature,
            ))

            # Voltages remain available without thermistor calibration.

            self.add(pr.LinkVariable(
                name         = 'LocalThermistorVoltage0',
                mode         = 'RO',
                units        = 'V',
                variable     = local0,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistorVoltage1',
                mode         = 'RO',
                units        = 'V',
                variable     = local1,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistorVoltage2',
                mode         = 'RO',
                units        = 'V',
                variable     = local2,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistorVoltage3',
                mode         = 'RO',
                units        = 'V',
                variable     = local3,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistorVoltage4',
                mode         = 'RO',
                units        = 'V',
                variable     = local4,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistorVoltage5',
                mode         = 'RO',
                units        = 'V',
                variable     = local5,
            ))

            self.add(pr.LinkVariable(
                name         = 'FeThermistorVoltage0',
                mode         = 'RO',
                units        = 'V',
                variable     = fe0,
            ))

            self.add(pr.LinkVariable(
                name         = 'FeThermistorVoltage1',
                mode         = 'RO',
                units        = 'V',
                variable     = fe1,
            ))

            if localThermistorCalibration is not None:
                self.add(pr.LinkVariable(
                    name         = 'LocalThermistor0',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [local0],
                    linkedGet    = self._thermistor_getter(local0, localThermistorCalibration),
                ))

                self.add(pr.LinkVariable(
                    name         = 'LocalThermistor1',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [local1],
                    linkedGet    = self._thermistor_getter(local1, localThermistorCalibration),
                ))

                self.add(pr.LinkVariable(
                    name         = 'LocalThermistor2',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [local2],
                    linkedGet    = self._thermistor_getter(local2, localThermistorCalibration),
                ))

                self.add(pr.LinkVariable(
                    name         = 'LocalThermistor3',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [local3],
                    linkedGet    = self._thermistor_getter(local3, localThermistorCalibration),
                ))

                self.add(pr.LinkVariable(
                    name         = 'LocalThermistor4',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [local4],
                    linkedGet    = self._thermistor_getter(local4, localThermistorCalibration),
                ))

                self.add(pr.LinkVariable(
                    name         = 'LocalThermistor5',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [local5],
                    linkedGet    = self._thermistor_getter(local5, localThermistorCalibration),
                ))

            if feThermistorCalibration is not None:
                self.add(pr.LinkVariable(
                    name         = 'FeThermistor0',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [fe0],
                    linkedGet    = self._thermistor_getter(fe0, feThermistorCalibration),
                ))

                self.add(pr.LinkVariable(
                    name         = 'FeThermistor1',
                    mode         = 'RO',
                    units        = 'degC',
                    dependencies = [fe1],
                    linkedGet    = self._thermistor_getter(fe1, feThermistorCalibration),
                ))

        elif boardType == 'Rev1':
            self.add(pr.LinkVariable(
                name         = 'FpgaTempSa56004',
                mode         = 'RO',
                variable     = sa56004x.RemoteTemperature,
            ))

            self.add(pr.LinkVariable(
                name         = 'BoardTempSa56004',
                mode         = 'RO',
                variable     = sa56004x.LocalTemperature,
            ))

            # Preserve the existing board-specific conversion constants.

            self.add(pr.LinkVariable(
                name         = 'LocalThermistor0',
                dependencies = [local0],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_local_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistor1',
                dependencies = [local1],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_local_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistor2',
                dependencies = [local2],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_local_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistor3',
                dependencies = [local3],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_local_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistor4',
                dependencies = [local4],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_local_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'LocalThermistor5',
                dependencies = [local5],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_local_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'FeThermistor0',
                dependencies = [fe0],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_fe_thermistor,
            ))

            self.add(pr.LinkVariable(
                name         = 'FeThermistor1',
                dependencies = [fe1],
                units        = 'degC',
                disp         = '{:0.3f}',
                linkedGet    = self._get_legacy_fe_thermistor,
            ))

    @staticmethod
    def _validate_thermistor_calibration(calibration):
        """Validate and copy the divider and thermistor constants for one group."""
        if calibration is None:
            return None
        calibration = dict(calibration)
        for key in ('excitation', 'seriesResistance', 'nominalResistance', 'beta'):
            value = calibration[key]
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f'{key} must be finite and positive')
        return calibration

    @staticmethod
    def _get_legacy_local_thermistor(read, var):
        voltage = var.dependencies[0].get(read=read)
        if voltage == 0.0:
            return -273.15
        current = (1.0 - voltage) / 10000
        resistance = voltage / current
        tempKelvin = 3750 / math.log(resistance / 0.03448533)
        return tempKelvin - 273.15

    @staticmethod
    def _get_legacy_fe_thermistor(read, var):
        voltage = var.dependencies[0].get(read=read)
        if voltage == 0.0:
            return -273.15
        current = (5.0 - voltage) / 56000
        resistance = voltage / current
        tempKelvin = 3750 / math.log(resistance / 0.03448533)
        return tempKelvin - 273.15

    @staticmethod
    def _thermistor_getter(node, calibration):
        def get(read):
            voltage = node.get(read=read)
            excitation = calibration['excitation']
            if not 0 < voltage < excitation:
                return float('nan')
            resistance = calibration['seriesResistance'] * voltage / (excitation-voltage)
            inverseTemperature = (1 / 298.15 + math.log(
                resistance / calibration['nominalResistance']) / calibration['beta'])
            return 1 / inverseTemperature - 273.15 if inverseTemperature > 0 else float('nan')
        return get

    def readAndCheckBlocks(self, recurse=True, variable=None, checkEach=False):
        self.xadc.readAndCheckBlocks(recurse, variable, checkEach)
        if self._boardType == 'Bicep':
            self.tmp451.ReadTemperatures()
        elif self._boardType == 'Rev1':
            self.sa56004x.readAndCheckBlocks(recurse, variable, checkEach)
