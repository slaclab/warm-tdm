
##############################################################################
## This file is part of 'warm-tdm'. It is subject to the license terms in the
## LICENSE.txt file found in the top-level directory of this distribution and
## at https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
## No part may be copied, modified, propagated, or distributed except according
## to the terms contained in the LICENSE.txt file.
##############################################################################
import rogue
import pyrogue
import pyrogue.interfaces.simulation
import pyrogue.protocols
import pyrogue.utilities.fileio

import warm_tdm

SIM_SRP_PORT = 10000
SIM_DATA_PORT = 20000

SRP_PORT = 8192
DATA_PORT = 8193

class DataDebug(rogue.interfaces.stream.Slave):

    def _acceptFrame(self, frame):
        arr = frame.getNumpy()

        dr = warm_tdm.DataReadout.from_numpy(arr)
        
        print(f'Got frame with {len(arr)} bytes')

        print(dr)
#         words = arr[:-5].reshape(-1, 5)
#         readoutCount = int.from_bytes( words[0:2, 0:4], byteorder='little', signed=False)
#         rowSeqCount = int.from_bytes(words[2:4, 0:4], byteorder='little', signed=False)
#         runTime = int.from_bytes(words[4:6, 0:4], byteorder='little', signed=False)
#         samples = words[6:]

#         print(f'{readoutCount=}')
#         print(f'{rowSeqCount=}')
#         print(f'{runTime=}')        
#         for s in samples:
#             value = int.from_bytes(s[0:3], byteorder='little', signed=True)
#             print(f'col {s[4]}, row {s[3]}, value 0x{value:x}')
        

class HardwareGroup(pyrogue.Device):


    def __init__(
            self,
            groupId,
            colBoardClass,
            colFeClass,
            rowBoardClass,
            rowFeClass,
            dataWriter,
            simulation=False,
            emulate=False,
            host='192.168.3.11',
            colBoards=1,
            rowBoards=1,
            num_row_selects=32,
            num_chip_selects=0,
            useFloatPid=False,
            rowAddrBits=7,
            maxRows=128,
            simPgpRing=False,
            simEndpoints=None,
            **kwargs):

        super().__init__(**kwargs)

        # Two distinct quantities, deliberately not conflated:
        #   rowAddrBits -> the deployed RTL generic ROW_ADDR_BITS_G (3..8). The
        #     firmware row RAMs are 2**rowAddrBits deep. A property of the bitfile.
        #   maxRows     -> how many of those row slots the software maps into
        #     Rogue variables (AdcDsp per-row state, RowDacDriver.RowMap). A
        #     software choice, bounded above by the hardware depth.
        rowAddrDepth = 2 ** rowAddrBits
        if not 1 <= maxRows <= rowAddrDepth:
            raise ValueError(
                f'maxRows ({maxRows}) must be between 1 and the hardware row '
                f'depth 2**rowAddrBits = {rowAddrDepth} (rowAddrBits={rowAddrBits}).')
        rows = maxRows

        # Open rUDP connections to the Manager board
        if simulation is False and emulate is False:
            srpUdp = pyrogue.protocols.UdpRssiPack(host=host, port=SRP_PORT, packVer=2, name='SrpRssi', groups=['NoConfig'])
            dataUdp = pyrogue.protocols.UdpRssiPack(host=host, port=DATA_PORT, packVer=2, name='DataRssi', enSsi=True, groups=['NoConfig'], jumbo=True)
            self.add(srpUdp)
            self.add(dataUdp)
            self.addInterface(srpUdp, dataUdp)

        # Simulation SRP socket map. Two modes, chosen by simPgpRing, which MUST
        # match the configured simulator transport (normally supplied by its manifest):
        #   bypass (simPgpRing=False): every board exposes its own direct SRP
        #     TcpServer at 10000 + boardIndex*1000. The historical default.
        #   ring   (simPgpRing=True): only the coordinator exposes a bridge; each
        #     ring address is reached on the coordinator's socket at
        #     SIM_SRP_PORT + ringAddr*2 (matching the DATA-stream convention and
        #     RogueTcpStreamWrap's PORT_NUM + code*2 port layout).
        if simEndpoints is not None and (not simulation or len(simEndpoints) != colBoards+rowBoards):
            raise ValueError('Simulation endpoints must match the simulated board count')
        if simulation and simPgpRing:
            COL_SIM_SRP_PORTS = [SIM_SRP_PORT + (i * 2) for i in range(colBoards)]
            ROW_SIM_SRP_PORTS = [SIM_SRP_PORT + (i * 2) for i in range(colBoards, colBoards+rowBoards)]
        else:
            COL_SIM_SRP_PORTS = [10000 + (i * 1000) for i in range(colBoards)]
            ROW_SIM_SRP_PORTS = [10000 + (i * 1000) for i in range(colBoards, colBoards+rowBoards)]
        if simEndpoints is not None:
            COL_SIM_SRP_PORTS = [e['srp'] for e in simEndpoints[:colBoards]]
            ROW_SIM_SRP_PORTS = [e['srp'] for e in simEndpoints[colBoards:]]


        pidDebuggers = {}
        # Instantiate and link each board in the Group
        for index in range(colBoards):

            if emulate is True:
                srp =  pyrogue.interfaces.simulation.MemEmulate()
                dataStream = rogue.interfaces.stream.Master()

            elif simulation is True:
                srpStream = rogue.interfaces.stream.TcpClient('localhost', COL_SIM_SRP_PORTS[index])
#                srpStream = rogue.interfaces.stream.TcpClient('localhost', SIM_SRP_PORT + (0x00 <<4 | index)*2)
                dataStream = rogue.interfaces.stream.TcpClient('localhost', simEndpoints[index]['data'] if simEndpoints is not None else SIM_DATA_PORT + index*2)
                self.addInterface(srpStream, dataStream)

                
                srp = rogue.protocols.srp.SrpV3()
                srp == srpStream

            else:
                srpStream = srpUdp.application(dest=index)
                dataStream = dataUdp.application(dest=index)
                srp = rogue.protocols.srp.SrpV3()
                srp == srpStream

            # Data streams are packetized and need to be unpacked
            packetizer = rogue.protocols.packetizer.CoreV2(False, False, False);
            fifoA = rogue.interfaces.stream.Fifo(0, 0, False)
            fifoB = rogue.interfaces.stream.Fifo(0, 0, False)            
            unbatcher = rogue.protocols.batcher.SplitterV2()

            dataStream >> fifoA >> unbatcher >> fifoB >> packetizer.transport()

            self.addInterface(unbatcher, packetizer, fifoA, fifoB)

            # Instantiate the board Device tree and link it to the SRP

            # ethPresent must match the RTL's EthCore generate condition
            # (PgpEthCore GEN_ETH_C = RING_ADDR_0_G or (SIMULATION_G and not ring)):
            # the coordinator always, plus EVERY board in the simulation bypass
            # (where EthCore is a lightweight Rogue TCP bridge and each board is
            # reached directly). In ring mode only the coordinator has a bridge.
            self.add(colBoardClass(
                name=f'ColumnBoard[{index}]',
                frontEndClass=colFeClass,
                memBase=srp,
                expand=True,
                rows=rows,
                useFloatPid=useFloatPid,
                ethPresent=(index == 0 or (simulation and not simPgpRing))))

            debugClass = warm_tdm.PidDebuggerFp if useFloatPid else warm_tdm.PidDebugger
            debugArgs = {} if useFloatPid else dict(frontEnd=self.ColumnBoard[index].AnalogFrontEnd)
            pidDebug = [debugClass(name=f'PidDebug[{index * 8 + i}]', hidden=False,
                                   numRows=rows, col=i,
                                   dsp=self.ColumnBoard[index].DataPath.AdcDsp[i],
                                   **debugArgs) for i in range(8)]
            for i, receiver in enumerate(pidDebug):
                self.add(receiver)
                pidDebuggers[index * 8 + i] = receiver
            pidDebugFilters = [warm_tdm.PidDebugFilter(column=i) for i in range(8)]
            saAmps = [self.ColumnBoard[index].AnalogFrontEnd.Channel[x].SAAmp for x in range(8)]
            waveGui = warm_tdm.WaveformCaptureReceiver(hidden=False, captureDev=self.ColumnBoard[index].DataPath.WaveformCapture, amplifiers=saAmps)

            # Link each stream to the DataWriter.
            #
            # File channels are namespaced by board so multiple column boards no
            # longer collide in the .dat file. The DataWriter's named accessors
            # (readoutChannel/pidDebugChannel/waveformChannel) resolve the
            # (board, stream) pair to a channel via warm_tdm.file_channel(); the
            # per-board packetizer apps here are the SEPARATE on-wire TDEST
            # namespace (app index = wire tDest[3:0], already board-demuxed
            # upstream). Board 0 maps to the single-board file layout (PID-debug
            # 1, waveform 8, readout 9).
            if emulate is False:
                # PID-debug: all 8 columns arrive collapsed on packetizer app 1
                # (wire stream 1). Tee to the file on the board's single PID-debug
                # channel, and fan out to the per-column live GUI receivers: one
                # PidDebugFilter per column subscribes to the collapsed stream and
                # passes only its own column's frames (col read from the body)
                # through to its PidDebugger.
                pidFifo = rogue.interfaces.stream.Fifo(0, 0, False)
                packetizer.application(warm_tdm.PID_DEBUG_STREAM) >> pidFifo >> dataWriter.pidDebugChannel(index)
                for i in range(8):
                    packetizer.application(warm_tdm.PID_DEBUG_STREAM) >> pidDebugFilters[i] >> pidDebug[i]
                self.addInterface(pidFifo, *pidDebugFilters, *pidDebug)

                # Waveform (packetizer app 8): drive the live GUI receiver AND
                # fold a copy into the .dat file on the board's waveform channel,
                # so one file holds every stream. The GUI path is unchanged; the
                # file path gets its own FIFO (like readout/PID) so a slow writer
                # cannot back-pressure the GUI.
                packetizer.application(8) >> waveGui
                waveFifo = rogue.interfaces.stream.Fifo(0, 0, False)
                self.addInterface(waveFifo)
                packetizer.application(8) >> waveFifo >> dataWriter.waveformChannel(index)

#                 dataDbg = rogue.interfaces.stream.Slave()
#                 dataDbg.setDebug(1000, f'DataStream_App')

                dataDbg = DataDebug()
                dataDbg.setDebug(100, 'FinalFrame')

                # Readout (packetizer app 9): the operational stream.
                dataFifo = rogue.interfaces.stream.Fifo(0, 0, False)
                self.addInterface(dataFifo)
                packetizer.application(9) >> dataFifo

                dataFifo >> dataWriter.readoutChannel(index)
#                dataFifo >> dataDbg


        if colBoards > 0:
            self.add(warm_tdm.PidLockMonitor(name='PidLockMonitor', debuggers=pidDebuggers,
                                           rows=rows, groups=['NoConfig']))

        for rowIndex, boardIndex in enumerate(range(colBoards, colBoards+rowBoards)):
            # Create streams to each board
            if emulate is True:
                srp = pyrogue.interfaces.simulation.MemEmulate()

            elif simulation is True:
                srpStream = rogue.interfaces.stream.TcpClient('localhost', ROW_SIM_SRP_PORTS[rowIndex])
#                srpStream = rogue.interfaces.stream.TcpClient('localhost', SIM_SRP_PORT + (0x00 <<4 | boardIndex)*2)
                dataStream = rogue.interfaces.stream.TcpClient('localhost', simEndpoints[boardIndex]['data'] if simEndpoints is not None else SIM_DATA_PORT + boardIndex*2)
                self.addInterface(srpStream, dataStream)
                srp = rogue.protocols.srp.SrpV3()
                srp == srpStream

            else:
                srpStream = srpUdp.application(dest=boardIndex)
                dataStream = dataUdp.application(dest=boardIndex)
                srp = rogue.protocols.srp.SrpV3()
                srp == srpStream

            # Instantiate the board Device tree and link it to the SRP.
            # ethPresent matches the RTL EthCore generate condition (coordinator
            # always, every board in the simulation bypass, coordinator-only in
            # ring mode); see the ColumnBoard above.
            self.add(rowBoardClass(
                name=f'RowBoard[{rowIndex}]',
                frontEndClass=rowFeClass,
                num_row_selects=num_row_selects,
                num_chip_selects=num_chip_selects,
                rows=rows,
                memBase=srp,
                expand=True,
                enabled=True,
                ethPresent=(boardIndex == 0 or (simulation and not simPgpRing))))

        def rro_get(read):
            length = self.ColumnBoard[0].WarmTdmCore.Timing.TimingTx.NumReadoutRows.get(read=read)
            order = self.ColumnBoard[0].WarmTdmCore.Timing.TimingTx.RowReadoutOrder.get(read=read)
            return order[0:length]

        def rro_set(value, write):
            tx = self.ColumnBoard[0].WarmTdmCore.Timing.TimingTx
            tx.NumReadoutRows.set(len(value), write=write)
            tx.RowReadoutOrder.set(value=value, write=write)


        if colBoards > 0:
            self.add(pyrogue.LinkVariable(
                name = 'RowReadoutOrder',
                typeStr = 'int',
                value = [0] ,
                groups = ['NoConfig'],
                dependencies = [
                    self.ColumnBoard[0].WarmTdmCore.Timing.TimingTx.NumReadoutRows,
                    self.ColumnBoard[0].WarmTdmCore.Timing.TimingTx.RowReadoutOrder],
                linkedSet = rro_set,
                linkedGet = rro_get))

        @self.command()
        def Readout(arg):
            self.RowReadoutOrder.set(list(range(arg)))

        if colBoards > 0:
            self.add(waveGui)


