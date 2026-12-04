-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Description: DAC handshake latency, engine reduction and reset regression.
-- Independent AXI/timing clocks exercise one- and four-engine configurations,
-- local AXI engine status, stopped timing clocks and both carrier policies.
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

entity DacHandshakeTb is
   generic (
      BOARD_TYPE_G      : WarmTdmBoardType := BICEP_C;
      NUM_TIMING_DACS_G : positive         := 4);
end entity DacHandshakeTb;

architecture rtl of DacHandshakeTb is

   signal axilClk            : sl := '0';
   signal axilRst            : sl := '1';
   signal axilInitRequest    : sl := '0';
   signal axilOutputEnable   : sl := '0';
   signal axilEngineIdle     : sl := '1';
   signal axilEngineDone     : sl := '1';
   signal axilInitIdle       : sl;
   signal axilInitDone       : sl;
   signal timingClk          : sl := '0';
   signal timingRst          : sl := '1';
   signal timingRun          : boolean := true;
   signal timingInitRequest  : sl;
   signal timingOutputEnable : sl;
   signal timingInitIdle     : slv(NUM_TIMING_DACS_G-1 downto 0) := (others => '0');
   signal timingInitDone     : slv(NUM_TIMING_DACS_G-1 downto 0) := (others => '0');

begin

   axilClk <= not axilClk after 5 ns;

   timingClock : process is
   begin
      wait for 7 ns;
      if timingRun then
         timingClk <= not timingClk;
      end if;
   end process timingClock;

   U_Dut : entity warm_tdm.WarmTdmDacHandshake
      generic map (
         BOARD_TYPE_G      => BOARD_TYPE_G,
         SIMULATION_G      => true,
         NUM_TIMING_DACS_G => NUM_TIMING_DACS_G)
      port map (
         axilClk            => axilClk,             -- [in]
         axilRst            => axilRst,             -- [in]
         axilInitRequest    => axilInitRequest,     -- [in]
         axilOutputEnable   => axilOutputEnable,    -- [in]
         axilEngineIdle     => axilEngineIdle,      -- [in]
         axilEngineDone     => axilEngineDone,      -- [in]
         axilInitIdle       => axilInitIdle,        -- [out]
         axilInitDone       => axilInitDone,        -- [out]
         timingClk          => timingClk,           -- [in]
         timingRst          => timingRst,           -- [in]
         timingInitRequest  => timingInitRequest,   -- [out]
         timingOutputEnable => timingOutputEnable,  -- [out]
         timingInitIdle     => timingInitIdle,      -- [in]
         timingInitDone     => timingInitDone);     -- [in]

   stimulus : process is
      procedure axilCycles (constant count : positive) is
      begin
         for i in 1 to count loop
            wait until rising_edge(axilClk);
            wait for 2 ns;
         end loop;
      end procedure axilCycles;

      procedure timingCycles (constant count : positive) is
      begin
         for i in 1 to count loop
            wait until rising_edge(timingClk);
            wait for 2 ns;
         end loop;
      end procedure timingCycles;

   begin
      axilCycles(4);
      assert axilInitIdle = '0' and axilInitDone = '0'
         report "AXI reset must clear acknowledgements" severity failure;
      axilRst <= '0';
      timingRst <= '0';

      -- Two CDC stages plus one registered reduction, with no extra latency.
      wait until falling_edge(axilClk);
      timingInitIdle <= (others => '1');
      timingInitDone <= (others => '1');
      axilCycles(2);
      assert axilInitIdle = '0' and axilInitDone = '0'
         report "Timing status crossed too early" severity failure;
      axilCycles(1);
      assert axilInitIdle = '1' and axilInitDone = '1'
         report "Timing status must arrive on the third AXI edge" severity failure;

      -- Every engine contributes independently; idle and done must not mix.
      for i in 0 to NUM_TIMING_DACS_G-1 loop
         wait until falling_edge(axilClk);
         timingInitIdle(i) <= '0';
         axilCycles(3);
         assert axilInitIdle = '0' and axilInitDone = '1'
            report "Missing engine idle was ignored" severity failure;
         timingInitIdle(i) <= '1';
         timingInitDone(i) <= '0';
         axilCycles(3);
         assert axilInitIdle = '1' and axilInitDone = '0'
            report "Missing engine completion was ignored" severity failure;
         timingInitDone(i) <= '1';
         axilCycles(3);
      end loop;

      -- Local SPI status is already AXI-synchronous: only the reduction register.
      wait until falling_edge(axilClk);
      axilEngineIdle <= '0';
      axilEngineDone <= '0';
      wait for 1 ns;
      assert axilInitIdle = '1' and axilInitDone = '1'
         report "Local status bypassed the reduction register" severity failure;
      axilCycles(1);
      assert axilInitIdle = '0' and axilInitDone = '0'
         report "Local status must qualify the very next AXI edge" severity failure;
      axilEngineIdle <= '1';
      axilEngineDone <= '1';
      axilCycles(1);
      assert axilInitIdle = '1' and axilInitDone = '1' severity failure;

      if BOARD_TYPE_G = BICEP_C then
         wait until falling_edge(timingClk);
         axilInitRequest <= '1';
         timingCycles(1);
         assert timingInitRequest = '0' and timingOutputEnable = '0'
            report "Bicep request crossed too early" severity failure;
         timingCycles(1);
         assert timingInitRequest = '1' and timingOutputEnable = '0'
            report "Bicep request must cross in two timing edges" severity failure;
         axilOutputEnable <= '1';
         timingCycles(2);
         assert timingOutputEnable = '1' severity failure;

         -- A stopped engine clock cannot acknowledge cancellation. AXI reset
         -- still clears aggregate status, without resetting timing controls.
         wait until falling_edge(timingClk);
         timingRun <= false;
         axilInitRequest <= '0';
         axilOutputEnable <= '0';
         axilRst <= '1';
         axilCycles(4);
         assert axilInitIdle = '0' and axilInitDone = '0' severity failure;
         assert timingInitRequest = '1' and timingOutputEnable = '1'
            report "Stopped timing domain unexpectedly accepted cancellation" severity failure;
         axilRst <= '0';
         timingRun <= true;
         timingCycles(2);
         assert timingInitRequest = '0' and timingOutputEnable = '0'
            report "Cancellation must cross when timing resumes" severity failure;

         -- Re-arm, then reset only the timing side.
         axilInitRequest <= '1';
         axilOutputEnable <= '1';
         timingCycles(2);
         assert timingInitRequest = '1' and timingOutputEnable = '1' severity failure;
         timingRst <= '1';
         timingCycles(1);
         assert timingInitRequest = '0' and timingOutputEnable = '0'
            report "Timing reset must clear Bicep controls" severity failure;
         timingRst <= '0';
         timingCycles(2);
         assert timingInitRequest = '1' and timingOutputEnable = '1' severity failure;
      else
         -- Ignore AXI controls and repeat the legacy delay on timing reset.
         assert timingOutputEnable = '1' severity failure;
         timingCycles(150);
         assert timingInitRequest = '1'
            report "Rev1 power-up delay never completed" severity failure;
         timingRst <= '1';
         timingCycles(4);
         assert timingInitRequest = '0' and timingOutputEnable = '1' severity failure;
         timingRst <= '0';
         axilInitRequest <= '1';
         axilOutputEnable <= '1';
         timingCycles(100);
         assert timingInitRequest = '0'
            report "Rev1 reset did not restart the power-up delay" severity failure;
         timingCycles(50);
         assert timingInitRequest = '1' and timingOutputEnable = '1' severity failure;
      end if;

      report "DacHandshakeTb PASSED" severity note;
      std.env.stop;
      wait;
   end process stimulus;

end architecture rtl;
