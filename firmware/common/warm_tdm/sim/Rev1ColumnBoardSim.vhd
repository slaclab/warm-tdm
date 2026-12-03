-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Rev1 column carrier and front-end simulation assembly.
--
-- Combines the production column FPGA top, carrier peripherals, converter
-- models and Rev1 column FEB. Timing crossbars and PGP lanes connect to the
-- system ring; simulation bridge generics select the host endpoints.
-------------------------------------------------------------------------------
-- This file is part of 'warm-tdm'.
-- It is subject to the license terms in the LICENSE.txt file found in the
-- top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of 'warm-tdm', including this file, may be copied, modified,
-- propagated, or distributed except according to the terms contained in the
-- LICENSE.txt file.
-------------------------------------------------------------------------------

library ieee;
use ieee.std_logic_1164.all;

library surf;
use surf.StdRtlPkg.all;

library ruckus;
use ruckus.BuildInfoPkg.all;

library warm_tdm;
use warm_tdm.SimPkg.all;

entity Rev1ColumnBoardSim is
   generic (
      TPD_G                   : time                  := 1 ns;
      ROW_ADDR_BITS_G         : integer range 3 to 8  := 7;
      RING_ADDR_0_G           : boolean               := false;
      ETH_10G_G               : boolean               := true;
      USE_FLOAT_PID_G         : boolean               := false;
      SIM_PGP_PORT_NUM_G      : integer               := 7000;
      SIM_ETH_SRP_PORT_NUM_G  : integer               := 8000;
      SIM_ETH_DATA_PORT_NUM_G : integer               := 9000;
      AWAXE_G                 : boolean               := false;
      ADC_R_GAIN_G            : RealArray(7 downto 0) := (others => 1.00E3);
      ADC_R_FB_G              : RealArray(7 downto 0) := (others => 3.66E3));

   port (
      tesBiasP   : out   RealArray(7 downto 0);
      tesBiasN   : out   RealArray(7 downto 0);
      saBiasOutP : out   CurrentArray(7 downto 0);
      saBiasOutN : out   CurrentArray(7 downto 0);
      saBiasInP  : in    RealArray(7 downto 0);
      saBiasInN  : in    RealArray(7 downto 0);
      saFbP      : out   CurrentArray(7 downto 0);
      saFbN      : out   CurrentArray(7 downto 0);
      sq1BiasP   : out   CurrentArray(7 downto 0);
      sq1BiasN   : out   CurrentArray(7 downto 0);
      sq1FbP     : out   CurrentArray(7 downto 0);
      sq1FbN     : out   CurrentArray(7 downto 0);

      -- component ports
      rj45TimingRxClkP  : in    sl;
      rj45TimingRxClkN  : in    sl;
      rj45TimingRxDataP : in    sl;
      rj45TimingRxDataN : in    sl;
      -- PGP ring MGT lanes. Defaulted so callers that don't simulate the ring
      -- (e.g. Rev1ColumnBoardTb) elaborate unchanged; WarmTdmSystemSim wires them in a
      -- ring when SIM_PGP_PORT_NUM_G = 0 (real GTX model).
      rj45TimingRxMgtP  : in    sl := '0';
      rj45TimingRxMgtN  : in    sl := '1';
      rj45PgpRxMgtP     : in    sl := '0';
      rj45PgpRxMgtN     : in    sl := '1';
      rj45TimingTxClkP  : out   sl;
      rj45TimingTxClkN  : out   sl;
      rj45TimingTxDataP : out   sl;
      rj45TimingTxDataN : out   sl;
      rj45TimingTxMgtP  : out   sl := '0';
      rj45TimingTxMgtN  : out   sl := '0';
      rj45PgpTxMgtP     : out   sl := '0';
      rj45PgpTxMgtN     : out   sl := '0');

end entity Rev1ColumnBoardSim;

architecture rtl of Rev1ColumnBoardSim is

   signal feThermistor : slv(1 downto 0) := "00";
   signal feI2cScl     : slv(3 downto 0);
   signal feI2cSda     : slv(3 downto 0);
   signal resetB       : sl;
   signal fePwrSyncA   : sl;
   signal fePwrSyncB   : sl;
   signal feDacMosi    : sl;
   signal feDacMiso    : sl;
   signal feDacSclk    : sl;
   signal feDacSyncB   : slv(2 downto 0);
   signal feDacLdacB   : slv(2 downto 0) := "111";
   signal feDacResetB  : slv(2 downto 0) := "111";
   signal tesDelatch   : slv(7 downto 0) := (others => '0');
   signal saFbDacP     : RealArray(7 downto 0);
   signal saFbDacN     : RealArray(7 downto 0);
   signal sq1FbDacP    : RealArray(7 downto 0);
   signal sq1FbDacN    : RealArray(7 downto 0);
   signal sq1BiasDacP  : RealArray(7 downto 0);
   signal sq1BiasDacN  : RealArray(7 downto 0);
   signal auxDacP      : RealArray(7 downto 0);
   signal auxDacN      : RealArray(7 downto 0);
   signal saOutP       : RealArray(7 downto 0);
   signal saOutN       : RealArray(7 downto 0);

   -- component generics
   constant SIMULATION_C       : boolean       := true;
   constant LOCAL_BUILD_INFO_C : BuildInfoType := BUILD_INFO_C;

   constant DHCP_C     : boolean          := true;
   constant IP_ADDR_C  : slv(31 downto 0) := x"0A01A8C0";
   constant MAC_ADDR_C : slv(47 downto 0) := x"0B_00_16_56_00_08";

   -- FPGA IO to Board
   signal gtRefClk0P       : sl;                                                 -- [in]
   signal gtRefClk0N       : sl;                                                 -- [in]
   signal gtRefClk1P       : sl;                                                 -- [in]
   signal gtRefClk1N       : sl;                                                 -- [in]
   signal pgpTxP           : slv(1 downto 0);                                    -- [out]
   signal pgpTxN           : slv(1 downto 0);                                    -- [out]
   signal pgpRxP           : slv(1 downto 0);                                    -- [in]
   signal pgpRxN           : slv(1 downto 0);                                    -- [in]
   signal xbarDataSel      : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");  -- [out]
   signal xbarClkSel       : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");  -- [out]
   signal xbarMgtSel       : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");  -- [out]
   signal xbarTimingSel    : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");  -- [out]
   signal timingRxClkP     : sl;                                                 -- [in]
   signal timingRxClkN     : sl;                                                 -- [in]
   signal timingRxDataP    : sl;                                                 -- [in]
   signal timingRxDataN    : sl;                                                 -- [in]
   signal timingTxClkP     : sl;                                                 -- [out]
   signal timingTxClkN     : sl;                                                 -- [out]
   signal timingTxDataP    : sl;                                                 -- [out]
   signal timingTxDataN    : sl;                                                 -- [out]
   signal sfp0TxP          : sl;                                                 -- [out]
   signal sfp0TxN          : sl;                                                 -- [out]
   signal sfp0RxP          : sl;                                                 -- [in]
   signal sfp0RxN          : sl;                                                 -- [in]
   signal bootCsL          : sl;                                                 -- [out]
   signal bootMosi         : sl;                                                 -- [out]
   signal bootMiso         : sl;                                                 -- [in]
   signal locScl           : sl;                                                 -- [inout]
   signal locSda           : sl;                                                 -- [inout]
   signal tempAlertL       : sl := '1';  -- [in] active-low; drive inactive (no alert) so it isn't 'U'
   signal pwrScl           : sl;                                                 -- [inout]
   signal pwrSda           : sl;                                                 -- [inout]
   signal sfpScl           : slv(1 downto 0);                                    -- [inout]
   signal sfpSda           : slv(1 downto 0);                                    -- [inout]
   signal pwrSyncA         : sl;                                                 -- [out]
   signal pwrSyncB         : sl;                                                 -- [out]
   signal pwrSyncC         : sl;                                                 -- [out]
   signal lemoIn           : slv(1 downto 0);                                    -- [in]
   signal lemoOut          : slv(1 downto 0);                                    -- [out]
   signal leds             : slv(7 downto 0) := "00000000";                      -- [out]
   signal conRxGreenLed    : sl              := '1';                             -- [out]
   signal conRxYellowLed   : sl              := '1';                             -- [out]
   signal conTxGreenLed    : sl              := '1';                             -- [out]
   signal conTxYellowLed   : sl              := '1';                             -- [out]
   signal localThermistorP : slv(5 downto 0);                                    -- [in]
   signal localThermistorN : slv(5 downto 0);                                    -- [in]
   signal ampPdB           : slv(7 downto 0) := (others => '1');  -- [out]
   signal adcFClkP         : slv(1 downto 0);                                    -- [in]
   signal adcFClkN         : slv(1 downto 0);                                    -- [in]
   signal adcDClkP         : slv(1 downto 0);                                    -- [in]
   signal adcDClkN         : slv(1 downto 0);                                    -- [in]
   signal adcChP           : slv8Array(1 downto 0);                              -- [in]
   signal adcChN           : slv8Array(1 downto 0);                              -- [in]
   signal adcClkP          : sl;                                                 -- [out]
   signal adcClkN          : sl;                                                 -- [out]
   signal adcSclk          : sl;                                                 -- [out]
   signal adcSdio          : sl;                                                 -- [inout]
   signal adcCsb           : sl;                                                 -- [out]
   signal adcSync          : sl;                                                 -- [out]
   signal sq1BiasDb        : slv(13 downto 0);                                   -- [out]
   signal sq1BiasWrt       : slv(3 downto 0);                                    -- [out]
   signal sq1BiasClk       : slv(3 downto 0);                                    -- [out]
   signal sq1BiasSel       : slv(3 downto 0);                                    -- [out]
   signal sq1BiasReset     : slv(3 downto 0);                                    -- [out]
   signal sq1FbDb          : slv(13 downto 0);                                   -- [out]
   signal sq1FbWrt         : slv(3 downto 0);                                    -- [out]
   signal sq1FbClk         : slv(3 downto 0);                                    -- [out]
   signal sq1FbSel         : slv(3 downto 0);                                    -- [out]
   signal sq1FbReset       : slv(3 downto 0);                                    -- [out]
   signal saFbDb           : slv(13 downto 0);                                   -- [out]
   signal saFbWrt          : slv(3 downto 0);                                    -- [out]
   signal saFbClk          : slv(3 downto 0);                                    -- [out]
   signal saFbSel          : slv(3 downto 0);                                    -- [out]
   signal saFbReset        : slv(3 downto 0);                                    -- [out]
   signal auxDb            : slv(13 downto 0);                                   -- [out]
   signal auxWrt           : slv(3 downto 0);                                    -- [out]
   signal auxClk           : slv(3 downto 0);                                    -- [out]
   signal auxSel           : slv(3 downto 0);                                    -- [out]
   signal auxReset         : slv(3 downto 0);                                    -- [out]
   signal feThermistorP    : slv(1 downto 0);                                    -- [in]
   signal feThermistorN    : slv(1 downto 0);                                    -- [in]

   -- Local signals
   signal clk     : sl;
   signal rst     : sl;
   signal adcVinP : RealArray(7 downto 0);
   signal adcVinN : RealArray(7 downto 0);
   signal adcVin  : RealArray(7 downto 0);

   ---------------------------------------------------------------------------
   -- Ad9681Sim DATA_SKEW_G mapping:
   --
   --   0..7  = dP(0)(channel 0..7), lower serialized byte
   --   8..15 = dP(1)(channel 0..7), upper serialized byte
   --
   -- Each value is the data-trace delay minus its DCO reference-trace delay.
   ---------------------------------------------------------------------------
   constant ADC_DATA_SKEW_C : TimeArray(15 downto 0) := (
      0 => -17 ps,                 -- Group 0, channel 0: -0.10 inch
      1 =>   9 ps,                 -- Group 0, channel 1: +0.05 inch
      2 =>  20 ps,                 -- Group 0, channel 2: +0.12 inch
      3 => -14 ps,                 -- Group 0, channel 3: -0.08 inch
      4 =>  31 ps,                 -- Group 0, channel 4: +0.18 inch
      5 =>   0 ps,                 -- Group 0, channel 5: matched
      6 => -26 ps,                 -- Group 0, channel 6: -0.15 inch
      7 =>  17 ps,                 -- Group 0, channel 7: +0.10 inch

      8  =>  10 ps,                 -- Group 1, channel 0: +0.06 inch
      9  => -20 ps,                 -- Group 1, channel 1: -0.12 inch
      10 =>  34 ps,                 -- Group 1, channel 2: +0.20 inch
      11 =>  -9 ps,                 -- Group 1, channel 3: -0.05 inch
      12 =>  24 ps,                 -- Group 1, channel 4: +0.14 inch
      13 => -31 ps,                 -- Group 1, channel 5: -0.18 inch
      14 =>   5 ps,                 -- Group 1, channel 6: +0.03 inch
      15 =>  15 ps);                -- Group 1, channel 7: +0.09 inch

   constant ADC_FCO_SKEW_C : TimeArray(1 downto 0) := (
      0 => -17 ps,
      1 =>  17 ps);

--    signal localTemperatureC    : RealArray(5 downto 0);
--    signal localTemperatureK    : RealArray(5 downto 0);
--    signal thermistorResistance : RealArray(5 downto 0);

begin

   U_DUT : entity warm_tdm.ColumnBoard
      generic map (
         TPD_G                   => TPD_G,
         SIMULATION_G            => SIMULATION_C,
         SIMULATE_PGP_G          => false,
         SIM_PGP_PORT_NUM_G      => SIM_PGP_PORT_NUM_G,
         SIM_ETH_SRP_PORT_NUM_G  => SIM_ETH_SRP_PORT_NUM_G,
         SIM_ETH_DATA_PORT_NUM_G => SIM_ETH_DATA_PORT_NUM_G,
         ROW_ADDR_BITS_G         => ROW_ADDR_BITS_G,
         BUILD_INFO_G            => LOCAL_BUILD_INFO_C,
         RING_ADDR_0_G           => RING_ADDR_0_G,
         GEN_ADC_FILTER_G        => false,
         USE_FLOAT_PID_G         => USE_FLOAT_PID_G,
         ETH_10G_G               => ETH_10G_G,
         DHCP_G                  => DHCP_C,
         IP_ADDR_G               => IP_ADDR_C,
         MAC_ADDR_G              => MAC_ADDR_C)
      port map (
         gtRefClk0P       => gtRefClk0P,        -- [in]
         gtRefClk0N       => gtRefClk0N,        -- [in]
         gtRefClk1P       => gtRefClk1P,        -- [in]
         gtRefClk1N       => gtRefClk1N,        -- [in]
         pgpTxP           => pgpTxP,            -- [out]
         pgpTxN           => pgpTxN,            -- [out]
         pgpRxP           => pgpRxP,            -- [in]
         pgpRxN           => pgpRxN,            -- [in]
         xbarDataSel      => xbarDataSel,       -- [out]
         xbarClkSel       => xbarClkSel,        -- [out]
         xbarMgtSel       => xbarMgtSel,        -- [out]
         xbarTimingSel    => xbarTimingSel,     -- [out]
         timingRxClkP     => timingRxClkP,      -- [in]
         timingRxClkN     => timingRxClkN,      -- [in]
         timingRxDataP    => timingRxDataP,     -- [in]
         timingRxDataN    => timingRxDataN,     -- [in]
         timingTxClkP     => timingTxClkP,      -- [out]
         timingTxClkN     => timingTxClkN,      -- [out]
         timingTxDataP    => timingTxDataP,     -- [out]
         timingTxDataN    => timingTxDataN,     -- [out]
         sfp0TxP          => sfp0TxP,           -- [out]
         sfp0TxN          => sfp0TxN,           -- [out]
         sfp0RxP          => sfp0RxP,           -- [in]
         sfp0RxN          => sfp0RxN,           -- [in]
         bootCsL          => bootCsL,           -- [out]
         bootMosi         => bootMosi,          -- [out]
         bootMiso         => bootMiso,          -- [in]
         locScl           => locScl,            -- [inout]
         locSda           => locSda,            -- [inout]
         tempAlertL       => tempAlertL,        -- [in]
         pwrScl           => pwrScl,            -- [inout]
         pwrSda           => pwrSda,            -- [inout]
         sfpScl           => sfpScl,            -- [inout]
         sfpSda           => sfpSda,            -- [inout]
         pwrSyncA         => pwrSyncA,          -- [out]
         pwrSyncB         => pwrSyncB,          -- [out]
         pwrSyncC         => pwrSyncC,          -- [out]
         lemoIn           => lemoIn,            -- [in]
         lemoOut          => lemoOut,           -- [out]
         leds             => leds,              -- [out]
         conRxGreenLed    => conRxGreenLed,     -- [out]
         conRxYellowLed   => conRxYellowLed,    -- [out]
         conTxGreenLed    => conTxGreenLed,     -- [out]
         conTxYellowLed   => conTxYellowLed,    -- [out]
         localThermistorP => localThermistorP,  -- [in]
         localThermistorN => localThermistorN,  -- [in]
         ampPdB           => ampPdB,            -- [out]
         adcFClkP         => adcFClkP,          -- [in]
         adcFClkN         => adcFClkN,          -- [in]
         adcDClkP         => adcDClkP,          -- [in]
         adcDClkN         => adcDClkN,          -- [in]
         adcChP           => adcChP,            -- [in]
         adcChN           => adcChN,            -- [in]
         adcClkP          => adcClkP,           -- [out]
         adcClkN          => adcClkN,           -- [out]
         adcSclk          => adcSclk,           -- [out]
         adcSdio          => adcSdio,           -- [inout]
         adcCsb           => adcCsb,            -- [out]
         adcSync          => adcSync,           -- [out]
         sq1BiasDb        => sq1BiasDb,         -- [out]
         sq1BiasWrt       => sq1BiasWrt,        -- [out]
         sq1BiasClk       => sq1BiasClk,        -- [out]
         sq1BiasSel       => sq1BiasSel,        -- [out]
         sq1BiasReset     => sq1BiasReset,      -- [out]
         sq1FbDb          => sq1FbDb,           -- [out]
         sq1FbWrt         => sq1FbWrt,          -- [out]
         sq1FbClk         => sq1FbClk,          -- [out]
         sq1FbSel         => sq1FbSel,          -- [out]
         sq1FbReset       => sq1FbReset,        -- [out]
         saFbDb           => saFbDb,            -- [out]
         saFbWrt          => saFbWrt,           -- [out]
         saFbClk          => saFbClk,           -- [out]
         saFbSel          => saFbSel,           -- [out]
         saFbReset        => saFbReset,         -- [out]
         auxDb            => auxDb,             -- [out]
         auxWrt           => auxWrt,            -- [out]
         auxClk           => auxClk,            -- [out]
         auxSel           => auxSel,            -- [out]
         auxReset         => auxReset,          -- [out]
         feThermistorP    => feThermistorP,     -- [in]
         feThermistorN    => feThermistorN,     -- [in]
                                                --          feI2cScl         => feI2cScl,          -- [inout]
                                                --          feI2cSda         => feI2cSda,          -- [inout]
         resetB      => resetB,                 -- [out]
         fePwrSyncA  => fePwrSyncA,             -- [out]
         fePwrSyncB  => fePwrSyncB,             -- [out]
         feDacMosi   => feDacMosi,              -- [out]
         feDacMiso   => feDacMiso,              -- [in]
         feDacSclk   => feDacSclk,              -- [out]
         feDacSyncB  => feDacSyncB,             -- [out]
         feDacLdacB  => feDacLdacB,             -- [out]
         feDacResetB => feDacResetB,            -- [out]
         tesDelatch  => tesDelatch);            -- [out]

   -------------------------------------------------------------------------------------------------
   -- Front End Thermistors
   -------------------------------------------------------------------------------------------------
   --    feThermistorP <= feThermistor;
   --    feThermistorN <= (others => 0.0);

   --    -------------------------------------------------------------------------------------------------
   --    -- Board Thermistors
   --    -------------------------------------------------------------------------------------------------
   --    localTemperatureC <= (20.0, 21.0, 22.0, 23.0, 24.0, 25.0);
   --    GEN_TEMPERATURE : for i in 5 downto 0 generate
   --       localTemperatureK(i) <= localTemperatureC(i) + 273.15;
   --       thermistorResistance(i) <= .03448533 * exp(3750.0/localTemperatureK(i));
   --       localThermistorP(i) <= thermistorResistance(i) / (thermistorResistance(i) + 10e3);
   --       localThermistorN(i) <= 0.0;
   --    end generate GEN_TEMPERATURE;

   -------------------------------------------------------------------------------------------------
   -- Clocks
   -------------------------------------------------------------------------------------------------
   U_ClkRst_REFCLK_250 : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 4.0 ns,
         CLK_DELAY_G  => 1 ns)
      port map (
         clkP => gtRefClk0P,   -- [out]
         clkN => gtRefClk0N);  -- [out]

   U_ClkRst_REFCLK_125 : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 8.0 ns,
         CLK_DELAY_G  => 1 ns)
      port map (
         clkP => gtRefClk1P,   -- [out]
         clkN => gtRefClk1N);  -- [out]

   -------------------------------------------------------------------------------------------------
   -- Timing crossbars
   -------------------------------------------------------------------------------------------------
   -- External asynchronous crossbar/clock wiring. These pin-level selections
   -- intentionally remain continuous; registering them would alter clock edges
   -- and bypass behavior. Fault controls likewise act at the physical inputs.
   rj45TimingTxDataP <= rj45TimingRxDataP when xbarDataSel(0) = '0' else
                        timingTxDataP;
   rj45TimingTxDataN <= rj45TimingRxDataN when xbarDataSel(0) = '0' else
                        timingTxDataN;

   timingRxDataP <= rj45TimingRxDataP when xbarDataSel(1) = '0' else
                    timingTxDataP;
   timingRxDataN <= rj45TimingRxDataN when xbarDataSel(1) = '0' else
                    timingTxDataN;

   rj45TimingTxClkP <= rj45TimingRxClkP when xbarClkSel(0) = '0' else
                       timingTxClkP;
   rj45TimingTxClkN <= rj45TimingRxClkN when xbarClkSel(0) = '0' else
                       timingTxClkN;

   timingRxClkP <= rj45TimingRxClkP when xbarClkSel(1) = '0' else
                   timingTxClkP;
   timingRxClkN <= rj45TimingRxClkN when xbarClkSel(1) = '0' else
                   timingTxClkN;

   -- Put PGP on timingMgt
   rj45TimingTxMgtP <= rj45TimingRxMgtP when xbarMgtSel(0) = '0' else
                       pgpTxP(0);
   rj45TimingTxMgtN <= rj45TimingRxMgtN when xbarMgtSel(0) = '0' else
                       pgpTxN(0);

   pgpRxP(0) <= rj45TimingRxMgtP when xbarMgtSel(1) = '0' else
                pgpTxP(0);
   pgpRxN(0) <= rj45TimingRxMgtN when xbarMgtSel(1) = '0' else
                pgpTxN(0);

   rj45PgpTxMgtP <= rj45PgpRxMgtP when xbarTimingSel(0) = '0' else
                    pgpTxP(1);
   rj45PgpTxMgtN <= rj45PgpRxMgtN when xbarTimingSel(0) = '0' else
                    pgpTxN(1);

   pgpRxP(1) <= rj45PgpRxMgtP when xbarTimingSel(1) = '0' else
                pgpTxP(1);
   pgpRxN(1) <= rj45PgpRxMgtN when xbarTimingSel(1) = '0' else
                pgpTxN(1);

   -------------------------------------------------------------------------------------------------
   -- Clock and reset for things that need it
   -------------------------------------------------------------------------------------------------
   U_ClkRst_1 : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 10 ns,
         SYNC_RESET_G => true)
      port map (
         clkP => clk,   -- [out]
         rst  => rst);  -- [out]

   -------------------------------------------------------------------------------------------------
   -- 24LC64FT
   -------------------------------------------------------------------------------------------------
   locSda <= 'H';
   locScl <= 'H';
   U_i2cRamSlave_EEPROM : entity surf.i2cRamSlave
      generic map (
         TPD_G        => TPD_G,
         I2C_ADDR_G   => 64+16,
         TENBIT_G     => 0,
         FILTER_G     => 2,
         ADDR_SIZE_G  => 2,
         DATA_SIZE_G  => 1,
         ENDIANNESS_G => 1)
      port map (
         clk    => clk,      -- [in]
         rst    => rst,      -- [in]
         i2cSda => locSda,   -- [inout]
         i2cScl => locScl);  -- [inout]

   -------------------------------------------------------------------------------------------------
   -- SA56004EDP
   -------------------------------------------------------------------------------------------------
   U_i2cRamSlave_SA5600EDP : entity surf.i2cRamSlave
      generic map (
         TPD_G        => TPD_G,
         I2C_ADDR_G   => 64+8+4,
         TENBIT_G     => 0,
         FILTER_G     => 2,
         ADDR_SIZE_G  => 1,
         DATA_SIZE_G  => 1,
         ENDIANNESS_G => 1)
      port map (
         clk    => clk,      -- [in]
         rst    => rst,      -- [in]
         i2cSda => locSda,   -- [inout]
         i2cScl => locScl);  -- [inout]

   -------------------------------------------------------------------------------------------------
   -- LTC4151
   -------------------------------------------------------------------------------------------------
   pwrSda <= 'H';
   pwrScl <= 'H';
   U_i2cRamSlave_LTC4151_DIG : entity surf.i2cRamSlave
      generic map (
         TPD_G        => TPD_G,
         I2C_ADDR_G   => 64+32+8+4+2+1,
         TENBIT_G     => 0,
         FILTER_G     => 2,
         ADDR_SIZE_G  => 1,
         DATA_SIZE_G  => 1,
         ENDIANNESS_G => 1)
      port map (
         clk    => clk,      -- [in]
         rst    => rst,      -- [in]
         i2cSda => pwrSda,   -- [inout]
         i2cScl => pwrScl);  -- [inout]

   U_i2cRamSlave_LTC4151_ANA : entity surf.i2cRamSlave
      generic map (
         TPD_G        => TPD_G,
         I2C_ADDR_G   => 64+32+8+4,
         TENBIT_G     => 0,
         FILTER_G     => 2,
         ADDR_SIZE_G  => 1,
         DATA_SIZE_G  => 1,
         ENDIANNESS_G => 1)
      port map (
         clk    => clk,      -- [in]
         rst    => rst,      -- [in]
         i2cSda => pwrSda,   -- [inout]
         i2cScl => pwrScl);  -- [inout]

   -------------------------------------------------------------------------------------------------
   -- SFP
   -------------------------------------------------------------------------------------------------
   sfpScl <= "HH";
   sfpSda <= "HH";

   -------------------------------------------------------------------------------------------------
   -- ADC Amplifiers
   -------------------------------------------------------------------------------------------------
   GEN_ADC_AMPS : for i in 7 downto 0 generate
      U_AdcAda4932_1 : entity warm_tdm.AdcAda4932
         generic map (
            TPD_G    => TPD_G,
            R_GAIN_G => ADC_R_GAIN_G(i),
            R_FB_G   => ADC_R_FB_G(i))
         port map (
            ainP  => saOutP(i),    -- [in]
            ainN  => saOutN(i),    -- [in]
            vocm  => 0.9,          -- [in]
            aoutP => adcVinP(i),   -- [out]
            aoutN => adcVinN(i));  -- [out]

      adcVin(i) <= adcVinP(i) - adcVinN(i);
   end generate GEN_ADC_AMPS;

   ---------------------------------------
   -- AD9681 ADC
   ---------------------------------------
   U_Ad9681_1 : entity surf.Ad9681Sim
      generic map (
         TPD_G => TPD_G,

         -- 125 MHz encode/sample clock (timingRxClk125)
         CLK_PERIOD_G => 8 ns,

         -- Nominal centered DCO timing. Sweep these for static PVT corners.
         DATA_PHASE_G => 0 ps,
         FCO_PHASE_G  => 0 ps,

         -- Board routing mismatch relative to the DCO reference path.
         DATA_SKEW_G => ADC_DATA_SKEW_C,
         FCO_SKEW_G  => ADC_FCO_SKEW_C,

         -- Alternating deterministic edge displacement: ±50 ps.
         JITTER_G => 50 ps,

         -- Simulation-only scheduling allowance.
         -- Required minimum here is:
         -- 50 ps - (-31 ps) = 81 ps, so use a rounded 100 ps.
         TIMING_BIAS_G => 100 ps)
      port map (
         clkP => adcClkP,   -- [in]
         clkN => adcClkN,   -- [in]
         vin  => adcVin,    -- [in]
         dP   => adcChP,    -- [out]
         dN   => adcChN,    -- [out]
         dcoP => adcDClkP,  -- [out]
         dcoN => adcDClkN,  -- [out]
         fcoP => adcFClkP,  -- [out]
         fcoN => adcFClkN,  -- [out]
         sclk => adcSclk,   -- [in]
         sdio => adcSdio,   -- [inout]
         csb  => adcCsb);   -- [in]

   adcSclk <= 'H';
   adcSdio <= 'H';
   adcCsb  <= 'H';

   -------------------------------------------------------------------------------------------------
   -- Fast Dacs
   -------------------------------------------------------------------------------------------------
   GEN_FAST_DACS : for i in 3 downto 0 generate

      U_Ad9767_SA_FB : entity warm_tdm.Ad9767
         generic map (
            FSADJ1_G => 2.0E3,
            FSADJ2_G => 2.0E3)
         port map (
            db     => saFbDb,            -- [in]
            iqsel  => saFbSel(i),        -- [in]
            iqwrt  => saFbWrt(i),        -- [in]
            iqclk  => saFbClk(i),        -- [in]
            iOut1A => saFbDacP(2*i),     -- [out]
            iOut1B => saFbDacN(2*i),     -- [out]
            iOut2A => saFbDacP(2*i+1),   -- [out]
            iOut2B => saFbDacN(2*i+1));  -- [out]

      U_Ad9767_SQ1_BIAS : entity warm_tdm.Ad9767
         generic map (
            FSADJ1_G => 2.0E3,
            FSADJ2_G => 2.0E3)
         port map (
            db     => sq1BiasDb,            -- [in]
            iqsel  => sq1BiasSel(i),        -- [in]
            iqwrt  => sq1BiasWrt(i),        -- [in]
            iqclk  => sq1BiasClk(i),        -- [in]
            iOut1A => sq1BiasDacP(2*i),     -- [out]
            iOut1B => sq1BiasDacN(2*i),     -- [out]
            iOut2A => sq1BiasDacP(2*i+1),   -- [out]
            iOut2B => sq1BiasDacN(2*i+1));  -- [out]

      U_Ad9767_SQ1_FB : entity warm_tdm.Ad9767
         generic map (
            FSADJ1_G => 2.0E3,
            FSADJ2_G => 2.0E3)
         port map (
            db     => sq1FbDb,            -- [in]
            iqsel  => sq1FbSel(i),        -- [in]
            iqwrt  => sq1FbWrt(i),        -- [in]
            iqclk  => sq1FbClk(i),        -- [in]
            iOut1A => sq1FbDacP(2*i),     -- [out]
            iOut1B => sq1FbDacN(2*i),     -- [out]
            iOut2A => sq1FbDacP(2*i+1),   -- [out]
            iOut2B => sq1FbDacN(2*i+1));  -- [out]

      U_Ad9767_AUX : entity warm_tdm.Ad9767
         generic map (
            FSADJ1_G => 2.0E3,
            FSADJ2_G => 2.0E3)
         port map (
            db     => auxDb,            -- [in]
            iqsel  => auxSel(i),        -- [in]
            iqwrt  => auxWrt(i),        -- [in]
            iqclk  => auxClk(i),        -- [in]
            iOut1A => auxDacP(2*i),     -- [out]
            iOut1B => auxDacN(2*i),     -- [out]
            iOut2A => auxDacP(2*i+1),   -- [out]
            iOut2B => auxDacN(2*i+1));  -- [out]

   end generate;

   U_Rev1ColumnFebModel_1 : entity warm_tdm.Rev1ColumnFebModel
      generic map (
         TPD_G   => TPD_G,
         AWAXE_G => AWAXE_G)
      port map (
         -- FEB Connector
         feThermistor => feThermistor,  -- [out]
         feI2cScl     => feI2cScl,      -- [inout]
         feI2cSda     => feI2cSda,      -- [inout]
         resetB       => resetB,        -- [in]
         fePwrSyncA   => fePwrSyncA,    -- [in]
         fePwrSyncB   => fePwrSyncB,    -- [in]
         feDacMosi    => feDacMosi,     -- [in]
         feDacMiso    => feDacMiso,     -- [out]
         feDacSclk    => feDacSclk,     -- [in]
         feDacSyncB   => feDacSyncB,    -- [in]
         feDacLdacB   => feDacLdacB,    -- [in]
         feDacResetB  => feDacResetB,   -- [in]
         tesDelatch   => tesDelatch,    -- [in]
         saFbDacP     => saFbDacP,      -- [in]
         saFbDacN     => saFbDacN,      -- [in]
         sq1FbDacP    => sq1FbDacP,     -- [in]
         sq1FbDacN    => sq1FbDacN,     -- [in]
         sq1BiasDacP  => sq1BiasDacP,   -- [in]
         sq1BiasDacN  => sq1BiasDacN,   -- [in]
         auxDacP      => auxDacP,       -- [in]
         auxDacN      => auxDacN,       -- [in]
         saSigOutP    => saOutP,        -- [out]
         saSigOutN    => saOutN,        -- [out]
         -- CRYO connector
         tesBiasP   => tesBiasP,    -- [out]
         tesBiasN   => tesBiasN,    -- [out]
         saBiasOutP => saBiasOutP,  -- [out]
         saBiasOutN => saBiasOutN,  -- [out]
         saBiasInP  => saBiasInP,   -- [in]
         saBiasInN  => saBiasInN,   -- [in]
         saFbP      => saFbP,       -- [out]
         saFbN      => saFbN,       -- [out]
         sq1BiasP   => sq1BiasP,    -- [out]
         sq1BiasN   => sq1BiasN,    -- [out]
         sq1FbP     => sq1FbP,      -- [out]
         sq1FbN     => sq1FbN);     -- [out]

end architecture rtl;
