-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Bicep column carrier and front-end simulation assembly.
--
-- Instantiates the production physical wrapper with carrier clocks, I2C
-- sensors, DACs and ADC, and the separate column FEB model. External timing
-- crossbar wiring includes the crossed receiver clock pair. Rail settling,
-- fault injection and analog observations remain outside the DUT.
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
use ieee.numeric_std.all;

library surf;
use surf.StdRtlPkg.all;

library warm_tdm;
use warm_tdm.SimPkg.all;

library ruckus;
use ruckus.BuildInfoPkg.all;

entity BicepColumnBoardSim is
   generic (
      TPD_G                   : time                  := 1 ns;
      PWR_SYNC_INIT_G         : slv(2 downto 0)       := "110";
      ROW_ADDR_BITS_G         : integer range 3 to 8  := 7;
      RING_ADDR_0_G           : boolean               := false;
      ETH_10G_G               : boolean               := true;
      USE_FLOAT_PID_G         : boolean               := false;
      SIM_PGP_PORT_NUM_G      : integer               := 7000;
      SIM_ETH_SRP_PORT_NUM_G  : integer               := 8000;
      SIM_ETH_DATA_PORT_NUM_G : integer               := 9000;
      ADC_R_FB_G              : real                  := 3.65E3);

   port (
      railFault     : in    slv(10 downto 0) := (others => '0');
      timingDisable : in    sl               := '0';
      pgpDisable    : in    sl               := '0';
      sensorNack    : in    sl               := '0';
      sensorValue   : in    slv(15 downto 0) := x"1900";
      modelStatus   : out   slv(31 downto 0);
      analogMonitor : out   Slv32Array(0 to 23);
      tesBiasP      : out   RealArray(7 downto 0);
      tesBiasN      : out   RealArray(7 downto 0);
      saBiasOutP    : out   CurrentArray(7 downto 0);
      saBiasOutN    : out   CurrentArray(7 downto 0);
      saBiasInP     : in    RealArray(7 downto 0);
      saBiasInN     : in    RealArray(7 downto 0);
      saFbP         : out   CurrentArray(7 downto 0);
      saFbN         : out   CurrentArray(7 downto 0);
      sq1BiasP      : out   CurrentArray(7 downto 0);
      sq1BiasN      : out   CurrentArray(7 downto 0);
      sq1FbP        : out   CurrentArray(7 downto 0);
      sq1FbN        : out   CurrentArray(7 downto 0);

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

end entity BicepColumnBoardSim;

architecture rtl of BicepColumnBoardSim is

   signal gtRefClk0P       : sl;
   signal gtRefClk0N       : sl;
   signal gtRefClk1P       : sl;
   signal gtRefClk1N       : sl;
   signal pgpTxP           : slv(0 downto 0);
   signal pgpTxN           : slv(0 downto 0);
   signal pgpRxP           : slv(0 downto 0);
   signal pgpRxN           : slv(0 downto 0);
   signal sfp0TxP          : slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
   signal sfp0TxN          : slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
   signal sfp0RxP          : slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
   signal sfp0RxN          : slv(ite(RING_ADDR_0_G, 1, 0)-1 downto 0);
   signal timingRxClkP     : sl;
   signal timingRxClkN     : sl;
   signal timingRxDataP    : sl;
   signal timingRxDataN    : sl;
   signal timingTxClkP     : sl;
   signal timingTxClkN     : sl;
   signal timingTxDataP    : sl;
   signal timingTxDataN    : sl;
   signal xbarDataSel      : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
   signal xbarClkSel       : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
   signal xbarMgtSel       : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
   signal xbarTimingSel    : slv(1 downto 0) := ite(RING_ADDR_0_G, "11", "00");
   signal ampPdB           : slv(7 downto 0) := (others => '0');
   signal bootCsL          : sl;
   signal bootMosi         : sl;
   signal bootMiso         : sl;
   signal locScl           : sl;
   signal locSda           : sl;
   signal tempAlertL       : sl;
   signal pwrScl           : sl;
   signal pwrSda           : sl;
   signal anaPwrEn         : sl := '0';
   signal pwrSyncA         : sl := PWR_SYNC_INIT_G(0);
   signal pwrSyncB         : sl := PWR_SYNC_INIT_G(1);
   signal pwrSyncC         : sl := PWR_SYNC_INIT_G(2);
   signal sfpScl           : slv(1 downto 0);
   signal sfpSda           : slv(1 downto 0);
   signal railGood         : slv(10 downto 0) := (others => '0');
   signal lemoIn           : slv(1 downto 0);
   signal lemoOut          : slv(1 downto 0);
   signal leds             : slv(7 downto 0) := "00000000";
   signal conRxGreenLed    : sl              := '1';
   signal conRxYellowLed   : sl              := '1';
   signal conTxGreenLed    : sl              := '1';
   signal conTxYellowLed   : sl              := '1';
   signal localThermistorP : slv(5 downto 0);
   signal localThermistorN : slv(5 downto 0);
   signal feThermistorP    : slv(1 downto 0);
   signal feThermistorN    : slv(1 downto 0);
   signal saFbDb           : slv(13 downto 0);
   signal saFbWrt          : slv(3 downto 0);
   signal saFbClk          : slv(3 downto 0);
   signal saFbSel          : slv(3 downto 0);
   signal saFbReset        : slv(3 downto 0);
   signal saFbSleep        : sl := '1';
   signal sq1FbDb          : slv(13 downto 0);
   signal sq1FbWrt         : slv(3 downto 0);
   signal sq1FbClk         : slv(3 downto 0);
   signal sq1FbSel         : slv(3 downto 0);
   signal sq1FbReset       : slv(3 downto 0);
   signal sq1FbSleep       : sl := '1';
   signal sq1BiasDb        : slv(13 downto 0);
   signal sq1BiasWrt       : slv(3 downto 0);
   signal sq1BiasClk       : slv(3 downto 0);
   signal sq1BiasSel       : slv(3 downto 0);
   signal sq1BiasReset     : slv(3 downto 0);
   signal sq1BiasSleep     : sl := '1';
   signal auxDb            : slv(13 downto 0);
   signal auxWrt           : slv(3 downto 0);
   signal auxClk           : slv(3 downto 0);
   signal auxSel           : slv(3 downto 0);
   signal auxReset         : slv(3 downto 0);
   signal auxSleep         : sl := '1';
   signal adcSclk          : sl;
   signal adcSdio          : sl;
   signal adcCsb           : sl;
   signal adcSync          : sl;
   signal adcPdwn          : sl := '0';
   signal adcFClkP         : slv(1 downto 0);
   signal adcFClkN         : slv(1 downto 0);
   signal adcDClkP         : slv(1 downto 0);
   signal adcDClkN         : slv(1 downto 0);
   signal adcChP           : slv8Array(1 downto 0);
   signal adcChN           : slv8Array(1 downto 0);
   signal adcClkP          : sl;
   signal adcClkN          : sl;
   signal feDacSclk        : sl;
   signal feDacMosi        : sl;
   signal feDacMiso        : sl;
   signal feDacSyncB       : slv(1 downto 0) := (others => '1');
   signal feDacLdacB       : slv(1 downto 0) := (others => '1');
   signal feDacResetB      : slv(1 downto 0) := (others => '0');
   signal tesDacSclk       : sl;
   signal tesDacDin        : sl;
   signal tesDacLdacL      : sl := '0';
   signal tesDacCsL        : slv(7 downto 0);
   signal tesDelatch       : slv(7 downto 0) := (others => '0');
   signal clk              : sl;
   signal rst              : sl;
   signal powerReady       : sl;
   signal outputsEnabled   : sl;
   signal receivedClkP     : sl;
   signal receivedClkN     : sl;
   signal saFbDacP         : RealArray(7 downto 0);
   signal saFbDacN         : RealArray(7 downto 0);
   signal sq1FbDacP        : RealArray(7 downto 0);
   signal sq1FbDacN        : RealArray(7 downto 0);
   signal sq1BiasDacP      : RealArray(7 downto 0);
   signal sq1BiasDacN      : RealArray(7 downto 0);
   signal auxDacP          : RealArray(7 downto 0);
   signal auxDacN          : RealArray(7 downto 0);
   signal slowSq1Voltage   : RealArray(15 downto 0);
   signal saOutP           : RealArray(7 downto 0);
   signal saOutN           : RealArray(7 downto 0);
   signal adcVin           : RealArray(7 downto 0);

begin

   U_DUT : entity warm_tdm.BicepColumnBoard
      generic map (
         PWR_SYNC_INIT_G         => PWR_SYNC_INIT_G,
         SIMULATION_G            => true,
         SIMULATE_PGP_G          => false,
         BUILD_INFO_G            => BUILD_INFO_C,
         ROW_ADDR_BITS_G         => ROW_ADDR_BITS_G,
         SIM_PGP_PORT_NUM_G      => SIM_PGP_PORT_NUM_G,
         SIM_ETH_SRP_PORT_NUM_G  => SIM_ETH_SRP_PORT_NUM_G,
         SIM_ETH_DATA_PORT_NUM_G => SIM_ETH_DATA_PORT_NUM_G,
         RING_ADDR_0_G           => RING_ADDR_0_G,
         ETH_10G_G               => ETH_10G_G,
         USE_FLOAT_PID_G         => USE_FLOAT_PID_G)
      port map (
         gtRefClk0P       => gtRefClk0P,        -- [in]
         gtRefClk0N       => gtRefClk0N,        -- [in]
         gtRefClk1P       => gtRefClk1P,        -- [in]
         gtRefClk1N       => gtRefClk1N,        -- [in]
         pgpTxP           => pgpTxP,            -- [out]
         pgpTxN           => pgpTxN,            -- [out]
         pgpRxP           => pgpRxP,            -- [in]
         pgpRxN           => pgpRxN,            -- [in]
         sfp0TxP          => sfp0TxP,           -- [out]
         sfp0TxN          => sfp0TxN,           -- [out]
         sfp0RxP          => sfp0RxP,           -- [in]
         sfp0RxN          => sfp0RxN,           -- [in]
         timingRxClkP     => timingRxClkP,      -- [in]
         timingRxClkN     => timingRxClkN,      -- [in]
         timingRxDataP    => timingRxDataP,     -- [in]
         timingRxDataN    => timingRxDataN,     -- [in]
         timingTxClkP     => timingTxClkP,      -- [out]
         timingTxClkN     => timingTxClkN,      -- [out]
         timingTxDataP    => timingTxDataP,     -- [out]
         timingTxDataN    => timingTxDataN,     -- [out]
         xbarDataSel      => xbarDataSel,       -- [out]
         xbarClkSel       => xbarClkSel,        -- [out]
         xbarMgtSel       => xbarMgtSel,        -- [out]
         xbarTimingSel    => xbarTimingSel,     -- [out]
         ampPdB           => ampPdB,            -- [out]
         bootCsL          => bootCsL,           -- [out]
         bootMosi         => bootMosi,          -- [out]
         bootMiso         => bootMiso,          -- [in]
         locScl           => locScl,            -- [inout]
         locSda           => locSda,            -- [inout]
         tempAlertL       => tempAlertL,        -- [in]
         pwrScl           => pwrScl,            -- [inout]
         pwrSda           => pwrSda,            -- [inout]
         anaPwrEn         => anaPwrEn,          -- [out]
         pwrSyncA         => pwrSyncA,          -- [out]
         pwrSyncB         => pwrSyncB,          -- [out]
         pwrSyncC         => pwrSyncC,          -- [out]
         sfpScl           => sfpScl,            -- [inout]
         sfpSda           => sfpSda,            -- [inout]
         railGood         => railGood,          -- [in]
         lemoIn           => lemoIn,            -- [in]
         lemoOut          => lemoOut,           -- [out]
         leds             => leds,              -- [out]
         conRxGreenLed    => conRxGreenLed,     -- [out]
         conRxYellowLed   => conRxYellowLed,    -- [out]
         conTxGreenLed    => conTxGreenLed,     -- [out]
         conTxYellowLed   => conTxYellowLed,    -- [out]
         localThermistorP => localThermistorP,  -- [in]
         localThermistorN => localThermistorN,  -- [in]
         feThermistorP    => feThermistorP,     -- [in]
         feThermistorN    => feThermistorN,     -- [in]
         saFbDb           => saFbDb,            -- [out]
         saFbWrt          => saFbWrt,           -- [out]
         saFbClk          => saFbClk,           -- [out]
         saFbSel          => saFbSel,           -- [out]
         saFbReset        => saFbReset,         -- [out]
         saFbSleep        => saFbSleep,         -- [out]
         sq1FbDb          => sq1FbDb,           -- [out]
         sq1FbWrt         => sq1FbWrt,          -- [out]
         sq1FbClk         => sq1FbClk,          -- [out]
         sq1FbSel         => sq1FbSel,          -- [out]
         sq1FbReset       => sq1FbReset,        -- [out]
         sq1FbSleep       => sq1FbSleep,        -- [out]
         sq1BiasDb        => sq1BiasDb,         -- [out]
         sq1BiasWrt       => sq1BiasWrt,        -- [out]
         sq1BiasClk       => sq1BiasClk,        -- [out]
         sq1BiasSel       => sq1BiasSel,        -- [out]
         sq1BiasReset     => sq1BiasReset,      -- [out]
         sq1BiasSleep     => sq1BiasSleep,      -- [out]
         auxDb            => auxDb,             -- [out]
         auxWrt           => auxWrt,            -- [out]
         auxClk           => auxClk,            -- [out]
         auxSel           => auxSel,            -- [out]
         auxReset         => auxReset,          -- [out]
         auxSleep         => auxSleep,          -- [out]
         adcSclk          => adcSclk,           -- [out]
         adcSdio          => adcSdio,           -- [inout]
         adcCsb           => adcCsb,            -- [out]
         adcSync          => adcSync,           -- [out]
         adcPdwn          => adcPdwn,           -- [out]
         adcFClkP         => adcFClkP,          -- [in]
         adcFClkN         => adcFClkN,          -- [in]
         adcDClkP         => adcDClkP,          -- [in]
         adcDClkN         => adcDClkN,          -- [in]
         adcChP           => adcChP,            -- [in]
         adcChN           => adcChN,            -- [in]
         adcClkP          => adcClkP,           -- [out]
         adcClkN          => adcClkN,           -- [out]
         feDacSclk        => feDacSclk,         -- [out]
         feDacMosi        => feDacMosi,         -- [out]
         feDacMiso        => feDacMiso,         -- [in]
         feDacSyncB       => feDacSyncB,        -- [out]
         feDacLdacB       => feDacLdacB,        -- [out]
         feDacResetB      => feDacResetB,       -- [out]
         tesDacSclk       => tesDacSclk,        -- [out]
         tesDacDin        => tesDacDin,         -- [out]
         tesDacLdacL      => tesDacLdacL,       -- [out]
         tesDacCsL        => tesDacCsL,         -- [out]
         tesDelatch       => tesDelatch);       -- [out]

   U_Ref250 : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 4 ns,
         CLK_DELAY_G  => 1 ns)
      port map (
         clkP => gtRefClk0P,   -- [out]
         clkN => gtRefClk0N);  -- [out]

   U_Ref156 : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 6.4 ns,
         CLK_DELAY_G  => 1 ns)
      port map (
         clkP => gtRefClk1P,   -- [out]
         clkN => gtRefClk1N);  -- [out]

   U_ModelClock : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 10 ns,
         SYNC_RESET_G => true)
      port map (
         clkP => clk,   -- [out]
         rst  => rst);  -- [out]

   -- Nominal rail settling. Fault assertion is immediate; restored rails must
   -- settle again. Each bit independently reaches the real FPGA rail-good pin.
   GEN_RAIL : for i in 0 to 10 generate
      railGood(i) <= '1' after 2 us when (i < 4 or anaPwrEn = '1') and railFault(i) = '0' else
                     '0';
   end generate;
   powerReady <= '1' when railGood = "11111111111" else
                 '0';
   outputsEnabled <= powerReady and not saFbSleep;
   modelStatus    <= (31 downto 14 => '0') & adcPdwn & saFbSleep & anaPwrEn & railGood;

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
   receivedClkP <= rj45TimingRxClkP when xbarClkSel(1) = '0' else
                   timingTxClkP;
   receivedClkN <= rj45TimingRxClkN when xbarClkSel(1) = '0' else
                   timingTxClkN;
   -- BICEP PCB crossing is external to the DUT; retain production PLL compensation.
   timingRxClkP <= receivedClkN when timingDisable = '0' else
                   '0';
   timingRxClkN <= receivedClkP when timingDisable = '0' else
                   '1';
   rj45TimingTxMgtP <= rj45TimingRxMgtP when xbarMgtSel(0) = '0' else
                       pgpTxP(0);
   rj45TimingTxMgtN <= rj45TimingRxMgtN when xbarMgtSel(0) = '0' else
                       pgpTxN(0);
   pgpRxP(0) <= '0' when pgpDisable = '1' else
                rj45TimingRxMgtP when xbarMgtSel(1) = '0' else
                pgpTxP(0);
   pgpRxN(0) <= '1' when pgpDisable = '1' else
                rj45TimingRxMgtN when xbarMgtSel(1) = '0' else
                pgpTxN(0);
   rj45PgpTxMgtP    <= rj45PgpRxMgtP;
   rj45PgpTxMgtN    <= rj45PgpRxMgtN;
   bootMiso         <= '1';
   lemoIn           <= "00";
   localThermistorP <= (others => '0');
   localThermistorN <= (others => '0');
   feThermistorP    <= "00";
   feThermistorN    <= "00";
   locScl           <= 'H';
   locSda           <= 'H';
   pwrScl           <= 'H';
   pwrSda           <= 'H';
   sfpScl           <= "HH";
   sfpSda           <= "HH";
   U_Eeprom : entity surf.i2cRamSlave
      generic map (
         I2C_ADDR_G  => 16#50#,
         ADDR_SIZE_G => 2,
         DATA_SIZE_G => 1)
      port map (
         clk    => clk,      -- [in]
         rst    => rst,      -- [in]
         i2cSda => locSda,   -- [inout]
         i2cScl => locScl);  -- [inout]

   U_Temperature : entity surf.Tmp451Model
      port map (
         clk         => clk,          -- [in]
         rst         => rst,          -- [in]
         nack        => sensorNack,   -- [in]
         temperature => sensorValue,  -- [in]
         scl         => locScl,       -- [inout]
         sda         => locSda,       -- [inout]
         alertL      => tempAlertL);  -- [out]

   U_U26 : entity surf.Pac1954Model
      generic map (
         ADDRESS_G => 16#10#)
      port map (
         clk         => clk,          -- [in]
         rst         => rst,          -- [in]
         nack        => sensorNack,   -- [in]
         sampleValue => sensorValue,  -- [in]
         scl         => pwrScl,       -- [inout]
         sda         => pwrSda);      -- [inout]

   U_U28 : entity surf.Pac1954Model
      generic map (
         ADDRESS_G => 16#11#)
      port map (
         clk         => clk,          -- [in]
         rst         => rst,          -- [in]
         nack        => sensorNack,   -- [in]
         sampleValue => sensorValue,  -- [in]
         scl         => pwrScl,       -- [inout]
         sda         => pwrSda);      -- [inout]

   GEN_DAC : for i in 0 to 3 generate
      U_saFb : entity warm_tdm.Ad9767
         generic map (
            REFERENCE_G => 1.25)
         port map (
            db      => saFbDb,            -- [in]
            iqsel   => saFbSel(i),        -- [in]
            iqwrt   => saFbWrt(i),        -- [in]
            iqclk   => saFbClk(i),        -- [in]
            iqreset => saFbReset(i),      -- [in]
            sleep   => saFbSleep,         -- [in]
            iOut1A  => saFbDacP(2*i),     -- [out]
            iOut1B  => saFbDacN(2*i),     -- [out]
            iOut2A  => saFbDacP(2*i+1),   -- [out]
            iOut2B  => saFbDacN(2*i+1));  -- [out]

      U_sq1Fb : entity warm_tdm.Ad9767
         generic map (
            REFERENCE_G => 1.25)
         port map (
            db      => sq1FbDb,            -- [in]
            iqsel   => sq1FbSel(i),        -- [in]
            iqwrt   => sq1FbWrt(i),        -- [in]
            iqclk   => sq1FbClk(i),        -- [in]
            iqreset => sq1FbReset(i),      -- [in]
            sleep   => sq1FbSleep,         -- [in]
            iOut1A  => sq1FbDacP(2*i),     -- [out]
            iOut1B  => sq1FbDacN(2*i),     -- [out]
            iOut2A  => sq1FbDacP(2*i+1),   -- [out]
            iOut2B  => sq1FbDacN(2*i+1));  -- [out]

      U_sq1Bias : entity warm_tdm.Ad9767
         generic map (
            REFERENCE_G => 1.25)
         port map (
            db      => sq1BiasDb,            -- [in]
            iqsel   => sq1BiasSel(i),        -- [in]
            iqwrt   => sq1BiasWrt(i),        -- [in]
            iqclk   => sq1BiasClk(i),        -- [in]
            iqreset => sq1BiasReset(i),      -- [in]
            sleep   => sq1BiasSleep,         -- [in]
            iOut1A  => sq1BiasDacP(2*i),     -- [out]
            iOut1B  => sq1BiasDacN(2*i),     -- [out]
            iOut2A  => sq1BiasDacP(2*i+1),   -- [out]
            iOut2B  => sq1BiasDacN(2*i+1));  -- [out]

      U_aux : entity warm_tdm.Ad9767
         generic map (
            REFERENCE_G => 1.25)
         port map (
            db      => auxDb,            -- [in]
            iqsel   => auxSel(i),        -- [in]
            iqwrt   => auxWrt(i),        -- [in]
            iqclk   => auxClk(i),        -- [in]
            iqreset => auxReset(i),      -- [in]
            sleep   => auxSleep,         -- [in]
            iOut1A  => auxDacP(2*i),     -- [out]
            iOut1B  => auxDacN(2*i),     -- [out]
            iOut2A  => auxDacP(2*i+1),   -- [out]
            iOut2B  => auxDacN(2*i+1));  -- [out]
   end generate;
   sfp0RxP <= (others => '0');
   sfp0RxN <= (others => '1');

   GEN_SLOW_MONITOR : for i in 0 to 15 generate
      analogMonitor(i+8) <= modelSample(slowSq1Voltage(i));
   end generate;
   GEN_ADC : for i in 0 to 7 generate
      analogMonitor(i) <= modelSample(adcVin(i));
      adcVin(i)        <= (saOutP(i)-saOutN(i))*ADC_R_FB_G/1000.0
                   when ampPdB(i) = '1' and adcPdwn = '0' else
                   0.0;
   end generate;
   U_Adc : entity surf.Ad9681Sim
      generic map (
         CLK_PERIOD_G => 8 ns)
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
   adcSdio <= 'H';
   U_Feb : entity warm_tdm.BicepColumnFebModel
      port map (
         enabled        => powerReady,      -- [in]
         slowSq1Voltage => slowSq1Voltage,  -- [out]
         feDacMosi      => feDacMosi,       -- [in]
         feDacMiso      => feDacMiso,       -- [out]
         feDacSclk      => feDacSclk,       -- [in]
         feDacSyncB     => feDacSyncB,      -- [in]
         feDacLdacB     => feDacLdacB,      -- [in]
         feDacResetB    => feDacResetB,     -- [in]
         tesDacSclk     => tesDacSclk,      -- [in]
         tesDacDin      => tesDacDin,       -- [in]
         tesDacLdacL    => tesDacLdacL,     -- [in]
         tesDacCsL      => tesDacCsL,       -- [in]
         tesDelatch     => tesDelatch,      -- [in]
         saFbDacP       => saFbDacP,        -- [in]
         saFbDacN       => saFbDacN,        -- [in]
         sq1FbDacP      => sq1FbDacP,       -- [in]
         sq1FbDacN      => sq1FbDacN,       -- [in]
         sq1BiasDacP    => sq1BiasDacP,     -- [in]
         sq1BiasDacN    => sq1BiasDacN,     -- [in]
         saSigOutP      => saOutP,          -- [out]
         saSigOutN      => saOutN,          -- [out]
         tesBiasP       => tesBiasP,        -- [out]
         tesBiasN       => tesBiasN,        -- [out]
         saBiasOutP     => saBiasOutP,      -- [out]
         saBiasOutN     => saBiasOutN,      -- [out]
         saBiasInP      => saBiasInP,       -- [in]
         saBiasInN      => saBiasInN,       -- [in]
         saFbP          => saFbP,           -- [out]
         saFbN          => saFbN,           -- [out]
         sq1FbP         => sq1FbP,          -- [out]
         sq1FbN         => sq1FbN,          -- [out]
         sq1BiasP       => sq1BiasP,        -- [out]
         sq1BiasN       => sq1BiasN);       -- [out]

end architecture rtl;
