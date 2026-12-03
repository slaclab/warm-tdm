import pyrogue as pr
import warm_tdm

class FrontEndDevice(pr.Device):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.add(pr.LocalVariable(
            name = 'Type',
            mode = 'RO',
            value = self.__class__.__name__))


class Rev1ColumnFebChannel(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.add(warm_tdm.FEAmplifier4(
            name = 'SAAmp'))

        self.add(warm_tdm.FastDacAmplifierDiff(
            name = 'SAFbAmp',
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 3.48e3
            }
        ))

        self.add(warm_tdm.FastDacAmplifierDiff(
            name = 'SQ1BiasAmp',
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 15.4e3
            }
        ))

        self.add(warm_tdm.FastDacAmplifierDiff(
            name = 'SQ1FbAmp',
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 7.68e3
            }
        ))

        self.add(warm_tdm.TesBiasAmpC00(
            name = 'TesBiasAmp',
            defaults = {
                'Invert': True}))

class Rev1ColumnAwaXeFebChannel(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.add(warm_tdm.AwaXeLna(
            name = 'SAAmp'))

        self.add(warm_tdm.FastDacAmplifierDiff(
            name = 'SAFbAmp',
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 3.48e3
            }
        ))

        self.add(warm_tdm.FastDacAmplifierDiff(
            name = 'SQ1BiasAmp',
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 4.99e3
            }
        ))

        self.add(warm_tdm.FastDacAmplifierDiff(
            name = 'SQ1FbAmp',
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 1.0e3
            }
        ))

        self.add(warm_tdm.TesBiasAmpC00(
            name = 'TesBiasAmp',
            defaults = {
                'Invert': True}))

class Rev1ColumnFeb(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        for i in range(8):
            self.add(warm_tdm.Rev1ColumnFebChannel(
                name = f'Channel[{i}]'))

class Rev1ColumnLnTesFeb(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        for i in range(8):
            self.add(warm_tdm.Rev1ColumnFebChannel(
                name = f'Channel[{i}]'))


class Rev1ColumnAwaXeFeb(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        for i in range(2):
            self.add(warm_tdm.Rev1ColumnAwaXeFebChannel(
                name = f'Channel[{i}]'))

        for i in range(2,8):
            self.add(warm_tdm.Rev1ColumnFebChannel(
                name = f'Channel[{i}]'))


class Rev1RowFeb(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        for i in range(32):
            self.add(warm_tdm.FastDacAmplifierDiff(
                name = f'Amp[{i}]',
                guiGroup = 'Amp_',
                hidden = False,
                defaults = {
                    'Invert': False,
                    'InputR': 100.0,
                    'FbR': 402.0,
                    'ShuntR': 1.000e3
                }))
