-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Thin carrier fixture; flatten interfaces for cocotb stimulus.
-- Static wiring exposes production modules without modeling analog behavior.
-------------------------------------------------------------------------------
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Fixture only: flatten production interfaces for independent Python stimulus.
library ieee;
use ieee.std_logic_1164.all;
library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;
library warm_tdm;
use warm_tdm.WarmTdmPkg.all;

entity BoardSupportTb is
   generic (
      BOARD_TYPE_G           : WarmTdmBoardType        := REV1_C;
      INVALID_MAP_G : natural := 0);
   port (
      -- AXI clock domain; rst also resets the power-sync clock domain
      clk           : in  sl;
      rst           : in  sl;
      initIdle      : in  sl;
      initDone      : in  sl;
      initError     : in  sl;
      initRequest   : out sl;
      dacEnable     : out sl;
      boardId       : in  slv(2 downto 0);
      anaPwrEn      : out sl;
      ampPdB        : out slv(7 downto 0);
      groupId       : out slv(7 downto 0);
      filterEn      : out slv(7 downto 0);
      cfgA          : in  slv(1 downto 0);
      cfgB          : in  slv(1 downto 0);
      cfgC          : in  slv(1 downto 0);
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

      -- Power-sync clock domain; shared rst declared above
      powerClk  : in  sl;
      pulse     : in  sl;
      powerOut  : out slv(2 downto 0);
      powerIdle : out sl;

      -- Asynchronous physical inputs and wiring observations
      locked     : in  sl;
      tempAlertL : in  sl;
      railGood   : in  slv(10 downto 0);
      thermP     : in  slv(7 downto 0);
      thermN     : in  slv(7 downto 0);
      auxP       : out slv(15 downto 0);
      auxN       : out slv(15 downto 0));
end entity BoardSupportTb;

architecture rtl of BoardSupportTb is

   signal wm      : AxiLiteWriteMasterType := AXI_LITE_WRITE_MASTER_INIT_C;
   signal ws      : AxiLiteWriteSlaveType;
   signal rm      : AxiLiteReadMasterType := AXI_LITE_READ_MASTER_INIT_C;
   signal rs      : AxiLiteReadSlaveType;
   signal config  : WarmTdmConfigType;
   signal request : WarmTdmStartupRequestType;
   signal status  : WarmTdmStartupStatusType;
   function localChannels return IntegerArray is
      variable ret : IntegerArray(5 downto 0) := localXadcChannels(BOARD_TYPE_G);
   begin
      if INVALID_MAP_G = 1 then
         ret(0) := ret(1);
      end if;
      if INVALID_MAP_G = 2 then
         ret(0) := 16;
      end if;
      return ret;
   end function;

begin

   wm.awaddr     <= s_axi_awaddr;
   wm.awvalid    <= s_axi_awvalid;
   s_axi_awready <= ws.awready;
   wm.wdata      <= s_axi_wdata;
   wm.wstrb      <= s_axi_wstrb;
   wm.wvalid     <= s_axi_wvalid;
   s_axi_wready  <= ws.wready;
   s_axi_bresp   <= ws.bresp;
   s_axi_bvalid  <= ws.bvalid;
   wm.bready     <= s_axi_bready;
   rm.araddr     <= s_axi_araddr;
   rm.arvalid    <= s_axi_arvalid;
   s_axi_arready <= rs.arready;
   s_axi_rdata   <= rs.rdata;
   s_axi_rresp   <= rs.rresp;
   s_axi_rvalid  <= rs.rvalid;
   rm.rready     <= s_axi_rready;
   initRequest   <= config.dacInit;
   dacEnable     <= config.dacEnable;
   anaPwrEn      <= config.anaPwrEn;
   ampPdB        <= config.ampPdB;
   groupId       <= config.groupId;
   filterEn      <= config.adcFilterEn;
   U_Config : entity warm_tdm.WarmTdmConfig
      generic map (
         BOARD_TYPE_G => BOARD_TYPE_G)
      port map (
         axilClk         => clk,         -- [in]
         axilRst         => rst,         -- [in]
         axilWriteMaster => wm,          -- [in]
         axilWriteSlave  => ws,          -- [out]
         axilReadMaster  => rm,          -- [in]
         axilReadSlave   => rs,          -- [out]
         tempAlertL      => tempAlertL,  -- [in]
         startupRequest  => request,     -- [out]
         startupStatus   => status,        -- [in]
         boardId         => boardId,     -- [in]
         config          => config);     -- [out]
   U_Startup : entity warm_tdm.WarmTdmBoardStartup
      generic map (
         RAIL_QUALIFIED_G => BOARD_TYPE_G = BICEP_C,
         SIMULATION_G     => true)
      port map (
         axilClk      => clk,         -- [in]
         axilRst      => rst,         -- [in]
         request      => request,     -- [in]
         status       => status,      -- [out]
         timingLocked => locked,      -- [in]
         railGood     => railGood,    -- [in]
         initIdle     => initIdle,    -- [in]
         initDone     => initDone,    -- [in]
         initError    => initError);  -- [in]
   U_Power : entity warm_tdm.WarmTdmPowerSync
      generic map (
         BOARD_TYPE_G => BOARD_TYPE_G)
      port map (
         clk       => powerClk,      -- [in]
         rst       => rst,           -- [in]
         syncPulse => pulse,         -- [in]
         cfgA      => cfgA,          -- [in]
         cfgB      => cfgB,          -- [in]
         cfgC      => cfgC,          -- [in]
         idle      => powerIdle,     -- [out]
         pwrSyncA  => powerOut(0),   -- [out]
         pwrSyncB  => powerOut(1),   -- [out]
         pwrSyncC  => powerOut(2));  -- [out]
   U_Xadc : entity warm_tdm.WarmTdmXadcWiring
      generic map (
         LOC_XADC_AUX_CHANS_G => localChannels,
         FE_XADC_AUX_CHANS_G  => frontEndXadcChannels(BOARD_TYPE_G))
      port map (
         localThermistorP => thermP(5 downto 0),  -- [in]
         localThermistorN => thermN(5 downto 0),  -- [in]
         feThermistorP    => thermP(7 downto 6),  -- [in]
         feThermistorN    => thermN(7 downto 6),  -- [in]
         vAuxP            => auxP,                -- [out]
         vAuxN            => auxN);               -- [out]

end architecture rtl;
