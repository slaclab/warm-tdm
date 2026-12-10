-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Registered regulator SYNC outputs in the timing word-clock domain.
--
-- PWR_SYNC_INIT_G selects startup/reset and BICEP free-running pin levels.
-- Static/OSC requests take effect at half-period boundaries.
-- A shared phase aligns all oscillating outputs. Clock-manager reset asserts
-- asynchronously for both profiles, restoring their reset levels even with
-- the clock stopped. The parent must synchronize reset release.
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

library warm_tdm;
use warm_tdm.WarmTdmPkg.all;
use warm_tdm.TimingPkg.all;

entity WarmTdmPowerSync is
   generic (
      TPD_G           : time             := 1 ns;
      BOARD_TYPE_G    : WarmTdmBoardType := REV1_C;
      -- Static/reset pin levels, bits 2:0 = C/B/A.
      PWR_SYNC_INIT_G : slv(2 downto 0) := ite(BOARD_TYPE_G = BICEP_C, "110", "100"));
   port (
      -- Timing word-clock domain; syncPulse is the registered divider rollover.
      clk       : in  sl;
      rst       : in  sl;
      syncPulse : in  sl;
      cfgA      : in  slv(1 downto 0);
      cfgB      : in  slv(1 downto 0);
      cfgC      : in  slv(1 downto 0);
      idle      : out sl := '1';
      pwrSyncA  : out sl := PWR_SYNC_INIT_G(0);
      pwrSyncB  : out sl := PWR_SYNC_INIT_G(1);
      pwrSyncC  : out sl := PWR_SYNC_INIT_G(2));
end entity WarmTdmPowerSync;

architecture rtl of WarmTdmPowerSync is

   type RegType is record
      levels : slv(2 downto 0);
      phase  : sl;
      idle   : sl;
   end record;

   constant REG_INIT_C : RegType := (
      levels => PWR_SYNC_INIT_G,
      phase  => '1',
      idle   => '1');

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

begin

   assert BOARD_TYPE_G = BICEP_C or PWR_SYNC_INIT_G = "100"
      report "Legacy power-sync behavior requires PWR_SYNC_INIT_G=100"
      severity failure;

   GEN_CHECK_INIT : for i in PWR_SYNC_INIT_G'range generate
      assert PWR_SYNC_INIT_G(i) = '0' or PWR_SYNC_INIT_G(i) = '1'
         report "PWR_SYNC_INIT_G must contain only 0 or 1"
         severity failure;
   end generate GEN_CHECK_INIT;

   comb : process (r, syncPulse, cfgA, cfgB, cfgC) is
      variable v     : RegType;
      variable modes : Slv2Array(2 downto 0);
   begin
      v := r;
      modes := (
         0 => cfgA,
         1 => cfgB,
         2 => cfgC);

      if BOARD_TYPE_G = BICEP_C then
         if syncPulse = '1' then
            v.phase := not r.phase;
            for i in modes'range loop
               v.levels(i) := REG_INIT_C.levels(i);
               if modes(i) = TIMING_PWR_SYNC_OSC_C then
                  v.levels(i) := v.phase;
               end if;
            end loop;
         end if;

         -- Requests and physical levels must be at their free-running states
         -- before a divider reset/change. Mode readback alone is insufficient.
         v.idle := '0';
         if cfgA = ('0' & PWR_SYNC_INIT_G(0)) and cfgB = ('0' & PWR_SYNC_INIT_G(1)) and
            cfgC = ('0' & PWR_SYNC_INIT_G(2)) and v.levels = PWR_SYNC_INIT_G then
            v.idle := '1';
         end if;
      else
         for i in modes'range loop
            case modes(i) is
               when TIMING_PWR_SYNC_LOW_C =>
                  v.levels(i) := '0';
               when TIMING_PWR_SYNC_HIGH_C =>
                  v.levels(i) := '1';
                  if i = 0 then
                     v.levels(i) := '0';
                  end if;
               when TIMING_PWR_SYNC_OSC_C =>
                  if syncPulse = '1' then
                     v.levels(i) := not r.levels(i);
                  end if;
               when others =>
                  null; -- Preserve the legacy reserved-mode hold.
            end case;
         end loop;
      end if;

      rin <= v;
      idle <= r.idle;
      pwrSyncA <= r.levels(0);
      pwrSyncB <= r.levels(1);
      pwrSyncC <= r.levels(2);
   end process comb;

   seq : process (clk, rst) is
   begin
      if rst = '1' then
         r <= REG_INIT_C after TPD_G;
      elsif rising_edge(clk) then
         r <= rin after TPD_G;
      end if;
   end process seq;

end architecture rtl;
