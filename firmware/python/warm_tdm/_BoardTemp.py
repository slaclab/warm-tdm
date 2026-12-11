#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import math

import pyrogue as pr


# Nominal BICEP divider values: FPGA PDF p43; column PDF p8 / row PDF p73.
# Thermistors provisionally use the legacy board's 10 kohm, Beta=3750 K model.
# V3_3VAD is treated as nominally 3.3 V; fitted parts/excitation may be overridden.
_BICEP_LOCAL_THERMISTOR_CALIBRATION = dict(
    excitation=1.0, seriesResistance=10000.0, nominalResistance=10000.0, beta=3750.0)
_BICEP_FE_THERMISTOR_CALIBRATION = dict(
    excitation=3.3, seriesResistance=56200.0, nominalResistance=10000.0, beta=3750.0)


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
            if localThermistorCalibration is None:
                localThermistorCalibration = _BICEP_LOCAL_THERMISTOR_CALIBRATION
            if feThermistorCalibration is None:
                feThermistorCalibration = _BICEP_FE_THERMISTOR_CALIBRATION
            localThermistorCalibration = self._validate_thermistor_calibration(localThermistorCalibration)
            feThermistorCalibration = self._validate_thermistor_calibration(feThermistorCalibration)
        elif sa56004x is None or tmp451 is not None:
            raise ValueError('Rev1 BoardTemp requires SA56004 only')

        if len(local_therm_channels) != 6 or len(fe_therm_channels) != 2:
            raise ValueError('BoardTemp requires six local and two front-end thermistor channels')

        # Keep physical connector indices separate from XADC channel numbers.
        local = [xadc.Aux[channel] for channel in local_therm_channels]
        fe = [xadc.Aux[channel] for channel in fe_therm_channels]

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

            # Keep the measured voltages available alongside temperatures.
            for prefix, nodes in (('Local', local), ('Fe', fe)):
                for index, node in enumerate(nodes):
                    self.add(pr.LinkVariable(
                        name     = f'{prefix}ThermistorVoltage{index}',
                        mode     = 'RO',
                        units    = 'V',
                        variable = node,
                    ))

            for prefix, nodes, calibration in (
                ('Local', local, localThermistorCalibration),
                ('Fe', fe, feThermistorCalibration),
            ):
                for index, node in enumerate(nodes):
                    self.add(pr.LinkVariable(
                        name         = f'{prefix}Thermistor{index}',
                        description  = (
                            f'Thermistor temperature using {calibration["excitation"]:g} V excitation, '
                            f'{calibration["seriesResistance"]:g} ohm pullup, '
                            f'{calibration["nominalResistance"]:g} ohm at 25 degC and '
                            f'Beta {calibration["beta"]:g} K.'),
                        mode         = 'RO',
                        units        = 'degC',
                        disp         = '{:0.3f}',
                        dependencies = [node],
                        linkedGet    = self._thermistor_getter(node, calibration),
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
            for prefix, nodes, getter in (
                ('Local', local, self._get_legacy_local_thermistor),
                ('Fe', fe, self._get_legacy_fe_thermistor),
            ):
                for index, node in enumerate(nodes):
                    self.add(pr.LinkVariable(
                        name         = f'{prefix}Thermistor{index}',
                        dependencies = [node],
                        units        = 'degC',
                        disp         = '{:0.3f}',
                        linkedGet    = getter,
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
