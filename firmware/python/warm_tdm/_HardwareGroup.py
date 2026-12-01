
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
            rowAddrBits=8,
            maxRows=256,
            **kwargs):

        super().__init__(**kwargs)

        self.add(pyrogue.LocalVariable(
            name='IVReadbackEnable', value=False, mode='RW',
            groups=['NoConfig', 'NoStream'],
            description='Record host-cache TES bias observations on file channel 10.'))
        self.add(pyrogue.LocalVariable(
            name='IVReadbackColumns', value=list(range(8)), mode='RW',
            groups=['NoConfig', 'NoStream'],
            description='Board-local TES bias channels to record; single-column-board IV only.'))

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

        # Direct SRP
        COL_SIM_SRP_PORTS = [10000 + (i * 1000) for i in range(colBoards)]
        ROW_SIM_SRP_PORTS = [10000 + (i * 1000) for i in range(colBoards, colBoards+rowBoards)]        

        # Instantiate and link each board in the Group
        for index in range(colBoards):

            if emulate is True:
                srp =  pyrogue.interfaces.simulation.MemEmulate()
                dataStream = rogue.interfaces.stream.Master()

            elif simulation is True:
                srpStream = rogue.interfaces.stream.TcpClient('localhost', COL_SIM_SRP_PORTS[index])
#                srpStream = rogue.interfaces.stream.TcpClient('localhost', SIM_SRP_PORT + (0x00 <<4 | index)*2)
                dataStream = rogue.interfaces.stream.TcpClient('localhost', SIM_DATA_PORT + (0x00 <<4 | index)*2)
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

            self.add(colBoardClass(
                name=f'ColumnBoard[{index}]',
                frontEndClass=colFeClass,
                memBase=srp,
                expand=True,
                rows=rows))
            
            pidDebug = [warm_tdm.PidDebugger(name=f'PidDebug[{i}]', hidden=False, numRows=rows, col=i, frontEnd=self.ColumnBoard[index].AnalogFrontEnd) for i in range(8)]
            saAmps = [self.ColumnBoard[index].AnalogFrontEnd.Channel[x].SAAmp for x in range(8)]
            waveGui = warm_tdm.WaveformCaptureReceiver(hidden=False, captureDev=self.ColumnBoard[index].DataPath.WaveformCapture, amplifiers=saAmps)

            # Link the data stream to the DataWriter
            if emulate is False:
                for i in range(8):
                    rateDrop = rogue.interfaces.stream.RateDrop(True, 0.1)
                    self.addInterface(rateDrop)
                    
                    fifo1 = rogue.interfaces.stream.Fifo(0, 0, False)
                    fifo2 = rogue.interfaces.stream.Fifo(0, 0, False)
                    packetizer.application(i) >> fifo1
                    fifo1 >> fifo2 >> dataWriter.getChannel(i)
                    #fifo1 >> rateDrop >> pidDebug[i]
                    self.addInterface(fifo1, fifo2, pidDebug[i])

                packetizer.application(8) >> waveGui

#                 dataDbg = rogue.interfaces.stream.Slave()
#                 dataDbg.setDebug(1000, f'DataStream_App')

                dataDbg = DataDebug()
                dataDbg.setDebug(100, 'FinalFrame')

                dataFifo = rogue.interfaces.stream.Fifo(0, 0, False)
                self.addInterface(dataFifo)
                packetizer.application(9) >> dataFifo

                dataFifo >> dataWriter.getChannel(9)
                sampler = warm_tdm.IVReadbackSampler(
                    data_writer=dataWriter, board=self.ColumnBoard[index],
                    board_index=index, enable=self.IVReadbackEnable,
                    columns=self.IVReadbackColumns)
                self.addInterface(sampler)
                dataFifo >> sampler
#                dataFifo >> dataDbg


        for rowIndex, boardIndex in enumerate(range(colBoards, colBoards+rowBoards)):
            # Create streams to each board
            if emulate is True:
                srp = pyrogue.interfaces.simulation.MemEmulate()

            elif simulation is True:
                srpStream = rogue.interfaces.stream.TcpClient('localhost', ROW_SIM_SRP_PORTS[rowIndex])
#                srpStream = rogue.interfaces.stream.TcpClient('localhost', SIM_SRP_PORT + (0x00 <<4 | boardIndex)*2)
                dataStream = rogue.interfaces.stream.TcpClient('localhost', SIM_DATA_PORT + (0x00 <<4 | boardIndex)*2)
                self.addInterface(srpStream, dataStream)
                srp = rogue.protocols.srp.SrpV3()
                srp == srpStream

            else:
                srpStream = srpUdp.application(dest=boardIndex)
                dataStream = dataUdp.application(dest=boardIndex)
                srp = rogue.protocols.srp.SrpV3()
                srp == srpStream

            # Instantiate the board Device tree and link it to the SRP
            self.add(rowBoardClass(
                name=f'RowBoard[{rowIndex}]',
                frontEndClass=rowFeClass,
                num_row_selects=num_row_selects,
                num_chip_selects=num_chip_selects,
                rows=rows,
                memBase=srp,
                expand=True,
                enabled=True))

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
            for i in range(8):
                self.add(pidDebug[i])




