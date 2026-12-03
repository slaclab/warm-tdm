-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
library ieee;
use ieee.std_logic_1164.all;
library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;
library warm_tdm;
use warm_tdm.WarmTdmPkg.all;
use warm_tdm.TimingPkg.all;

entity DacEnginesTb is
   generic (
      BOARD_TYPE_G           : WarmTdmBoardType        := BICEP_C);
   port (
      -- AXI clock domain; rst also resets timing-domain engines
      clk           : in  sl;
      rst           : in  sl;
      initRequest   : in  sl;
      outputEnable  : in  sl;
      idle          : out sl;
      error         : out sl;
      s_axi_awaddr  : in  slv(31 downto 0);
      s_axi_awvalid : in  sl;
      s_axi_awready : out sl;
      s_axi_wdata   : in  slv(31 downto 0);
      s_axi_wstrb   : in  slv(3 downto 0);
      s_axi_wvalid  : in  sl;
      s_axi_wready  : out sl;
      s_axi_bresp   : out slv(1 downto 0);
      s_axi_bvalid  : out sl;
      s_axi_bready  : in  sl;
      s_axi_araddr  : in  slv(31 downto 0);
      s_axi_arvalid : in  sl;
      s_axi_arready : out sl;
      s_axi_rdata   : out slv(31 downto 0);
      s_axi_rresp   : out slv(1 downto 0);
      s_axi_rvalid  : out sl;
      s_axi_rready  : in  sl;

      -- Timing clock domain; shared rst declared above
      timingClk    : in  sl;
      running      : in  sl := '0';
      stageNextRow : in  sl := '0';
      rowStrobe    : in  sl := '0';
      parallelIdle : out slv(1 downto 0);

      -- Independent observations: done(2) is AXI, done(1:0) is timing
      done : out slv(2 downto 0);

      -- Parallel and serial device pins
      fastDb     : out slv(13 downto 0);
      rowDb      : out slv(13 downto 0);
      fastWrt    : out slv(3 downto 0);
      fastSel    : out slv(3 downto 0);
      fastClk    : out slv(3 downto 0);
      rowWrt     : out slv(15 downto 0);
      rowSel     : out slv(15 downto 0);
      rowClk     : out slv(15 downto 0);
      feSclk     : out sl;
      feMosi     : out sl;
      feCsL      : out slv(ite(BOARD_TYPE_G = BICEP_C, 2, 3)-1 downto 0);
      feResetL   : out slv(ite(BOARD_TYPE_G = BICEP_C, 2, 3)-1 downto 0);
      feLdacL    : out slv(ite(BOARD_TYPE_G = BICEP_C, 2, 3)-1 downto 0);
      tesSclk    : out sl;
      tesMosi    : out sl;
      tesLdacL   : out sl;
      tesCsL     : out slv(7 downto 0);
      tesDelatch : out slv(7 downto 0));
end entity DacEnginesTb;

architecture rtl of DacEnginesTb is

   signal wm           : AxiLiteWriteMasterType := AXI_LITE_WRITE_MASTER_INIT_C;
   signal ws           : AxiLiteWriteSlaveType;
   signal rm           : AxiLiteReadMasterType := AXI_LITE_READ_MASTER_INIT_C;
   signal rs           : AxiLiteReadSlaveType;
   signal dacInitRequest : sl;
   signal dacOutputEnable : sl;
   signal timingData   : LocalTimingType := LOCAL_TIMING_INIT_C;
   signal writeMasters : AxiLiteWriteMasterArray(2 downto 0);
   signal writeSlaves  : AxiLiteWriteSlaveArray(2 downto 0);
   signal readMasters  : AxiLiteReadMasterArray(2 downto 0);
   signal readSlaves   : AxiLiteReadSlaveArray(2 downto 0);

begin

   timingData.running      <= running;
   timingData.stageNextRow <= stageNextRow;
   timingData.rowStrobe    <= rowStrobe;
   wm.awaddr               <= s_axi_awaddr;
   wm.awvalid              <= s_axi_awvalid;
   s_axi_awready           <= ws.awready;
   wm.wdata                <= s_axi_wdata;
   wm.wstrb                <= s_axi_wstrb;
   wm.wvalid               <= s_axi_wvalid;
   s_axi_wready            <= ws.wready;
   s_axi_bresp             <= ws.bresp;
   s_axi_bvalid            <= ws.bvalid;
   wm.bready               <= s_axi_bready;
   rm.araddr               <= s_axi_araddr;
   rm.arvalid              <= s_axi_arvalid;
   s_axi_arready           <= rs.arready;
   s_axi_rdata             <= rs.rdata;
   s_axi_rresp             <= rs.rresp;
   s_axi_rvalid            <= rs.rvalid;
   rm.rready               <= s_axi_rready;

   -- Board-equivalent CDC and legacy delay drive the parallel DAC engines.
   GEN_BICEP_DAC_CONTROLS : if BOARD_TYPE_G = BICEP_C generate
      U_DacControlSync : entity surf.SynchronizerVector
         generic map (
            TPD_G   => 1 ns,
            WIDTH_G => 2)
         port map (
            clk        => timingClk,         -- [in]
            rst        => rst,               -- [in]
            dataIn(0)  => initRequest,       -- [in]
            dataIn(1)  => outputEnable,      -- [in]
            dataOut(0) => dacInitRequest,    -- [out]
            dataOut(1) => dacOutputEnable);  -- [out]
   end generate GEN_BICEP_DAC_CONTROLS;

   -- Legacy initialization repeats after timing reset; normal outputs stay enabled.
   GEN_REV1_DAC_CONTROLS : if BOARD_TYPE_G = REV1_C generate
      U_DacInitDelay : entity surf.PwrUpRst
         generic map (
            TPD_G          => 1 ns,
            SIM_SPEEDUP_G  => true,
            DURATION_G     => 250000000,  -- 2 seconds at 125 MHz
            OUT_POLARITY_G => '0')
         port map (
            clk    => timingClk,        -- [in]
            arst   => rst,              -- [in]
            rstOut => dacInitRequest);  -- [out]
      dacOutputEnable <= '1';
   end generate GEN_REV1_DAC_CONTROLS;

   U_Fast : entity warm_tdm.FastDacDriver
      generic map (
         INIT_FROM_RAM_G => BOARD_TYPE_G = REV1_C,
         SEPARATE_SEL_G  => BOARD_TYPE_G = BICEP_C)
      port map (
         timingRxClk125  => timingClk,                     -- [in]
         timingRxRst125  => rst,                           -- [in]
         timingRxData    => timingData,                    -- [in]
         initRequest     => dacInitRequest,                -- [in]
         outputEnable    => dacOutputEnable,               -- [in]
         initDone        => done(0),                       -- [out]
         initIdle        => parallelIdle(0),               -- [out]
         dacOut          => open,                          -- [out]
         dacDb           => fastDb,                        -- [out]
         dacWrt          => fastWrt,                       -- [out]
         dacClk          => fastClk,                       -- [out]
         dacSel          => fastSel,                       -- [out]
         axilClk         => clk,                           -- [in]
         axilRst         => rst,                           -- [in]
         axilWriteMaster => AXI_LITE_WRITE_MASTER_INIT_C,  -- [in]
         axilWriteSlave  => open,                          -- [out]
         axilReadMaster  => AXI_LITE_READ_MASTER_INIT_C,   -- [in]
         axilReadSlave   => open);                         -- [out]
   U_Row : entity warm_tdm.RowDacDriver
      generic map (
         ROW_DAC_MAP_G  => rowDacChannels(BOARD_TYPE_G),
         SEPARATE_SEL_G => BOARD_TYPE_G = BICEP_C)
      port map (
         timingRxClk125  => timingClk,                     -- [in]
         timingRxRst125  => rst,                           -- [in]
         timingRxData    => timingData,                    -- [in]
         initRequest     => dacInitRequest,                -- [in]
         outputEnable    => dacOutputEnable,               -- [in]
         initDone        => done(1),                       -- [out]
         initIdle        => parallelIdle(1),               -- [out]
         dacDb           => rowDb,                         -- [out]
         dacWrt          => rowWrt,                        -- [out]
         dacClk          => rowClk,                        -- [out]
         dacSel          => rowSel,                        -- [out]
         axilClk         => clk,                           -- [in]
         axilRst         => rst,                           -- [in]
         axilWriteMaster => AXI_LITE_WRITE_MASTER_INIT_C,  -- [in]
         axilWriteSlave  => open,                          -- [out]
         axilReadMaster  => AXI_LITE_READ_MASTER_INIT_C,   -- [in]
         axilReadSlave   => open);                         -- [out]
   -- Test addresses: FE SPI 0x0000, TES controls 0x1000, TES SPI 0x2000.
   U_Crossbar : entity surf.AxiLiteCrossbar
      generic map (
         NUM_SLAVE_SLOTS_G  => 1,
         NUM_MASTER_SLOTS_G => 3,
         MASTERS_CONFIG_G   => genAxiLiteConfig(3, X"00000000", 16, 12))
      port map (
         axiClk              => clk,           -- [in]
         axiClkRst           => rst,           -- [in]
         sAxiWriteMasters(0) => wm,            -- [in]
         sAxiWriteSlaves(0)  => ws,            -- [out]
         sAxiReadMasters(0)  => rm,            -- [in]
         sAxiReadSlaves(0)   => rs,            -- [out]
         mAxiWriteMasters    => writeMasters,  -- [out]
         mAxiWriteSlaves     => writeSlaves,   -- [in]
         mAxiReadMasters     => readMasters,   -- [out]
         mAxiReadSlaves      => readSlaves);   -- [in]
   U_FeSpi : entity warm_tdm.FeSpi
      generic map (
         AUTO_INIT_G         => BOARD_TYPE_G = BICEP_C,
         FE_DAC_CHIPS_G      => ite(BOARD_TYPE_G = BICEP_C, 2, 3),
         RESET_WAIT_CYCLES_G => 16,
         SPI_SCLK_PERIOD_G   => 100.0E-9)
      port map (
         axilClk             => clk,              -- [in]
         axilRst             => rst,              -- [in]
         initRequest         => initRequest,      -- [in]
         outputEnable        => outputEnable,     -- [in]
         initDone            => done(2),          -- [out]
         initIdle            => idle,             -- [out]
         initError           => error,            -- [out]
         feAxilWriteMaster   => writeMasters(0),  -- [in]
         feAxilWriteSlave    => writeSlaves(0),   -- [out]
         feAxilReadMaster    => readMasters(0),   -- [in]
         feAxilReadSlave     => readSlaves(0),    -- [out]
         ctrlAxilWriteMaster => writeMasters(1),  -- [in]
         ctrlAxilWriteSlave  => writeSlaves(1),   -- [out]
         ctrlAxilReadMaster  => readMasters(1),   -- [in]
         ctrlAxilReadSlave   => readSlaves(1),    -- [out]
         tesAxilWriteMaster  => writeMasters(2),  -- [in]
         tesAxilWriteSlave   => writeSlaves(2),   -- [out]
         tesAxilReadMaster   => readMasters(2),   -- [in]
         tesAxilReadSlave    => readSlaves(2),    -- [out]
         feDacSclk           => feSclk,           -- [out]
         feDacMiso           => '0',              -- [in]
         feDacMosi           => feMosi,           -- [out]
         feDacSyncB          => feCsL,            -- [out]
         feDacResetB         => feResetL,         -- [out]
         feDacLdacB          => feLdacL,          -- [out]
         tesDacSclk          => tesSclk,          -- [out]
         tesDacDin           => tesMosi,          -- [out]
         tesDacCsL           => tesCsL,           -- [out]
         tesDacLdacL         => tesLdacL,         -- [out]
         tesDelatch          => tesDelatch);      -- [out]

end architecture rtl;
