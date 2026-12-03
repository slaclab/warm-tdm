-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Nominal Bicep row front-end connector and circuit model.
--
-- ROW schematic p9 supplies the independently traced connector order,
-- 24.9-ohm termination, 5.02 amplifier gain, three 49.9-ohm filters plus
-- 1 kohm per leg and 49.9-kohm bleeders. Continuous Thevenin outputs are
-- inhibited by enabled; the model has no sampling clock or settling delay.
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

entity BicepRowFebModel is
   port (
      dacP    : in    RealArray(31 downto 0);
      dacN    : in    RealArray(31 downto 0);
      enabled : in    sl;
      rsP     : out   CurrentArray(31 downto 0);
      rsN     : out   CurrentArray(31 downto 0));
end entity BicepRowFebModel;

architecture rtl of BicepRowFebModel is

   constant SERIES_RESISTANCE_C : real := 1149.7;
   constant BLEED_RESISTANCE_C  : real := 49900.0;
   constant OUTPUT_IMPEDANCE_C  : real :=
      SERIES_RESISTANCE_C*BLEED_RESISTANCE_C/(SERIES_RESISTANCE_C+BLEED_RESISTANCE_C);

begin

   -- Continuous analog behavior: do not add clocked latency to the load.
   analog : process (all) is
      variable positiveDrive : CurrentArray(31 downto 0);
      variable negativeDrive : CurrentArray(31 downto 0);
   begin
      positiveDrive := (others => (
         voltage   => 0.0,
         impedance => OUTPUT_IMPEDANCE_C));
      negativeDrive := positiveDrive;
      if enabled = '1' then
         for bank in 0 to 3 loop
            for line in 0 to 7 loop
               positiveDrive(8*bank+line).voltage :=
                  dacP(8*bank+7-line)*24.9*5.02*BLEED_RESISTANCE_C/(SERIES_RESISTANCE_C+BLEED_RESISTANCE_C);
               negativeDrive(8*bank+line).voltage :=
                  dacN(8*bank+7-line)*24.9*5.02*BLEED_RESISTANCE_C/(SERIES_RESISTANCE_C+BLEED_RESISTANCE_C);
            end loop;
         end loop;
      end if;

      rsP <= positiveDrive;
      rsN <= negativeDrive;
   end process analog;

end architecture rtl;
