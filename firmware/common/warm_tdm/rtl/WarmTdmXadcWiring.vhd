-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Route physical thermistor pairs to XADC auxiliary channels.
--
-- Mapping is static elaboration-time wiring, with unused channels tied low.
-- These are analog pad connections, not clocked digital data; no registers are
-- inserted. Duplicate or out-of-range channel selections fail an assertion.
-------------------------------------------------------------------------------
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Physical pin routing only; this does not model XADC conversion or calibration.
library ieee;
use ieee.std_logic_1164.all;
library surf;
use surf.StdRtlPkg.all;
library warm_tdm;
use warm_tdm.WarmTdmPkg.all;

entity WarmTdmXadcWiring is
   generic (
      LOC_XADC_AUX_CHANS_G : IntegerArray(5 downto 0) := LEGACY_LOC_XADC_C;
      FE_XADC_AUX_CHANS_G  : IntegerArray(1 downto 0) := LEGACY_FE_XADC_C);
   port (
      localThermistorP : in slv(5 downto 0);
      localThermistorN : in slv(5 downto 0);
      feThermistorP    : in slv(1 downto 0);
      feThermistorN    : in slv(1 downto 0);
      vAuxP           : out slv(15 downto 0);
      vAuxN           : out slv(15 downto 0));
end entity WarmTdmXadcWiring;

architecture rtl of WarmTdmXadcWiring is
   function validChannels return boolean is
      variable used : BooleanArray(15 downto 0) := (others => false);
      constant channels : IntegerArray(7 downto 0) :=
         FE_XADC_AUX_CHANS_G & LOC_XADC_AUX_CHANS_G;
   begin
      for i in channels'range loop
         if channels(i) < 0 or channels(i) > 15 then
            return false;
         end if;
         if used(channels(i)) then
            return false;
         end if;
         used(channels(i)) := true;
      end loop;
      return true;
   end function;
begin
   assert validChannels report "XADC channels must be distinct and in 0..15" severity failure;
   GEN_VALID : if validChannels generate
      comb : process (all) is
         variable p : slv(15 downto 0);
         variable n : slv(15 downto 0);
      begin
         p := (others => '0');
         n := (others => '0');
         for i in LOC_XADC_AUX_CHANS_G'range loop
            p(LOC_XADC_AUX_CHANS_G(i)) := localThermistorP(i);
            n(LOC_XADC_AUX_CHANS_G(i)) := localThermistorN(i);
         end loop;
         for i in FE_XADC_AUX_CHANS_G'range loop
            p(FE_XADC_AUX_CHANS_G(i)) := feThermistorP(i);
            n(FE_XADC_AUX_CHANS_G(i)) := feThermistorN(i);
         end loop;
         vAuxP <= p;
         vAuxN <= n;
      end process;
   end generate;
end architecture rtl;
