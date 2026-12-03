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

-- Real AXI crossbar, CDC and inferred RowMap/Fas RAMs; observe DAC pins.
entity RowDacMappingTb is
   generic (
      BOARD_TYPE_G : WarmTdmBoardType := REV1_C);
   port (
      clk             : in  sl;
      timingClk       : in  sl;
      rst             : in  sl;
      initRequest     : in  sl;
      outputEnable    : in  sl;
      initDone        : out sl;
      initIdle        : out sl;
      running         : in  sl;
      startRun        : in  sl;
      stageNextRow    : in  sl;
      rowStrobe       : in  sl;
      logicalRow      : in  slv(7 downto 0);
      nextLogicalRow  : in  slv(7 downto 0);
      dacDb           : out slv(13 downto 0);
      dacWrt          : out slv(15 downto 0);
      dacSel          : out slv(15 downto 0);
      dacClk          : out slv(15 downto 0);
      s_axi_awaddr    : in  slv(31 downto 0);
      s_axi_awvalid   : in  sl;
      s_axi_awready   : out sl;
      s_axi_wdata     : in  slv(31 downto 0);
      s_axi_wstrb     : in  slv(3 downto 0);
      s_axi_wvalid    : in  sl;
      s_axi_wready    : out sl;
      s_axi_bresp     : out slv(1 downto 0);
      s_axi_bvalid    : out sl;
      s_axi_bready    : in  sl;
      s_axi_araddr    : in  slv(31 downto 0);
      s_axi_arvalid   : in  sl;
      s_axi_arready   : out sl;
      s_axi_rdata     : out slv(31 downto 0);
      s_axi_rresp     : out slv(1 downto 0);
      s_axi_rvalid    : out sl;
      s_axi_rready    : in  sl);
end entity RowDacMappingTb;

architecture rtl of RowDacMappingTb is
   signal wm : AxiLiteWriteMasterType := AXI_LITE_WRITE_MASTER_INIT_C;
   signal ws : AxiLiteWriteSlaveType;
   signal rm : AxiLiteReadMasterType := AXI_LITE_READ_MASTER_INIT_C;
   signal rs : AxiLiteReadSlaveType;
   signal timingData : LocalTimingType := LOCAL_TIMING_INIT_C;

begin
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


   timingData.running        <= running;
   timingData.startRun       <= startRun;
   timingData.stageNextRow   <= stageNextRow;
   timingData.rowStrobe      <= rowStrobe;
   timingData.logicalRow     <= logicalRow;
   timingData.nextLogicalRow <= nextLogicalRow;

   U_Row : entity warm_tdm.RowDacDriver
      generic map (
         ROW_DAC_MAP_G   => rowDacChannels(BOARD_TYPE_G),
         SEPARATE_SEL_G  => BOARD_TYPE_G = BICEP_C,
         ROW_ADDR_BITS_G => 7)
      port map (
         timingRxClk125  => timingClk,
         timingRxRst125  => rst,
         timingRxData    => timingData,
         initRequest     => initRequest,
         outputEnable    => outputEnable,
         initDone        => initDone,
         initIdle        => initIdle,
         dacDb           => dacDb,
         dacWrt          => dacWrt,
         dacSel          => dacSel,
         dacClk          => dacClk,
         dacReset        => open,
         axilClk         => clk,
         axilRst         => rst,
         axilWriteMaster => wm,
         axilWriteSlave  => ws,
         axilReadMaster  => rm,
         axilReadSlave   => rs);
end architecture rtl;
