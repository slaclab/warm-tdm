-------------------------------------------------------------------------------
-- Title      : Warm TDM Row Module
-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Platform   :
-- Standard   : VHDL-2008
-------------------------------------------------------------------------------
-- Description: Top level of ColumnBoard
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to
-- the license terms in the LICENSE.txt file found in the top-level directory
-- of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be
-- copied, modified, propagated, or distributed except according to the terms
-- contained in the LICENSE.txt file.
-------------------------------------------------------------------------------

library ieee;
use ieee.std_logic_1164.all;
use ieee.std_logic_arith.all;
use ieee.std_logic_unsigned.all;


library unisim;
use unisim.vcomponents.all;

library surf;
use surf.StdRtlPkg.all;
use surf.AxiStreamPkg.all;
use surf.AxiLitePkg.all;
use surf.I2cPkg.all;
use surf.SsiPkg.all;
use surf.Ad9681Pkg.all;

library warm_tdm;
use warm_tdm.TimingPkg.all;
use warm_tdm.WarmTdmPkg.all;


entity ColumnBoard is

   generic (
      TPD_G                   : time                  := 1 ns;
      BOARD_TYPE_G            : WarmTdmBoardType      := REV1_C;
      TIMING_RX_CLK_INVERT_G  : boolean               := false;
      SIMULATION_G            : boolean               := false;
      SIMULATE_PGP_G          : boolean               := true;
      SIM_PGP_PORT_NUM_G      : integer               := 0;
      SIM_ETH_SRP_PORT_NUM_G  : integer               := 8000;
      SIM_ETH_DATA_PORT_NUM_G : integer               := 9000;
      BUILD_INFO_G            : BuildInfoType;
      RING_ADDR_0_G           : boolean               := false;
      ETH_10G_G               : boolean               := false;
      RSSI_WINDOW_ADDR_SIZE_G : positive              := 3;
      DHCP_G                  : boolean               := false;
      IP_ADDR_G               : slv(31 downto 0)      := x"0B03A8C0";  -- 192.168.3.11
      MAC_ADDR_G              : slv(47 downto 0)      := x"0B_00_16_56_00_08";
      GEN_ADC_FILTER_G        : boolean               := false;
      USE_FLOAT_PID_G         : boolean               := true;
      GEN_PID_DEBUG_G         : boolean               := true;
      FAST_DAC_BRAM_G         : boolean               := false;
      FE_DAC_CHIPS_G          : integer range 2 to 3  := 3;
      ROW_ADDR_BITS_G         : integer range 3 to 8  := 7);  -- 128 rows
   port (
      -- Clocks
      gtRefClk0P : in  sl;
      gtRefClk0N : in  sl;
      gtRefClk1P : in  sl;
      gtRefClk1N : in  sl;

      -- PGP Interface
      pgpTxP : out slv(1 downto 0);
      pgpTxN : out slv(1 downto 0);
      pgpRxP : in  slv(1 downto 0);
      pgpRxN : in  slv(1 downto 0);

      -- Timing Interface Crossbars
      xbarDataSel   : out slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
      xbarClkSel    : out slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
      xbarMgtSel    : out slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
      xbarTimingSel : out slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");

      -- MGT Timing
--       timingRxP : in  sl;
--       timingRxN : in  sl;
--       timingTxP : out sl;
--       timingTxN : out sl;


      -- SelectIO Timing
      timingRxClkP  : in  sl;
      timingRxClkN  : in  sl;
      timingRxDataP : in  sl;
      timingRxDataN : in  sl;
      timingTxClkP  : out sl;
      timingTxClkN  : out sl;
      timingTxDataP : out sl;
      timingTxDataN : out sl;

      -- Generic SFP interfaces
      sfp0TxP : out sl;
      sfp0TxN : out sl;
      sfp0RxP : in  sl;
      sfp0RxN : in  sl;
--       sfp1TxP : out sl;
--       sfp1TxN : out sl;
--       sfp1RxP : in  sl;
--       sfp1RxN : in  sl;

      -- Boot PROM interface
      bootCsL  : out sl;
      bootMosi : out sl;
      bootMiso : in  sl;

      -- Local I2C PROM
      locScl     : inout sl;
      locSda     : inout sl;
      tempAlertL : in    sl;

      -- Zero-width for legacy top-level targets: no extra physical pads.
      dacSleep : out slv(ite(BOARD_TYPE_G = BICEP_C, 1, 0)-1 downto 0)  := (others => '1');
      railGood : in  slv(ite(BOARD_TYPE_G = BICEP_C, 11, 0)-1 downto 0) := (others => '0');

      -- Power Monitor I2C
      pwrScl : inout sl;
      pwrSda : inout sl;

      -- SFP I2C
      sfpScl : inout slv(1 downto 0);
      sfpSda : inout slv(1 downto 0);

      -- Analog Power Enable
      anaPwrEn : out sl := ite(BOARD_TYPE_G = BICEP_C, '0', '1');

      -- VR Synchronization
      pwrSyncA : out sl := ite(BOARD_TYPE_G = BICEP_C, '1', '0');
      pwrSyncB : out sl := ite(BOARD_TYPE_G = BICEP_C, '1', '0');
      pwrSyncC : out sl := '1';

      -- LEMO IO
      lemoIn  : in  slv(1 downto 0);
      lemoOut : out slv(1 downto 0);

      -- Status LEDs
      leds           : out slv(7 downto 0) := "00000000";
      conRxGreenLed  : out sl              := '1';
      conRxYellowLed : out sl              := '1';
      conTxGreenLed  : out sl              := '1';
      conTxYellowLed : out sl              := '1';

      -- XADC
      localThermistorP : in  slv(5 downto 0);
      localThermistorN : in  slv(5 downto 0);

      ampPdB : out slv(7 downto 0) := (others => ite(BOARD_TYPE_G = BICEP_C, '0', '1'));

      -- ADC Data - LVDS
      adcFClkP : in  slv(1 downto 0);
      adcFClkN : in  slv(1 downto 0);
      adcDClkP : in  slv(1 downto 0);
      adcDClkN : in  slv(1 downto 0);
      adcChP   : in  slv8Array(1 downto 0);
      adcChN   : in  slv8Array(1 downto 0);
      adcClkP  : out sl;
      adcClkN  : out sl;

      -- ADC Config - 1.8V
      adcSclk : out   sl;
      adcSdio : inout sl;
      adcCsb  : out   sl;
      adcSync : out   sl;
      adcPdwn : out   sl := '0';

      -- Fast DAC Interfaces - 3.3V
      sq1BiasDb    : out slv(13 downto 0);
      sq1BiasWrt   : out slv(3 downto 0);
      sq1BiasClk   : out slv(3 downto 0);
      sq1BiasSel   : out slv(3 downto 0);
      sq1BiasReset : out slv(3 downto 0);

      sq1FbDb    : out slv(13 downto 0);
      sq1FbWrt   : out slv(3 downto 0);
      sq1FbClk   : out slv(3 downto 0);
      sq1FbSel   : out slv(3 downto 0);
      sq1FbReset : out slv(3 downto 0);

      saFbDb    : out slv(13 downto 0);
      saFbWrt   : out slv(3 downto 0);
      saFbClk   : out slv(3 downto 0);
      saFbSel   : out slv(3 downto 0);
      saFbReset : out slv(3 downto 0);

      auxDb    : out slv(13 downto 0);
      auxWrt   : out slv(3 downto 0);
      auxClk   : out slv(3 downto 0);
      auxSel   : out slv(3 downto 0);
      auxReset : out slv(3 downto 0);



      ----------------------------------------------------------------------------------------------
      -- Front End Connector IO
      ----------------------------------------------------------------------------------------------
      feThermistorP : in  slv(1 downto 0);
      feThermistorN : in  slv(1 downto 0);

      -- TES DACS on FE
      tesDacSclk  : out sl;
      tesDacDin   : out sl;
      tesDacLdacL : out sl := '0';
      tesDacCsL   : out slv(7 downto 0);

--       feI2cScl : inout slv(3 downto 0);
--       feI2cSda : inout slv(3 downto 0);

      -- Asic Reset
      resetB : out sl := '1';

      -- Power Synchronization
      fePwrSyncA : out sl;
      fePwrSyncB : out sl;

      -- DAC SPI
      feDacMosi   : out sl;
      feDacMiso   : in  sl;
      feDacSclk   : out sl;
      feDacSyncB  : out slv(FE_DAC_CHIPS_G-1 downto 0);
      feDacLdacB  : out slv(FE_DAC_CHIPS_G-1 downto 0) := (others => '1');
      feDacResetB : out slv(FE_DAC_CHIPS_G-1 downto 0) := (others => '1');

      -- TES Delatch
      tesDelatch : out slv(7 downto 0) := (others => '0')
      );

end entity ColumnBoard;

architecture rtl of ColumnBoard is

   constant NUM_AXIL_MASTERS_C  : integer := 10;
   constant AXIL_ADC_CONFIG_C   : integer := 0;
   constant AXIL_DATA_PATH_C    : integer := 1;
   constant AXIL_SQ1_BIAS_DAC_C : integer := 2;
   constant AXIL_SQ1_FB_DAC_C   : integer := 3;
   constant AXIL_SA_FB_DAC_C    : integer := 4;
   constant AXIL_AUX_DAC_C      : integer := 5;
   constant AXIL_FE_SPI_C       : integer := 6;
   constant AXIL_FE_I2C_C       : integer := 7;
   constant AXIL_FE_TES_SPI_C   : integer := 8;
   constant AXIL_TES_DELATCH_C  : integer := 9;

   constant AXIL_XBAR_CFG_C : AxiLiteCrossbarMasterConfigArray(NUM_AXIL_MASTERS_C-1 downto 0) := (
      AXIL_ADC_CONFIG_C   => (
         baseAddr         => APP_BASE_ADDR_C + X"00200000",
         addrBits         => 16,
         connectivity     => X"FFFF"),
      AXIL_DATA_PATH_C    => (
         baseAddr         => APP_BASE_ADDR_C + X"01000000",
         addrBits         => 24,
         connectivity     => X"FFFF"),
      AXIL_SQ1_BIAS_DAC_C => (
         baseAddr         => APP_BASE_ADDR_C + X"00400000",
         addrBits         => 20,
         connectivity     => X"FFFF"),
      AXIL_SQ1_FB_DAC_C   => (
         baseAddr         => APP_BASE_ADDR_C + X"00500000",
         addrBits         => 20,
         connectivity     => X"FFFF"),
      AXIL_SA_FB_DAC_C    => (
         baseAddr         => APP_BASE_ADDR_C + X"00600000",
         addrBits         => 20,
         connectivity     => X"FFFF"),
      AXIL_AUX_DAC_C      => (
         baseAddr         => APP_BASE_ADDR_C + X"00700000",
         addrBits         => 20,
         connectivity     => X"FFFF"),
      AXIL_FE_SPI_C       => (
         baseAddr         => APP_BASE_ADDR_C + X"00800000",
         addrBits         => 16,
         connectivity     => X"FFFF"),
      AXIL_TES_DELATCH_C  => (
         baseAddr         => APP_BASE_ADDR_C + X"00900000",
         addrBits         => 9,
         connectivity     => X"FFFF"),
      AXIL_FE_I2C_C       => (
         baseAddr         => APP_BASE_ADDR_C + X"08000000",
         addrBits         => 27,
         connectivity     => X"FFFF"),
      AXIL_FE_TES_SPI_C   => (
         baseAddr         => APP_BASE_ADDR_C + X"00901000",
         addrBits         => 12,
         connectivity     => X"FFFF"));

   signal axilClk : sl;
   signal axilRst : sl;

   signal config : WarmTdmConfigType;  -- config/identity bus: WarmTdmCore -> DataPath

   signal srpAxilWriteMaster : AxiLiteWriteMasterType;
   signal srpAxilWriteSlave  : AxiLiteWriteSlaveType;
   signal srpAxilReadMaster  : AxiLiteReadMasterType;
   signal srpAxilReadSlave   : AxiLiteReadSlaveType;

   signal locAxilWriteMasters : AxiLiteWriteMasterArray(NUM_AXIL_MASTERS_C-1 downto 0);
   signal locAxilWriteSlaves  : AxiLiteWriteSlaveArray(NUM_AXIL_MASTERS_C-1 downto 0);
   signal locAxilReadMasters  : AxiLiteReadMasterArray(NUM_AXIL_MASTERS_C-1 downto 0);
   signal locAxilReadSlaves   : AxiLiteReadSlaveArray(NUM_AXIL_MASTERS_C-1 downto 0);

   signal sq1FbAxilWriteMaster : AxiLiteWriteMasterType;
   signal sq1FbAxilWriteSlave  : AxiLiteWriteSlaveType;
   signal sq1FbAxilReadMaster  : AxiLiteReadMasterType;
   signal sq1FbAxilReadSlave   : AxiLiteReadSlaveType;

   signal i2cAxilWriteMasters : AxiLiteWriteMasterArray(3 downto 0);
   signal i2cAxilWriteSlaves  : AxiLiteWriteSlaveArray(3 downto 0);
   signal i2cAxilReadMasters  : AxiLiteReadMasterArray(3 downto 0);
   signal i2cAxilReadSlaves   : AxiLiteReadSlaveArray(3 downto 0);



   -- Data Streams
   signal axisClk          : sl;
   signal axisRst          : sl;
   signal dataTxAxisMaster : AxiStreamMasterType;
   signal dataTxAxisSlave  : AxiStreamSlaveType;
   signal dataRxAxisMaster : AxiStreamMasterType;
   signal dataRxAxisSlave  : AxiStreamSlaveType := AXI_STREAM_SLAVE_FORCE_C;

   -- Timing clocks and data
   signal timingRxClk125 : sl;
   signal timingRxRst125 : sl;
   signal timingRxData   : LocalTimingType;
   signal idelayCtrlRdy  : sl;
   signal sq1FbDacs      : Slv14Array(7 downto 0);

   signal adc : Ad9681SerialType;

   signal spiDone    : sl;

   signal spiIdle    : sl;
   signal dacInitRequest  : sl;
   signal dacOutputEnable : sl;
   signal dacDone         : slv(3 downto 0);
   signal dacDoneSync     : slv(3 downto 0);
   signal dacIdle         : slv(3 downto 0);
   signal dacIdleSync     : slv(3 downto 0);
   type RegType is record
      dacInitIdle : sl;
      dacInitDone : sl;
   end record;
   constant REG_INIT_C : RegType := (
      dacInitIdle => '0',
      dacInitDone => '0');
   signal r               : RegType := REG_INIT_C;
   signal rin             : RegType;
   signal dacInitIdle     : sl;
   signal dacInitDone     : sl;
   signal dacInitError    : sl := '0';
   signal carrierRailGood : slv(10 downto 0);

begin

   -- Register the all-engine reduction after the CDC. The board sequencer
   -- consumes these acknowledgements on the following axilClk edge.
   comb : process (all) is
      variable v : RegType;
   begin
      v := r;
      v.dacInitIdle := uAnd(dacIdleSync) and spiIdle;
      v.dacInitDone := uAnd(dacDoneSync) and spiDone;
      if axilRst = '1' then
         v := REG_INIT_C;
      end if;
      rin <= v;
      dacInitIdle <= r.dacInitIdle;
      dacInitDone <= r.dacInitDone;
   end process comb;

   seq : process (axilClk) is
   begin
      if rising_edge(axilClk) then
         r <= rin after TPD_G;
      end if;
   end process seq;

   -- Board startup policy runs on axilClk; parallel DACs use the timing clock.
   GEN_BICEP_DAC_CONTROLS : if BOARD_TYPE_G = BICEP_C generate
      U_DacControlSync : entity surf.SynchronizerVector
         generic map (
            TPD_G   => TPD_G,
            WIDTH_G => 2)
         port map (
            clk        => timingRxClk125,    -- [in]
            rst        => timingRxRst125,    -- [in]
            dataIn(0)  => config.dacInit,    -- [in]
            dataIn(1)  => config.dacEnable,  -- [in]
            dataOut(0) => dacInitRequest,    -- [out]
            dataOut(1) => dacOutputEnable);  -- [out]
   end generate GEN_BICEP_DAC_CONTROLS;

   -- Legacy initialization repeats after timing reset; normal outputs stay enabled.
   GEN_REV1_DAC_CONTROLS : if BOARD_TYPE_G = REV1_C generate
      U_DacInitDelay : entity surf.PwrUpRst
         generic map (
            TPD_G          => TPD_G,
            SIM_SPEEDUP_G  => SIMULATION_G,
            DURATION_G     => 250000000,  -- 2 seconds at 125 MHz
            OUT_POLARITY_G => '0')
         port map (
            clk    => timingRxClk125,   -- [in]
            arst   => timingRxRst125,   -- [in]
            rstOut => dacInitRequest);  -- [out]
      dacOutputEnable <= '1';
   end generate GEN_REV1_DAC_CONTROLS;

   U_DacDoneSync : entity surf.SynchronizerVector
      generic map (
         TPD_G   => TPD_G,
         WIDTH_G => 8)
      port map (
         clk                => axilClk,       -- [in]
         rst                => axilRst,       -- [in]
         dataIn(3 downto 0)  => dacDone,       -- [in]
         dataIn(7 downto 4)  => dacIdle,       -- [in]
         dataOut(3 downto 0) => dacDoneSync,   -- [out]
         dataOut(7 downto 4) => dacIdleSync);  -- [out]

   GEN_BICEP_RAILS : if BOARD_TYPE_G = BICEP_C generate
      -- Physical active-high sleep is the polarity inverse of registered enable.
      dacSleep(0) <= not config.dacEnable;
      carrierRailGood <= railGood;
   end generate GEN_BICEP_RAILS;

   GEN_REV1_RAILS : if BOARD_TYPE_G = REV1_C generate
      carrierRailGood <= (others => '0');
   end generate GEN_REV1_RAILS;

   -------------------------------------------------------------------------------------------------
   -- Shared logic
   -- PGP, Ethernet, Timing, AxiVersion, Etc
   -------------------------------------------------------------------------------------------------
   U_WarmTdmCore_1 : entity warm_tdm.WarmTdmCore
      generic map (
         TPD_G                   => TPD_G,
         BOARD_TYPE_G                 => BOARD_TYPE_G,
         TIMING_RX_CLK_INVERT_G  => TIMING_RX_CLK_INVERT_G,
         SIMULATION_G            => SIMULATION_G,
         SIMULATE_PGP_G          => SIMULATE_PGP_G,
         SIM_PGP_PORT_NUM_G      => SIM_PGP_PORT_NUM_G,
         SIM_ETH_SRP_PORT_NUM_G  => SIM_ETH_SRP_PORT_NUM_G,
         SIM_ETH_DATA_PORT_NUM_G => SIM_ETH_DATA_PORT_NUM_G,
         BUILD_INFO_G            => BUILD_INFO_G,
         RING_ADDR_0_G           => RING_ADDR_0_G,
         ETH_10G_G               => ETH_10G_G,
         RSSI_WINDOW_ADDR_SIZE_G => RSSI_WINDOW_ADDR_SIZE_G,
         DHCP_G                  => DHCP_G,
         IP_ADDR_G               => IP_ADDR_G,
         MAC_ADDR_G              => MAC_ADDR_G)
      port map (
         gtRefClk0P       => gtRefClk0P,          -- [in]
         gtRefClk0N       => gtRefClk0N,          -- [in]
         gtRefClk1P       => gtRefClk1P,          -- [in]
         gtRefClk1N       => gtRefClk1N,          -- [in]
         pgpTxP           => pgpTxP,              -- [out]
         pgpTxN           => pgpTxN,              -- [out]
         pgpRxP           => pgpRxP,              -- [in]
         pgpRxN           => pgpRxN,              -- [in]
         xbarDataSel      => xbarDataSel,         -- [out]
         xbarClkSel       => xbarClkSel,          -- [out]
         xbarMgtSel       => xbarMgtSel,          -- [out]
         xbarTimingSel    => xbarTimingSel,       -- [out]
         timingRxClkP     => timingRxClkP,        -- [in]
         timingRxClkN     => timingRxClkN,        -- [in]
         timingRxDataP    => timingRxDataP,       -- [in]
         timingRxDataN    => timingRxDataN,       -- [in]
         timingTxClkP     => timingTxClkP,        -- [out]
         timingTxClkN     => timingTxClkN,        -- [out]
         timingTxDataP    => timingTxDataP,       -- [out]
         timingTxDataN    => timingTxDataN,       -- [out]
         sfp0TxP          => sfp0TxP,             -- [out]
         sfp0TxN          => sfp0TxN,             -- [out]
         sfp0RxP          => sfp0RxP,             -- [in]
         sfp0RxN          => sfp0RxN,             -- [in]
         bootCsL          => bootCsL,             -- [out]
         bootMosi         => bootMosi,            -- [out]
         bootMiso         => bootMiso,            -- [in]
         locScl           => locScl,              -- [inout]
         locSda           => locSda,              -- [inout]
         dacInitIdle      => dacInitIdle,         -- [in]
         dacInitDone      => dacInitDone,         -- [in]
         dacInitError     => dacInitError,        -- [in]
         railGood         => carrierRailGood,     -- [in]
         tempAlertL       => tempAlertL,          -- [in]
         pwrScl           => pwrScl,              -- [inout]
         pwrSda           => pwrSda,              -- [inout]
         sfpScl           => sfpScl,              -- [inout]
         sfpSda           => sfpSda,              -- [inout]
         anaPwrEn         => anaPwrEn,            -- [out]
         pwrSyncA         => pwrSyncA,            -- [out]
         pwrSyncB         => pwrSyncB,            -- [out]
         pwrSyncC         => pwrSyncC,            -- [out]
         localThermistorP => localThermistorP,    -- [in]
         localThermistorN => localThermistorN,    -- [in]
         feThermistorP    => feThermistorP,       -- [in]
         feThermistorN    => feThermistorN,       -- [in]
         asicResetB       => resetB,              -- [out]
         ampPdB           => ampPdB,              -- [out]
         config           => config,              -- [out]
         leds             => leds,                -- [out]
         conRxGreenLed    => conRxGreenLed,       -- [out]
         conRxYellowLed   => conRxYellowLed,      -- [out]
         conTxGreenLed    => conTxGreenLed,       -- [out]
         conTxYellowLed   => conTxYellowLed,      -- [out]
         axilClk          => axilClk,             -- [out]
         axilRst          => axilRst,             -- [out]
         axilWriteMaster  => srpAxilWriteMaster,  -- [out]
         axilWriteSlave   => srpAxilWriteSlave,   -- [in]
         axilReadMaster   => srpAxilReadMaster,   -- [out]
         axilReadSlave    => srpAxilReadSlave,    -- [in]
         axisClk          => axisClk,             -- [out]
         axisRst          => axisRst,             -- [out]
         dataTxAxisMaster => dataTxAxisMaster,    -- [in]
         dataTxAxisSlave  => dataTxAxisSlave,     -- [out]
         dataRxAxisMaster => dataRxAxisMaster,    -- [out]
         dataRxAxisSlave  => dataRxAxisSlave,     -- [in]
         timingRxClk125   => timingRxClk125,      -- [out]
         timingRxRst125   => timingRxRst125,      -- [out]
         idelayCtrlRdy    => idelayCtrlRdy,       -- [out]
         timingRxData     => timingRxData);       -- [out]


   -------------------------------------------------------------------------------------------------
   -- Main crossbar
   -------------------------------------------------------------------------------------------------
   U_AxiLiteCrossbar_Main : entity surf.AxiLiteCrossbar
      generic map (
         TPD_G              => TPD_G,
         NUM_SLAVE_SLOTS_G  => 2,
         NUM_MASTER_SLOTS_G => NUM_AXIL_MASTERS_C,
         MASTERS_CONFIG_G   => AXIL_XBAR_CFG_C,
         DEBUG_G            => false)
      port map (
         axiClk              => axilClk,               -- [in]
         axiClkRst           => axilRst,               -- [in]
         sAxiWriteMasters(0) => srpAxilWriteMaster,    -- [in]
         sAxiWriteMasters(1) => sq1FbAxilWriteMaster,  -- [in]
         sAxiWriteSlaves(0)  => srpAxilWriteSlave,     -- [out]
         sAxiWriteSlaves(1)  => sq1FbAxilWriteSlave,   --[out]
         sAxiReadMasters(0)  => srpAxilReadMaster,     -- [in]
         sAxiReadMasters(1)  => sq1FbAxilReadMaster,   -- [in]
         sAxiReadSlaves(0)   => srpAxilReadSlave,      -- [out]
         sAxiReadSlaves(1)   => sq1FbAxilReadSlave,    -- [out]
         mAxiWriteMasters    => locAxilWriteMasters,   -- [out]
         mAxiWriteSlaves     => locAxilWriteSlaves,    -- [in]
         mAxiReadMasters     => locAxilReadMasters,    -- [out]
         mAxiReadSlaves      => locAxilReadSlaves);    -- [in]

   -------------------------------------------------------------------------------------------------
   -- Front-end serial DACs and TES controls
   -------------------------------------------------------------------------------------------------
   U_FeSpi : entity warm_tdm.FeSpi
      generic map (
         TPD_G               => TPD_G,
         AUTO_INIT_G         => BOARD_TYPE_G = BICEP_C,
         FE_DAC_CHIPS_G      => FE_DAC_CHIPS_G,
         CLK_PERIOD_G        => 1.0/AXIL_CLK_FREQ_C,
         SPI_SCLK_PERIOD_G   => ite(SIMULATION_G, 100.0E-9, 1.0E-6),
         RESET_WAIT_CYCLES_G => ite(SIMULATION_G, 16, 125000))
      port map (
         axilClk             => axilClk,                                  -- [in]
         axilRst             => axilRst,                                  -- [in]
         initRequest         => config.dacInit,                           -- [in]
         outputEnable        => config.dacEnable,                         -- [in]
         initIdle            => spiIdle,                                  -- [out]
         initDone            => spiDone,                                  -- [out]
         initError           => dacInitError,                             -- [out]
         feAxilReadMaster    => locAxilReadMasters(AXIL_FE_SPI_C),        -- [in]
         feAxilReadSlave     => locAxilReadSlaves(AXIL_FE_SPI_C),         -- [out]
         feAxilWriteMaster   => locAxilWriteMasters(AXIL_FE_SPI_C),       -- [in]
         feAxilWriteSlave    => locAxilWriteSlaves(AXIL_FE_SPI_C),        -- [out]
         tesAxilReadMaster   => locAxilReadMasters(AXIL_FE_TES_SPI_C),    -- [in]
         tesAxilReadSlave    => locAxilReadSlaves(AXIL_FE_TES_SPI_C),     -- [out]
         tesAxilWriteMaster  => locAxilWriteMasters(AXIL_FE_TES_SPI_C),   -- [in]
         tesAxilWriteSlave   => locAxilWriteSlaves(AXIL_FE_TES_SPI_C),    -- [out]
         ctrlAxilReadMaster  => locAxilReadMasters(AXIL_TES_DELATCH_C),   -- [in]
         ctrlAxilReadSlave   => locAxilReadSlaves(AXIL_TES_DELATCH_C),    -- [out]
         ctrlAxilWriteMaster => locAxilWriteMasters(AXIL_TES_DELATCH_C),  -- [in]
         ctrlAxilWriteSlave  => locAxilWriteSlaves(AXIL_TES_DELATCH_C),   -- [out]
         feDacSclk           => feDacSclk,                                -- [out]
         feDacMiso           => feDacMiso,                                -- [in]
         feDacMosi           => feDacMosi,                                -- [out]
         feDacSyncB          => feDacSyncB,                               -- [out]
         feDacResetB         => feDacResetB,                              -- [out]
         feDacLdacB          => feDacLdacB,                               -- [out]
         tesDacSclk          => tesDacSclk,                               -- [out]
         tesDacDin           => tesDacDin,                                -- [out]
         tesDacCsL           => tesDacCsL,                                -- [out]
         tesDacLdacL         => tesDacLdacL,                              -- [out]
         tesDelatch          => tesDelatch);                              -- [out]


   -------------------------------------------------------------------------------------------------
   -- ADC Config
   -------------------------------------------------------------------------------------------------
   U_Ad9249Config_1 : entity surf.Ad9681Config
      generic map (
         TPD_G             => TPD_G,
         NUM_CHIPS_G       => 1,
         SCLK_PERIOD_G     => ite(SIMULATION_G, 100.0E-9, 1.0E-6),
         AXIL_CLK_PERIOD_G => 1.0/AXIL_CLK_FREQ_C)                   --6.4E-9)
      port map (
         axilClk         => axilClk,                                 -- [in]
         axilRst         => axilRst,                                 -- [in]
         axilReadMaster  => locAxilReadMasters(AXIL_ADC_CONFIG_C),   -- [in]
         axilReadSlave   => locAxilReadSlaves(AXIL_ADC_CONFIG_C),    -- [out]
         axilWriteMaster => locAxilWriteMasters(AXIL_ADC_CONFIG_C),  -- [in]
         axilWriteSlave  => locAxilWriteSlaves(AXIL_ADC_CONFIG_C),   -- [out]
                                                                     --         adcPdwn(0)      => adcPdwn,                                 -- [out]
         adcSclk         => adcSclk,                                 -- [out]
         adcSdio         => adcSdio,                                 -- [inout]
         adcCsb(0)       => adcCsb);                                 -- [out]


   -------------------------------------------------------------------------------------------------
   -- ADC Data Path
   -------------------------------------------------------------------------------------------------
   adc.fClkP <= adcFClkP;
   adc.fClkN <= adcFClkN;
   adc.dClkP <= adcDClkP;
   adc.dClkN <= adcDClkN;
   adc.chP   <= adcChP;
   adc.chN   <= adcChN;

   -------------------------------------------------------------------------------------------------
   -- Use timing rx clock as ADC sampling clock
   -------------------------------------------------------------------------------------------------
   U_ClkOutBufDiff_1 : entity surf.ClkOutBufDiff
      generic map (
         TPD_G => TPD_G)
      port map (
         clkIn   => timingRxClk125,  -- [in]
         clkOutP => adcClkP,         -- [out]
         clkOutN => adcClkN);        -- [out]


   -------------------------------------------------------------------------------------------------
   -- Data Path
   -------------------------------------------------------------------------------------------------
   U_DataPath_1 : entity warm_tdm.DataPath
      generic map (
         TPD_G            => TPD_G,
         SIMULATION_G     => SIMULATION_G,
         GEN_ADC_FILTER_G => GEN_ADC_FILTER_G,
         USE_FLOAT_PID_G  => USE_FLOAT_PID_G,
         GEN_PID_DEBUG_G  => GEN_PID_DEBUG_G,
         ROW_ADDR_BITS_G  => ROW_ADDR_BITS_G,
         NEGATE_ADC_G     => false,
         INVERT_SQ1FB_G   => false,
         AXIL_BASE_ADDR_G => AXIL_XBAR_CFG_C(AXIL_DATA_PATH_C).baseAddr,
         SQ1FB_RAM_ADDR_G => AXIL_XBAR_CFG_C(AXIL_SQ1_FB_DAC_C).baseAddr,
         IODELAY_GROUP_G  => "IODELAY0")
      port map (
         adc              => adc,                                    -- [in]
         timingRxClk125   => timingRxClk125,                         -- [in]
         timingRxRst125   => timingRxRst125,                         -- [in]
         timingRxData     => timingRxData,                           -- [in]
         config           => config,                                 -- [in]
         idelayCtrlRdy    => idelayCtrlRdy,                          -- [in]
         sq1FbDacs        => sq1FbDacs,                              --[in]
         axisClk          => axisClk,                                -- [in]
         axisRst          => axisRst,                                -- [in]
         axisMaster       => dataTxAxisMaster,                       -- [out]
         axisSlave        => dataTxAxisSlave,                        -- [in]
         axilClk          => axilClk,                                -- [in]
         axilRst          => axilRst,                                -- [in]
         sAxilReadMaster  => locAxilReadMasters(AXIL_DATA_PATH_C),   -- [in]
         sAxilReadSlave   => locAxilReadSlaves(AXIL_DATA_PATH_C),    -- [out]
         sAxilWriteMaster => locAxilWriteMasters(AXIL_DATA_PATH_C),  -- [in]
         sAxilWriteSlave  => locAxilWriteSlaves(AXIL_DATA_PATH_C),   -- [out]
         mAxilReadMaster  => sq1FbAxilReadMaster,                    -- [out]
         mAxilReadSlave   => sq1FbAxilReadSlave,                     -- [in]
         mAxilWriteMaster => sq1FbAxilWriteMaster,                   -- [out]
         mAxilWriteSlave  => sq1FbAxilWriteSlave);                   -- [in]



   -------------------------------------------------------------------------------------------------
   -- Fast DAC drivers
   -------------------------------------------------------------------------------------------------
   U_FastDacDriver_SQ1_BIAS : entity warm_tdm.FastDacDriver
      generic map (
         INIT_FROM_RAM_G  => BOARD_TYPE_G = REV1_C,
         SEPARATE_SEL_G   => BOARD_TYPE_G = BICEP_C,
         TPD_G            => TPD_G,
         USE_BRAM_G       => FAST_DAC_BRAM_G,
         ROW_ADDR_BITS_G  => ROW_ADDR_BITS_G,
         AXIL_BASE_ADDR_G => AXIL_XBAR_CFG_C(AXIL_SQ1_BIAS_DAC_C).baseAddr)
      port map (
         timingRxClk125  => timingRxClk125,                            -- [in]
         timingRxRst125  => timingRxRst125,                            -- [in]
         timingRxData    => timingRxData,                              -- [in]
         initRequest     => dacInitRequest,                            -- [in]
         outputEnable    => dacOutputEnable,                           -- [in]
         initDone        => dacDone(0),                                -- [out]
         initIdle        => dacIdle(0),                                -- [out]
         dacDb           => sq1BiasDb,                                 -- [out]
         dacWrt          => sq1BiasWrt,                                -- [out]
         dacClk          => sq1BiasClk,                                -- [out]
         dacSel          => sq1BiasSel,                                -- [out]
         dacReset        => sq1BiasReset,                              -- [out]
         axilClk         => axilClk,                                   -- [in]
         axilRst         => axilRst,                                   -- [in]
         axilWriteMaster => locAxilWriteMasters(AXIL_SQ1_BIAS_DAC_C),  -- [in]
         axilWriteSlave  => locAxilWriteSlaves(AXIL_SQ1_BIAS_DAC_C),   -- [out]
         axilReadMaster  => locAxilReadMasters(AXIL_SQ1_BIAS_DAC_C),   -- [in]
         axilReadSlave   => locAxilReadSlaves(AXIL_SQ1_BIAS_DAC_C));   -- [out]

   U_FastDacDriver_SQ1_FB : entity warm_tdm.FastDacDriver
      generic map (
         INIT_FROM_RAM_G  => BOARD_TYPE_G = REV1_C,
         SEPARATE_SEL_G   => BOARD_TYPE_G = BICEP_C,
         TPD_G            => TPD_G,
         USE_BRAM_G       => FAST_DAC_BRAM_G,
         ROW_ADDR_BITS_G  => ROW_ADDR_BITS_G,
         AXIL_BASE_ADDR_G => AXIL_XBAR_CFG_C(AXIL_SQ1_FB_DAC_C).baseAddr)
      port map (
         timingRxClk125  => timingRxClk125,                          -- [in]
         timingRxRst125  => timingRxRst125,                          -- [in]
         timingRxData    => timingRxData,                            -- [in]
         initRequest     => dacInitRequest,                          -- [in]
         outputEnable    => dacOutputEnable,                         -- [in]
         initDone        => dacDone(1),                              -- [out]
         initIdle        => dacIdle(1),                              -- [out]
         dacOut          => sq1FbDacs,                               -- [out]
         dacDb           => sq1FbDb,                                 -- [out]
         dacWrt          => sq1FbWrt,                                -- [out]
         dacClk          => sq1FbClk,                                -- [out]
         dacSel          => sq1FbSel,                                -- [out]
         dacReset        => sq1FbReset,                              -- [out]
         axilClk         => axilClk,                                 -- [in]
         axilRst         => axilRst,                                 -- [in]
         axilWriteMaster => locAxilWriteMasters(AXIL_SQ1_FB_DAC_C),  -- [in]
         axilWriteSlave  => locAxilWriteSlaves(AXIL_SQ1_FB_DAC_C),   -- [out]
         axilReadMaster  => locAxilReadMasters(AXIL_SQ1_FB_DAC_C),   -- [in]
         axilReadSlave   => locAxilReadSlaves(AXIL_SQ1_FB_DAC_C));   -- [out]

   U_FastDacDriver_SA_FB : entity warm_tdm.FastDacDriver
      generic map (
         INIT_FROM_RAM_G  => BOARD_TYPE_G = REV1_C,
         SEPARATE_SEL_G   => BOARD_TYPE_G = BICEP_C,
         TPD_G            => TPD_G,
         USE_BRAM_G       => FAST_DAC_BRAM_G,
         ROW_ADDR_BITS_G  => ROW_ADDR_BITS_G,
         AXIL_BASE_ADDR_G => AXIL_XBAR_CFG_C(AXIL_SA_FB_DAC_C).baseAddr)
      port map (
         timingRxClk125  => timingRxClk125,                         -- [in]
         timingRxRst125  => timingRxRst125,                         -- [in]
         timingRxData    => timingRxData,                           -- [in]
         initRequest     => dacInitRequest,                         -- [in]
         outputEnable    => dacOutputEnable,                        -- [in]
         initDone        => dacDone(2),                             -- [out]
         initIdle        => dacIdle(2),                             -- [out]
         dacDb           => saFbDb,                                 -- [out]
         dacWrt          => saFbWrt,                                -- [out]
         dacClk          => saFbClk,                                -- [out]
         dacSel          => saFbSel,                                -- [out]
         dacReset        => saFbReset,                              -- [out]
         axilClk         => axilClk,                                -- [in]
         axilRst         => axilRst,                                -- [in]
         axilWriteMaster => locAxilWriteMasters(AXIL_SA_FB_DAC_C),  -- [in]
         axilWriteSlave  => locAxilWriteSlaves(AXIL_SA_FB_DAC_C),   -- [out]
         axilReadMaster  => locAxilReadMasters(AXIL_SA_FB_DAC_C),   -- [in]
         axilReadSlave   => locAxilReadSlaves(AXIL_SA_FB_DAC_C));   -- [out]

   U_FastDacDriver_AUX : entity warm_tdm.FastDacDriver
      generic map (
         INIT_FROM_RAM_G  => BOARD_TYPE_G = REV1_C,
         SEPARATE_SEL_G   => BOARD_TYPE_G = BICEP_C,
         TPD_G            => TPD_G,
         USE_BRAM_G       => FAST_DAC_BRAM_G,
         ROW_ADDR_BITS_G  => ROW_ADDR_BITS_G,
         AXIL_BASE_ADDR_G => AXIL_XBAR_CFG_C(AXIL_AUX_DAC_C).baseAddr)
      port map (
         timingRxClk125  => timingRxClk125,                       -- [in]
         timingRxRst125  => timingRxRst125,                       -- [in]
         timingRxData    => timingRxData,                         -- [in]
         initRequest     => dacInitRequest,                       -- [in]
         outputEnable    => dacOutputEnable,                      -- [in]
         initDone        => dacDone(3),                           -- [out]
         initIdle        => dacIdle(3),                           -- [out]
         dacDb           => auxDb,                                -- [out]
         dacWrt          => auxWrt,                               -- [out]
         dacClk          => auxClk,                               -- [out]
         dacSel          => auxSel,                               -- [out]
         dacReset        => auxReset,                             -- [out]
         axilClk         => axilClk,                              -- [in]
         axilRst         => axilRst,                              -- [in]
         axilWriteMaster => locAxilWriteMasters(AXIL_AUX_DAC_C),  -- [in]
         axilWriteSlave  => locAxilWriteSlaves(AXIL_AUX_DAC_C),   -- [out]
         axilReadMaster  => locAxilReadMasters(AXIL_AUX_DAC_C),   -- [in]
         axilReadSlave   => locAxilReadSlaves(AXIL_AUX_DAC_C));   -- [out]



end architecture rtl;
