import json

import pyrogue
import pyrogue.utilities.fileio
import pyrogue.interfaces.stream
import warm_tdm
import warm_tdm_api


class GroupRoot(pyrogue.Root):
    def __init__(self, colBoardClass, colFeClass, rowBoardClass, rowFeClass, numRowSelects, numChipSelects, groupConfig, simulation=False, emulate=False, useFloatPid=False, simPgpRing=False, simEndpoints=None, simulationSession=None, **kwargs):
        """
        Root class container for Warm-TDM Groups.
        Parameters
        ----------
        groupConfig : warm_tdm_api.GroupConfig
            Group configuration
        emulate: bool
           Flag to determine if emulation mode should be used
        """

        if simulation:
            kwargs['pollEn'] = False
            kwargs['timeout'] = 1000

        super().__init__(description = "Top level Rogue Root for the WarmTDM System."
                                       "Each Root will support one or more WarmTDM 'Groups'."
                                       "This interface supports configuration load and save as well as the top level reset control.",
                         **kwargs)

        # Remembered for start(): SaTune debug logging is enabled post-attach.
        self._simMode = simulation
        self.simulationSession = simulationSession
        if simulationSession is not None:
            self.add(pyrogue.LocalVariable(
                name = 'SimulationBuildDigest',
                value = simulationSession.manifest['buildDigest'],
                mode = 'RO',
                groups = ['NoConfig']))

            self.add(pyrogue.LocalVariable(
                name = 'SimulationManifest',
                value = json.dumps(simulationSession.manifest, sort_keys=True),
                mode = 'RO',
                groups = ['NoConfig']))

        self.zmqServer = pyrogue.interfaces.ZmqServer(root=self, addr='127.0.0.1', port=0)
        self.addInterface(self.zmqServer)
        

        self.LoadConfig.addToGroup('DocApi')
        self.SaveConfig.addToGroup('DocApi')
        self.GetYamlConfig.addToGroup('DocApi')
        self.SetYamlConfig.addToGroup('DocApi')
        self.HardReset.addToGroup('DocApi')
        self.CountReset.addToGroup('DocApi')
        self.Initialize.addToGroup('DocApi')

        configStream = pyrogue.interfaces.stream.Variable(
            root = self)

        # Add the data writer. warm_tdm.DataWriter is a StreamWriter that knows
        # the warm-tdm file-channel layout (readoutChannel/pidDebugChannel/
        # waveformChannel); the tree config/status YAML goes on the reserved
        # config channel.
        self.add(warm_tdm.DataWriter(
            name='DataWriter',
            configStream = {warm_tdm.DataWriter.CONFIG_CHANNEL: configStream},
            groups=['DocApi', 'NoConfig']))
        
        #self >> self.DataWriter.getChannel(100)
        self.DataWriter.ReadDevice.addToGroup('NoDoc')
        self.DataWriter.WriteDevice.addToGroup('NoDoc')
        self.DataWriter.BufferSize.addToGroup('NoDoc')
        self.DataWriter.MaxFileSize.addToGroup('NoDoc')
        self.DataWriter.CurrentSize.addToGroup('NoDoc')

        self.add(warm_tdm_api.Group(
            colBoardClass=colBoardClass,
            colFeClass=colFeClass,
            rowBoardClass=rowBoardClass,
            rowFeClass=rowFeClass,
            groupConfig=groupConfig,
            groupId=0,
            num_row_selects=numRowSelects,
            num_chip_selects=numChipSelects,
            useFloatPid=useFloatPid,
            expand=True,
            dataWriter=self.DataWriter,
            simulation=simulation,
            emulate=emulate,
            simPgpRing=simPgpRing,
            simEndpoints=simEndpoints))

    def start(self, *args, **kwargs):
        """Start the tree, then (in simulation) enable SaTune debug logging.

        This must run after start(): a node's logger is only rebuilt with its
        full tree path in _rootAttached (during start), so lowering the level
        earlier would target the pre-attach logger name and have no effect.

        The tuning helpers log via the Group node's logger (group._log, where
        group == process.parent), so the Group logger is the one that must be
        lowered; SaTuneProcess is also set for its own messages. Doing this in
        GroupRoot.start() covers every --sim entry point (server, GUI, Jupyter,
        callSubroutines) that starts the tree.
        """
        if self.simulationSession is not None:
            self.simulationSession.verify()
        super().start(*args, **kwargs)

        if self._simMode:
            for node in (self.find(typ=warm_tdm_api.Group) +
                         self.find(typ=warm_tdm_api.SaTuneProcess)):
                node.setLogLevel('DEBUG', includeRogue=False)


    def stop(self):
        try:
            if self.running:
                super().stop()
        finally:
            if self.simulationSession is not None:
                self.simulationSession.close()
