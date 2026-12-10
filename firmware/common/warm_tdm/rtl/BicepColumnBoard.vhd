-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Description: BICEP physical interface over the shared board application.
-- Native P/N timing pins carry the reversed RX clock pair; the receiver PLL
-- compensates its polarity. DAC initialization is rail-qualified;
-- outputs require explicit enable after initialization. Not a qualified bench image.
-- This wrapper contains only static pin wiring and deliberate constant tie-offs.
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.

library ieee;
use ieee.std_logic_1164.all;
library surf;
use surf.StdRtlPkg.all;
library warm_tdm;
use warm_tdm.WarmTdmPkg.all;

entity BicepColumnBoard is
   generic (
      TPD_G                   : time                  := 1 ns;
      -- Reworked C00 default; bits 2:0 = C/B/A.
      PWR_SYNC_INIT_G         : slv(2 downto 0)       := "110";
      TIMING_RX_CLK_INVERT_G  : boolean               := true;
      SIMULATION_G            : boolean               := false;
      SIMULATE_PGP_G          : boolean               := true;
      SIM_PGP_PORT_NUM_G      : integer               := 0;
      SIM_ETH_SRP_PORT_NUM_G  : integer               := 8000;
      SIM_ETH_DATA_PORT_NUM_G : integer               := 9000;
      BUILD_INFO_G            : BuildInfoType;
      RING_ADDR_0_G           : boolean               := false;
      ETH_10G_G               : boolean               := false;
      GEN_ADC_FILTER_G        : boolean               := false;
      GEN_PID_DEBUG_G         : boolean               := false;
      RSSI_WINDOW_ADDR_SIZE_G : positive              := 2;
      ROW_ADDR_BITS_G         : integer range 3 to 8  := 7;
      USE_FLOAT_PID_G         : boolean               := false;
      DHCP_G                  : boolean               := false;
      IP_ADDR_G               : slv(31 downto 0)      := x"0B03A8C0";
      MAC_ADDR_G              : slv(47 downto 0)      := x"0B_00_16_56_00_08");
   port (
      gtRefClk0P         : in    sl;
      gtRefClk0N         : in    sl;
      gtRefClk1P         : in    sl;
      gtRefClk1N         : in    sl;
      pgpTxP             : out   slv(0 downto 0);
      pgpTxN             : out   slv(0 downto 0);
      pgpRxP             : in    slv(0 downto 0);
      pgpRxN             : in    slv(0 downto 0);
      sfp0TxP            : out   slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
      sfp0TxN            : out   slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
      sfp0RxP            : in    slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
      sfp0RxN            : in    slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
      timingRxClkP       : in    sl;
      timingRxClkN       : in    sl;
      timingRxDataP      : in    sl;
      timingRxDataN      : in    sl;
      timingTxClkP       : out   sl;
      timingTxClkN       : out   sl;
      timingTxDataP      : out   sl;
      timingTxDataN      : out   sl;
      xbarDataSel        : out   slv(1 downto 0)  := ite(RING_ADDR_0_G, "11", "00");
      xbarClkSel         : out   slv(1 downto 0)  := ite(RING_ADDR_0_G, "11", "00");
      xbarMgtSel         : out   slv(1 downto 0)  := ite(RING_ADDR_0_G, "11", "00");
      xbarTimingSel      : out   slv(1 downto 0)  := ite(RING_ADDR_0_G, "11", "00");
      ampPdB             : out   slv(7 downto 0)  := (others => '0');
      bootCsL            : out   sl;
      bootMosi           : out   sl;
      bootMiso           : in    sl;
      locScl             : inout sl;
      locSda             : inout sl;
      tempAlertL         : in    sl;
      pwrScl             : inout sl;
      pwrSda             : inout sl;
      anaPwrEn           : out   sl               := '0';
      pwrSyncA           : out   sl               := PWR_SYNC_INIT_G(0);
      pwrSyncB           : out   sl               := PWR_SYNC_INIT_G(1);
      pwrSyncC           : out   sl               := PWR_SYNC_INIT_G(2);
      sfpScl             : inout slv(1 downto 0);
      sfpSda             : inout slv(1 downto 0);
      railGood           : in    slv(10 downto 0) := (others => '0');
      lemoIn             : in    slv(1 downto 0);
      lemoOut            : out   slv(1 downto 0);
      leds               : out   slv(7 downto 0)  := "00000000";
      conRxGreenLed      : out   sl               := '1';
      conRxYellowLed     : out   sl               := '1';
      conTxGreenLed      : out   sl               := '1';
      conTxYellowLed     : out   sl               := '1';
      localThermistorP   : in    slv(5 downto 0);
      localThermistorN   : in    slv(5 downto 0);
      feThermistorP      : in    slv(1 downto 0);
      feThermistorN      : in    slv(1 downto 0);
      saFbDb             : out   slv(13 downto 0);
      saFbWrt            : out   slv(3 downto 0);
      saFbClk            : out   slv(3 downto 0);
      saFbSel            : out   slv(3 downto 0);
      saFbReset          : out   slv(3 downto 0);
      saFbSleep          : out   sl               := '1';
      sq1FbDb            : out   slv(13 downto 0);
      sq1FbWrt           : out   slv(3 downto 0);
      sq1FbClk           : out   slv(3 downto 0);
      sq1FbSel           : out   slv(3 downto 0);
      sq1FbReset         : out   slv(3 downto 0);
      sq1FbSleep         : out   sl               := '1';
      sq1BiasDb          : out   slv(13 downto 0);
      sq1BiasWrt         : out   slv(3 downto 0);
      sq1BiasClk         : out   slv(3 downto 0);
      sq1BiasSel         : out   slv(3 downto 0);
      sq1BiasReset       : out   slv(3 downto 0);
      sq1BiasSleep       : out   sl               := '1';
      auxDb              : out   slv(13 downto 0);
      auxWrt             : out   slv(3 downto 0);
      auxClk             : out   slv(3 downto 0);
      auxSel             : out   slv(3 downto 0);
      auxReset           : out   slv(3 downto 0);
      auxSleep           : out   sl               := '1';
      adcSclk            : out   sl;
      adcSdio            : inout sl;
      adcCsb             : out   sl;
      adcSync            : out   sl;
      adcPdwn            : out   sl               := '0';
      adcFClkP           : in    slv(1 downto 0);
      adcFClkN           : in    slv(1 downto 0);
      adcDClkP           : in    slv(1 downto 0);
      adcDClkN           : in    slv(1 downto 0);
      adcChP             : in    slv8Array(1 downto 0);
      adcChN             : in    slv8Array(1 downto 0);
      adcClkP            : out   sl;
      adcClkN            : out   sl;
      feDacSclk          : out   sl;
      feDacMosi          : out   sl;
      feDacMiso          : in    sl;
      feDacSyncB         : out   slv(1 downto 0)  := (others => '1');
      feDacLdacB         : out   slv(1 downto 0)  := (others => '1');
      feDacResetB        : out   slv(1 downto 0)  := (others => '0');
      tesDacSclk         : out   sl;
      tesDacDin          : out   sl;
      tesDacLdacL        : out   sl               := '0';
      tesDacCsL          : out   slv(7 downto 0);
      tesDelatch         : out   slv(7 downto 0)  := (others => '0'));
end entity BicepColumnBoard;

architecture rtl of BicepColumnBoard is

   signal dacSleep : slv(0 downto 0);
   signal pgpTxPInt : slv(1 downto 0);
   signal pgpTxNInt : slv(1 downto 0);
   signal sfp0TxPInt : sl;
   signal sfp0TxNInt : sl;
   signal sfp0RxPInt : sl;
   signal sfp0RxNInt : sl;

begin

   pgpTxP <= pgpTxPInt(0 downto 0);
   pgpTxN <= pgpTxNInt(0 downto 0);

   -- Null vectors remove the unused GT interface from follower targets.
   GEN_SFP : if RING_ADDR_0_G generate
      sfp0TxP(0) <= sfp0TxPInt;
      sfp0TxN(0) <= sfp0TxNInt;
      sfp0RxPInt <= sfp0RxP(0);
      sfp0RxNInt <= sfp0RxN(0);
   end generate GEN_SFP;

   GEN_NO_SFP : if not RING_ADDR_0_G generate
      sfp0RxPInt <= '0';
      sfp0RxNInt <= '0';
   end generate GEN_NO_SFP;

   saFbSleep <= dacSleep(0);
   sq1FbSleep <= dacSleep(0);
   sq1BiasSleep <= dacSleep(0);
   auxSleep <= dacSleep(0);
   lemoOut <= (others => '0');

   U_Application : entity warm_tdm.ColumnBoard
      generic map (
         PWR_SYNC_INIT_G         => PWR_SYNC_INIT_G,
         TPD_G                   => TPD_G,
         BOARD_TYPE_G                 => BICEP_C,
         TIMING_RX_CLK_INVERT_G  => TIMING_RX_CLK_INVERT_G,
         SIMULATION_G            => SIMULATION_G,
         SIMULATE_PGP_G          => SIMULATE_PGP_G,
         SIM_PGP_PORT_NUM_G      => SIM_PGP_PORT_NUM_G,
         SIM_ETH_SRP_PORT_NUM_G  => SIM_ETH_SRP_PORT_NUM_G,
         SIM_ETH_DATA_PORT_NUM_G => SIM_ETH_DATA_PORT_NUM_G,
         BUILD_INFO_G            => BUILD_INFO_G,
         RING_ADDR_0_G           => RING_ADDR_0_G,
         ETH_10G_G               => ETH_10G_G,
         ROW_ADDR_BITS_G         => ROW_ADDR_BITS_G,
         FE_DAC_CHIPS_G          => 2,
         USE_FLOAT_PID_G         => USE_FLOAT_PID_G,
         GEN_PID_DEBUG_G         => GEN_PID_DEBUG_G,
         GEN_ADC_FILTER_G        => GEN_ADC_FILTER_G,
         RSSI_WINDOW_ADDR_SIZE_G => RSSI_WINDOW_ADDR_SIZE_G,
         DHCP_G                  => DHCP_G,
         IP_ADDR_G               => IP_ADDR_G,
         MAC_ADDR_G              => MAC_ADDR_G)
      port map (
         gtRefClk0P                 => gtRefClk0P, -- [in]
         gtRefClk0N                 => gtRefClk0N, -- [in]
         gtRefClk1P                 => gtRefClk1P, -- [in]
         gtRefClk1N                 => gtRefClk1N, -- [in]
         pgpTxP                     => pgpTxPInt, -- [out]
         pgpTxN                     => pgpTxNInt, -- [out]
         pgpRxP(0)                  => pgpRxP(0), -- [in]
         pgpRxP(1)                  => '0', -- [in]
         pgpRxN(0)                  => pgpRxN(0), -- [in]
         pgpRxN(1)                  => '0', -- [in]
         xbarDataSel                => xbarDataSel, -- [out]
         xbarClkSel                 => xbarClkSel, -- [out]
         xbarMgtSel                 => xbarMgtSel, -- [out]
         xbarTimingSel              => xbarTimingSel, -- [out]
         timingRxClkP               => timingRxClkP, -- [in]
         timingRxClkN               => timingRxClkN, -- [in]
         timingRxDataP              => timingRxDataP, -- [in]
         timingRxDataN              => timingRxDataN, -- [in]
         timingTxClkP               => timingTxClkP, -- [out]
         timingTxClkN               => timingTxClkN, -- [out]
         timingTxDataP              => timingTxDataP, -- [out]
         timingTxDataN              => timingTxDataN, -- [out]
         sfp0TxP                    => sfp0TxPInt, -- [out]
         sfp0TxN                    => sfp0TxNInt, -- [out]
         sfp0RxP                    => sfp0RxPInt, -- [in]
         sfp0RxN                    => sfp0RxNInt, -- [in]
         bootCsL                    => bootCsL, -- [out]
         bootMosi                   => bootMosi, -- [out]
         bootMiso                   => bootMiso, -- [in]
         locScl                     => locScl, -- [inout]
         locSda                     => locSda, -- [inout]
         tempAlertL                 => tempAlertL, -- [in]
         dacSleep                  => dacSleep,
         railGood                   => railGood, -- [in]
         pwrScl                     => pwrScl, -- [inout]
         pwrSda                     => pwrSda, -- [inout]
         sfpScl                     => sfpScl, -- [inout]
         sfpSda                     => sfpSda, -- [inout]
         anaPwrEn                   => anaPwrEn, -- [out]
         pwrSyncA                   => pwrSyncA, -- [out]
         pwrSyncB                   => pwrSyncB, -- [out]
         pwrSyncC                   => pwrSyncC, -- [out]
         lemoIn                     => lemoIn, -- [in]
         lemoOut                    => open, -- [out]
         leds                       => leds, -- [out]
         conRxGreenLed              => conRxGreenLed, -- [out]
         conRxYellowLed             => conRxYellowLed, -- [out]
         conTxGreenLed              => conTxGreenLed, -- [out]
         conTxYellowLed             => conTxYellowLed, -- [out]
         localThermistorP           => localThermistorP, -- [in]
         localThermistorN           => localThermistorN, -- [in]
         ampPdB                     => ampPdB, -- [out]
         adcFClkP                   => adcFClkP, -- [in]
         adcFClkN                   => adcFClkN, -- [in]
         adcDClkP                   => adcDClkP, -- [in]
         adcDClkN                   => adcDClkN, -- [in]
         adcChP                     => adcChP, -- [in]
         adcChN                     => adcChN, -- [in]
         adcClkP                    => adcClkP, -- [out]
         adcClkN                    => adcClkN, -- [out]
         adcSclk                    => adcSclk, -- [out]
         adcSdio                    => adcSdio, -- [inout]
         adcCsb                     => adcCsb, -- [out]
         adcSync                    => adcSync, -- [out]
         adcPdwn                    => adcPdwn, -- [out]
         sq1BiasDb                  => sq1BiasDb, -- [out]
         sq1BiasWrt                 => sq1BiasWrt, -- [out]
         sq1BiasClk                 => sq1BiasClk, -- [out]
         sq1BiasSel                 => sq1BiasSel, -- [out]
         sq1BiasReset               => sq1BiasReset, -- [out]
         sq1FbDb                    => sq1FbDb, -- [out]
         sq1FbWrt                   => sq1FbWrt, -- [out]
         sq1FbClk                   => sq1FbClk, -- [out]
         sq1FbSel                   => sq1FbSel, -- [out]
         sq1FbReset                 => sq1FbReset, -- [out]
         saFbDb                     => saFbDb, -- [out]
         saFbWrt                    => saFbWrt, -- [out]
         saFbClk                    => saFbClk, -- [out]
         saFbSel                    => saFbSel, -- [out]
         saFbReset                  => saFbReset, -- [out]
         auxDb                      => auxDb, -- [out]
         auxWrt                     => auxWrt, -- [out]
         auxClk                     => auxClk, -- [out]
         auxSel                     => auxSel, -- [out]
         auxReset                   => auxReset, -- [out]
         feThermistorP              => feThermistorP, -- [in]
         feThermistorN              => feThermistorN, -- [in]
         tesDacSclk                 => tesDacSclk, -- [out]
         tesDacDin                  => tesDacDin, -- [out]
         tesDacLdacL                => tesDacLdacL, -- [out]
         tesDacCsL                  => tesDacCsL, -- [out]
         resetB                     => open, -- [out]
         fePwrSyncA                 => open, -- [out]
         fePwrSyncB                 => open, -- [out]
         feDacMosi                  => feDacMosi, -- [out]
         feDacMiso                  => feDacMiso, -- [in]
         feDacSclk                  => feDacSclk, -- [out]
         feDacSyncB                 => feDacSyncB, -- [out]
         feDacLdacB                 => feDacLdacB, -- [out]
         feDacResetB                => feDacResetB, -- [out]
         tesDelatch                 => tesDelatch); -- [out]

end architecture rtl;
