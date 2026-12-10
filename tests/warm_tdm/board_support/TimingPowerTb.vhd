-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Flatten the production TimingTx register bank and power outputs.
-- The isolated runner supplies ideal clocks and excludes the serial PHY,
-- frequency measurement, CDC transport and row-order RAM from this fixture.
-------------------------------------------------------------------------------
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

entity TimingPowerTb is
   generic (
      BOARD_TYPE_G            : WarmTdmBoardType        := REV1_C;
      PWR_SYNC_INIT_VALUE_G   : natural range 0 to 7    := ite(BOARD_TYPE_G = BICEP_C, 6, 4));
   port (
      clk           : in  sl;
      rst           : in  sl;
      timingRst     : in  sl;
      powerOut      : out slv(2 downto 0);
      s_axi_awaddr : in slv(31 downto 0);
      s_axi_awvalid : in sl;
      s_axi_awready : out sl;
      s_axi_wdata : in slv(31 downto 0);
      s_axi_wstrb : in slv(3 downto 0);
      s_axi_wvalid : in sl;
      s_axi_wready : out sl;
      s_axi_bresp : out slv(1 downto 0);
      s_axi_bvalid : out sl;
      s_axi_bready : in sl;
      s_axi_araddr : in slv(31 downto 0);
      s_axi_arvalid : in sl;
      s_axi_arready : out sl;
      s_axi_rdata : out slv(31 downto 0);
      s_axi_rresp : out slv(1 downto 0);
      s_axi_rvalid : out sl;
      s_axi_rready : in sl);
end entity TimingPowerTb;

architecture rtl of TimingPowerTb is
   signal wm : AxiLiteWriteMasterType := AXI_LITE_WRITE_MASTER_INIT_C;
   signal ws : AxiLiteWriteSlaveType;
   signal rm : AxiLiteReadMasterType := AXI_LITE_READ_MASTER_INIT_C;
   signal rs : AxiLiteReadSlaveType;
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
   U_DUT : entity warm_tdm.TimingTx
      generic map (
         BOARD_TYPE_G      => BOARD_TYPE_G,
         PWR_SYNC_INIT_G    => toSlv(PWR_SYNC_INIT_VALUE_G, 3),
         SIMULATION_G => true)
      port map (
         timingRefClk    => clk,                         -- [in]
         timingRefRst    => timingRst,                   -- [in]
         xbarDataSel     => open,                        -- [out]
         xbarClkSel      => open,                        -- [out]
         xbarMgtSel      => open,                        -- [out]
         xbarTimingSel   => open,                        -- [out]
         timingTxClkP    => open,                        -- [out]
         timingTxClkN    => open,                        -- [out]
         timingTxDataP   => open,                        -- [out]
         timingTxDataN   => open,                        -- [out]
         pwrSyncA        => powerOut(0),                 -- [out]
         pwrSyncB        => powerOut(1),                 -- [out]
         pwrSyncC        => powerOut(2),                 -- [out]
         axilClk         => clk,                         -- [in]
         axilRst         => rst,                         -- [in]
         axilWriteMaster => wm,                          -- [in]
         axilWriteSlave  => ws,                          -- [out]
         axilReadMaster  => rm,                          -- [in]
         axilReadSlave   => rs);                         -- [out]
end architecture rtl;
