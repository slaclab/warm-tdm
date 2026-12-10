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

entity BicepRowBoard is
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
      ROW_ADDR_BITS_G         : integer range 3 to 8  := 7);
   port (
      gtRefClk0P         : in    sl;
      gtRefClk0N         : in    sl;
      gtRefClk1P         : in    sl;
      gtRefClk1N         : in    sl;
      pgpTxP             : out   slv(0 downto 0);
      pgpTxN             : out   slv(0 downto 0);
      pgpRxP             : in    slv(0 downto 0);
      pgpRxN             : in    slv(0 downto 0);
      timingRxClkP       : in    sl;
      timingRxClkN       : in    sl;
      timingRxDataP      : in    sl;
      timingRxDataN      : in    sl;
      timingTxClkP       : out   sl;
      timingTxClkN       : out   sl;
      timingTxDataP      : out   sl;
      timingTxDataN      : out   sl;
      xbarDataSel        : out   slv(1 downto 0)  := "00";
      xbarClkSel         : out   slv(1 downto 0)  := "00";
      xbarMgtSel         : out   slv(1 downto 0)  := "00";
      xbarTimingSel      : out   slv(1 downto 0)  := "00";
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
      adcPdwn            : out   sl               := '1');
end entity BicepRowBoard;

architecture rtl of BicepRowBoard is

   signal dacSleep : slv(0 downto 0);
   signal pgpTxPInt : slv(1 downto 0);
   signal pgpTxNInt : slv(1 downto 0);

begin

   pgpTxP <= pgpTxPInt(0 downto 0);
   pgpTxN <= pgpTxNInt(0 downto 0);

   saFbSleep <= dacSleep(0);
   sq1FbSleep <= dacSleep(0);
   sq1BiasSleep <= dacSleep(0);
   auxSleep <= dacSleep(0);
   lemoOut <= (others => '0');
   adcPdwn <= '1';

   U_Application : entity warm_tdm.RowBoard
      generic map (
         PWR_SYNC_INIT_G         => PWR_SYNC_INIT_G,
         TPD_G                  => TPD_G,
         BOARD_TYPE_G                => BICEP_C,
         TIMING_RX_CLK_INVERT_G => TIMING_RX_CLK_INVERT_G,
         SIMULATION_G           => SIMULATION_G,
         SIMULATE_PGP_G         => SIMULATE_PGP_G,
         SIM_PGP_PORT_NUM_G      => SIM_PGP_PORT_NUM_G,
         SIM_ETH_SRP_PORT_NUM_G  => SIM_ETH_SRP_PORT_NUM_G,
         SIM_ETH_DATA_PORT_NUM_G => SIM_ETH_DATA_PORT_NUM_G,
         BUILD_INFO_G           => BUILD_INFO_G,
         RING_ADDR_0_G          => false,
         ETH_10G_G              => false,
         ROW_ADDR_BITS_G        => ROW_ADDR_BITS_G)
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
         sfp0TxP                    => open, -- [out]
         sfp0TxN                    => open, -- [out]
         sfp0RxP                    => '0', -- [in]
         sfp0RxN                    => '0', -- [in]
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
         adcSclk                    => open, -- [out]
         adcSdio                    => open, -- [inout]
         adcCsb                     => open, -- [out]
         adcSync                    => open, -- [out]
         adcPdwn                    => open, -- [out]
         dacDb0                     => saFbDb, -- [out]
         dacDb1                     => sq1FbDb, -- [out]
         dacDb2                     => sq1BiasDb, -- [out]
         dacDb3                     => auxDb, -- [out]
         dacWrt(3 downto 0)         => saFbWrt, -- [out]
         dacWrt(7 downto 4)         => sq1FbWrt, -- [out]
         dacWrt(11 downto 8)        => sq1BiasWrt, -- [out]
         dacWrt(15 downto 12)       => auxWrt, -- [out]
         dacClk(3 downto 0)         => saFbClk, -- [out]
         dacClk(7 downto 4)         => sq1FbClk, -- [out]
         dacClk(11 downto 8)        => sq1BiasClk, -- [out]
         dacClk(15 downto 12)       => auxClk, -- [out]
         dacSel(3 downto 0)         => saFbSel, -- [out]
         dacSel(7 downto 4)         => sq1FbSel, -- [out]
         dacSel(11 downto 8)        => sq1BiasSel, -- [out]
         dacSel(15 downto 12)       => auxSel, -- [out]
         dacReset(3 downto 0)       => saFbReset, -- [out]
         dacReset(7 downto 4)       => sq1FbReset, -- [out]
         dacReset(11 downto 8)      => sq1BiasReset, -- [out]
         dacReset(15 downto 12)     => auxReset, -- [out]
         feThermistorP              => feThermistorP, -- [in]
         feThermistorN              => feThermistorN, -- [in]
         feI2cScl                   => open, -- [inout]
         feI2cSda                   => open, -- [inout]
         resetB                     => open, -- [out]
         fePwrSyncA                 => open, -- [out]
         fePwrSyncB                 => open, -- [out]
         feDacMosi                  => open, -- [out]
         feDacMiso                  => '0', -- [in]
         feDacSclk                  => open, -- [out]
         feDacSyncB                 => open, -- [out]
         feDacLdacB                 => open, -- [out]
         feDacResetB                => open, -- [out]
         tesDelatch                 => open); -- [out]

end architecture rtl;
