-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Nominal Bicep column front-end circuit and converter model.
--
-- COL schematic pp19,67,75-101 supplies the drawn fast-SQ1 population. Slow
-- SQ1 DAC voltages remain observable but do not drive the detector outputs.
-- Continuous analog equations include output inhibition, source impedances,
-- SA receive gain and TES relay/compliance behavior; no settling is modeled.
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

library warm_tdm;
use warm_tdm.SimPkg.all;

entity BicepColumnFebModel is
   port (
      enabled        : in    sl;
      slowSq1Voltage : out   RealArray(15 downto 0);
      feDacMosi      : in    sl;
      feDacSclk      : in    sl;
      feDacMiso      : out   sl;
      feDacSyncB     : in    slv(1 downto 0);
      feDacLdacB     : in    slv(1 downto 0);
      feDacResetB    : in    slv(1 downto 0);
      tesDacSclk     : in    sl;
      tesDacDin      : in    sl;
      tesDacLdacL    : in    sl;
      tesDacCsL      : in    slv(7 downto 0);
      tesDelatch     : in    slv(7 downto 0);
      saFbDacP       : in    RealArray(7 downto 0);
      saFbDacN       : in    RealArray(7 downto 0);
      sq1FbDacP      : in    RealArray(7 downto 0);
      sq1FbDacN      : in    RealArray(7 downto 0);
      sq1BiasDacP    : in    RealArray(7 downto 0);
      sq1BiasDacN    : in    RealArray(7 downto 0);
      saSigOutP      : out   RealArray(7 downto 0);
      saSigOutN      : out   RealArray(7 downto 0);
      -- CRYO Connector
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
      sq1FbN     : out   CurrentArray(7 downto 0));
end entity BicepColumnFebModel;

architecture rtl of BicepColumnFebModel is

   signal biasOffset : RealArray(15 downto 0);
   signal slowSq1    : RealArray(15 downto 0);
   signal tes        : RealArray(7 downto 0);
   signal bias       : RealArray(7 downto 0);
   signal offsetV    : RealArray(7 downto 0);
   signal signalP    : RealArray(7 downto 0);
   signal signalN    : RealArray(7 downto 0);
   signal biasP      : CurrentArray(7 downto 0);
   signal biasN      : CurrentArray(7 downto 0);
   signal resetB     : slv(1 downto 0);

begin

   slowSq1Voltage <= slowSq1;
   powerReset : process (all) is
      variable resetValue : slv(1 downto 0);
   begin
      resetValue := "00";
      if enabled = '1' then
         resetValue := feDacResetB;
      end if;
      resetB <= resetValue;
   end process powerReset;
   U_SlowSq1 : entity warm_tdm.Ad5679R
      generic map (
         EXTERNAL_REFERENCE_G => true)
      port map (
         sclk   => feDacSclk,      -- [in]
         sdi    => feDacMosi,      -- [in]
         sdo    => feDacMiso,      -- [out]
         syncB  => feDacSyncB(0),  -- [in]
         ldacB  => feDacLdacB(0),  -- [in]
         resetB => resetB(0),      -- [in]
         vout   => slowSq1);       -- [out]

   U_BiasOffset : entity warm_tdm.Ad5679R
      generic map (
         EXTERNAL_REFERENCE_G => true)
      port map (
         sclk   => feDacSclk,      -- [in]
         sdi    => feDacMosi,      -- [in]
         sdo    => feDacMiso,      -- [out]
         syncB  => feDacSyncB(1),  -- [in]
         ldacB  => feDacLdacB(1),  -- [in]
         resetB => resetB(1),      -- [in]
         vout   => biasOffset);    -- [out]

   GEN_CHANNEL : for i in 0 to 7 generate
      U_Sa : entity warm_tdm.ColumnFebSaBiasAmp
         port map (
            saOffsetDacP => offsetV(i),    -- [in]
            saOffsetDacN => -offsetV(i),   -- [in]
            saBiasDacP   => bias(i),       -- [in]
            saBiasDacN   => -bias(i),      -- [in]
            saBiasOutP   => biasP(i),      -- [out]
            saBiasOutN   => biasN(i),      -- [out]
            saBiasInP    => saBiasInP(i),  -- [in]
            saBiasInN    => saBiasInN(i),  -- [in]
            saSigOutP    => signalP(i),    -- [out]
            saSigOutN    => signalN(i));   -- [out]
      saBiasOutP(i) <= biasP(i);
      saBiasOutN(i) <= biasN(i);

      U_Tes : entity warm_tdm.Ad5542Model
         port map (
            sclk    => tesDacSclk,    -- [in]
            din     => tesDacDin,     -- [in]
            csL     => tesDacCsL(i),  -- [in]
            ldacL   => tesDacLdacL,   -- [in]
            powered => enabled,       -- [in]
            vout    => tes(i));       -- [out]
      -- Continuous circuit equations, evaluated without a model clock. Keep
      -- intermediate signals to preserve amplifier/converter event ordering.
      analog : process (all) is
         variable biasVoltage    : real;
         variable offsetVoltage  : real;
         variable positiveSignal : real;
         variable negativeSignal : real;
         variable saPositive     : CurrentType;
         variable saNegative     : CurrentType;
         variable sq1Positive    : CurrentType;
         variable sq1Negative    : CurrentType;
         variable biasPositive   : CurrentType;
         variable biasNegative   : CurrentType;
         variable gainResistance : real;
         variable tesCurrent     : real;
      begin
         biasVoltage    := 0.0;
         offsetVoltage  := 0.0;
         positiveSignal := 0.0;
         negativeSignal := 0.0;
         saPositive     := (
            voltage   => 0.0,
            impedance => 3480.0+149.7);
         saNegative  := saPositive;
         sq1Positive := (
            voltage   => 0.0,
            impedance => 1000.0+149.7);
         sq1Negative  := sq1Positive;
         biasPositive := (
            voltage   => 0.0,
            impedance => 4990.0+149.7);
         biasNegative := biasPositive;

         if enabled = '1' then
            biasVoltage          := biasOffset(i);
            offsetVoltage        := biasOffset(i+8);
            positiveSignal       := signalP(i);
            negativeSignal       := signalN(i);
            saPositive.voltage   := saFbDacP(i)*24.9*5.02;
            saNegative.voltage   := saFbDacN(i)*24.9*5.02;
            sq1Positive.voltage  := sq1FbDacP(i)*24.9*5.02;
            sq1Negative.voltage  := sq1FbDacN(i)*24.9*5.02;
            biasPositive.voltage := sq1BiasDacP(i)*24.9*5.02;
            biasNegative.voltage := sq1BiasDacN(i)*24.9*5.02;
         end if;

         -- Nominal current pump with a fixed 120-ohm external load. Both
         -- 500-ohm output filters remain in circuit when the relay is on.
         gainResistance := 1240.0;
         if tesDelatch(i) = '1' then
            gainResistance := 1.0/(1.0/1240.0+1.0/412.0);
         end if;
         tesCurrent := minimum(tes(i)/(2.0*gainResistance), 5.0/(gainResistance+1120.0));

         bias(i)      <= biasVoltage;
         offsetV(i)   <= offsetVoltage;
         saSigOutP(i) <= positiveSignal;
         saSigOutN(i) <= negativeSignal;
         saFbP(i)     <= saPositive;
         saFbN(i)     <= saNegative;
         sq1FbP(i)    <= sq1Positive;
         sq1FbN(i)    <= sq1Negative;
         sq1BiasP(i)  <= biasPositive;
         sq1BiasN(i)  <= biasNegative;
         -- Shared detector/load interface carries opposite signed currents.
         tesBiasP(i) <= tesCurrent;
         tesBiasN(i) <= -tesCurrent;
      end process analog;
   end generate;

end architecture rtl;
