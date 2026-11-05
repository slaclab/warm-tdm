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
use warm_tdm.TimingPkg.all;
entity DacEnginesTb is
   generic (BICEP_G : boolean := true);
   port (
      clk, timingClk, rst, initRequest, outputEnable : in sl;
      done : out slv(2 downto 0);
      idle : out sl;
      parallelIdle : out slv(1 downto 0);
      error : out sl;
      fastDb, rowDb : out slv(13 downto 0);
      fastWrt, fastSel, fastClk : out slv(3 downto 0);
      rowWrt, rowSel, rowClk : out slv(15 downto 0);
      feSclk, feMosi : out sl;
      feCsL, feResetL, feLdacL : out slv(ite(BICEP_G, 2, 3)-1 downto 0);
      tesSclk, tesMosi, tesLdacL : out sl;
      tesCsL, tesDelatch : out slv(7 downto 0);
      s_axi_awaddr : in slv(31 downto 0 );
      s_axi_awvalid : in sl;
      s_axi_awready : out sl;
      s_axi_wdata : in slv(31 downto 0 );
      s_axi_wstrb : in slv(3 downto 0 );
      s_axi_wvalid : in sl;
      s_axi_wready : out sl;
      s_axi_bresp : out slv(1 downto 0 );
      s_axi_bvalid : out sl;
      s_axi_bready : in sl;
      s_axi_araddr : in slv(31 downto 0 );
      s_axi_arvalid : in sl;
      s_axi_arready : out sl;
      s_axi_rdata : out slv(31 downto 0 );
      s_axi_rresp : out slv(1 downto 0 );
      s_axi_rvalid : out sl;
      s_axi_rready : in sl );

end entity;
architecture rtl of DacEnginesTb is
   signal wm : AxiLiteWriteMasterType := AXI_LITE_WRITE_MASTER_INIT_C;
   signal ws : AxiLiteWriteSlaveType;
   signal rm : AxiLiteReadMasterType := AXI_LITE_READ_MASTER_INIT_C;
   signal rs : AxiLiteReadSlaveType;
   signal controls : slv(1 downto 0);
   signal writeMasters : AxiLiteWriteMasterArray(2 downto 0);
   signal writeSlaves : AxiLiteWriteSlaveArray(2 downto 0);
   signal readMasters : AxiLiteReadMasterArray(2 downto 0);
   signal readSlaves : AxiLiteReadSlaveArray(2 downto 0);
begin
   wm.awaddr <= s_axi_awaddr;
   wm.awvalid <= s_axi_awvalid;
   s_axi_awready <= ws.awready;
   wm.wdata <= s_axi_wdata;
   wm.wstrb <= s_axi_wstrb;
   wm.wvalid <= s_axi_wvalid;
   s_axi_wready <= ws.wready;
   s_axi_bresp <= ws.bresp;
   s_axi_bvalid <= ws.bvalid;
   wm.bready <= s_axi_bready;
   rm.araddr <= s_axi_araddr;
   rm.arvalid <= s_axi_arvalid;
   s_axi_arready <= rs.arready;
   s_axi_rdata <= rs.rdata;
   s_axi_rresp <= rs.rresp;
   s_axi_rvalid <= rs.rvalid;
   rm.rready <= s_axi_rready;

   U_Controls : entity surf.SynchronizerVector
      generic map (WIDTH_G => 2)
      port map (clk => timingClk, rst => rst, dataIn(0) => initRequest,
                dataIn(1) => outputEnable, dataOut => controls);
   U_Fast : entity warm_tdm.FastDacDriver
      generic map (BICEP_G => BICEP_G, SIMULATION_G => true)
      port map (
         timingRxClk125 => timingClk, timingRxRst125 => rst,
         timingRxData => LOCAL_TIMING_INIT_C,
         initRequest => controls(0), outputEnable => controls(1), initDone => done(0), initIdle => parallelIdle(0),
         dacOut => open, dacDb => fastDb, dacWrt => fastWrt, dacClk => fastClk, dacSel => fastSel,
         axilClk => clk, axilRst => rst,
         axilWriteMaster => AXI_LITE_WRITE_MASTER_INIT_C, axilWriteSlave => open,
         axilReadMaster => AXI_LITE_READ_MASTER_INIT_C, axilReadSlave => open);
   U_Row : entity warm_tdm.RowDacDriver
      generic map (BICEP_G => BICEP_G, SIMULATION_G => true)
      port map (
         timingRxClk125 => timingClk, timingRxRst125 => rst,
         timingRxData => LOCAL_TIMING_INIT_C,
         initRequest => controls(0), outputEnable => controls(1), initDone => done(1), initIdle => parallelIdle(1),
         dacDb => rowDb, dacWrt => rowWrt, dacClk => rowClk, dacSel => rowSel,
         axilClk => clk, axilRst => rst,
         axilWriteMaster => AXI_LITE_WRITE_MASTER_INIT_C, axilWriteSlave => open,
         axilReadMaster => AXI_LITE_READ_MASTER_INIT_C, axilReadSlave => open);
   -- Test addresses: FE SPI 0x0000, TES controls 0x1000, TES SPI 0x2000.
   U_Crossbar : entity surf.AxiLiteCrossbar
      generic map (
         NUM_SLAVE_SLOTS_G => 1, NUM_MASTER_SLOTS_G => 3,
         MASTERS_CONFIG_G => genAxiLiteConfig(3, X"00000000", 16, 12))
      port map (
         axiClk => clk, axiClkRst => rst,
         sAxiWriteMasters(0) => wm, sAxiWriteSlaves(0) => ws,
         sAxiReadMasters(0) => rm, sAxiReadSlaves(0) => rs,
         mAxiWriteMasters => writeMasters, mAxiWriteSlaves => writeSlaves,
         mAxiReadMasters => readMasters, mAxiReadSlaves => readSlaves);
   U_FeSpi : entity warm_tdm.FeSpi
      generic map (
         BICEP_G => BICEP_G, FE_DAC_CHIPS_G => ite(BICEP_G, 2, 3),
         RESET_WAIT_CYCLES_G => 16, SPI_SCLK_PERIOD_G => 100.0e-9)
      port map (
         axilClk => clk, axilRst => rst,
         initRequest => initRequest, outputEnable => outputEnable,
         initDone => done(2), initIdle => idle, initError => error,
         feAxilWriteMaster => writeMasters(0), feAxilWriteSlave => writeSlaves(0),
         feAxilReadMaster => readMasters(0), feAxilReadSlave => readSlaves(0),
         ctrlAxilWriteMaster => writeMasters(1), ctrlAxilWriteSlave => writeSlaves(1),
         ctrlAxilReadMaster => readMasters(1), ctrlAxilReadSlave => readSlaves(1),
         tesAxilWriteMaster => writeMasters(2), tesAxilWriteSlave => writeSlaves(2),
         tesAxilReadMaster => readMasters(2), tesAxilReadSlave => readSlaves(2),
         feDacSclk => feSclk, feDacMiso => '0', feDacMosi => feMosi,
         feDacSyncB => feCsL, feDacResetB => feResetL, feDacLdacB => feLdacL,
         tesDacSclk => tesSclk, tesDacDin => tesMosi, tesDacCsL => tesCsL,
         tesDacLdacL => tesLdacL, tesDelatch => tesDelatch);
end architecture;
