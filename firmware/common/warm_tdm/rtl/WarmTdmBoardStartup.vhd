-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Standard   : VHDL 2008
-- Description: Board power and DAC startup policy
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Board power/startup policy, separate from the software register bank.
-- Requests and engine acknowledgements use axilClk. Physical inputs are
-- synchronized here so power inhibition does not depend on the timing clock.

library ieee;
use ieee.std_logic_1164.all;

library surf;
use surf.StdRtlPkg.all;

library warm_tdm;
use warm_tdm.WarmTdmPkg.all;

entity WarmTdmBoardStartup is
   generic (
      TPD_G            : time    := 1 ns;
      RAIL_QUALIFIED_G : boolean := false;
      SIMULATION_G     : boolean := false;
      AXIL_CLK_FREQ_G  : real    := 125.0E6);  -- Hz
   port (
      -- AXI clock domain
      axilClk   : in  sl;
      axilRst   : in  sl;
      request   : in  WarmTdmStartupRequestType;
      status    : out WarmTdmStartupStatusType := WARM_TDM_STARTUP_STATUS_INIT_C;
      initIdle  : in  sl;
      initDone  : in  sl;
      initError : in  sl;

      -- Asynchronous physical status; synchronized internally to axilClk
      timingLocked : in  sl;
      railGood     : in  slv(10 downto 0));
end entity WarmTdmBoardStartup;

architecture rtl of WarmTdmBoardStartup is

   signal lockedSync   : sl;
   signal railGoodSync : slv(10 downto 0);
   type RegType is record
      analogPower    : sl;
      railsQualified : sl;
      enabled        : sl;
      clearEnable    : sl;
   end record;
   constant REG_INIT_C : RegType := (
      analogPower    => '0',
      railsQualified => '0',
      enabled        => ite(RAIL_QUALIFIED_G, '0', '1'),
      clearEnable    => '1');
   signal r     : RegType := REG_INIT_C;
   signal rin   : RegType;
   signal ready : sl;

begin

   U_LockSync : entity surf.Synchronizer
      generic map (
         TPD_G => TPD_G)
      port map (
         clk     => axilClk,       -- [in]
         rst     => axilRst,       -- [in]
         dataIn  => timingLocked,  -- [in]
         dataOut => lockedSync);   -- [out]
   U_RailSync : entity surf.SynchronizerVector
      generic map (
         TPD_G   => TPD_G,
         WIDTH_G => 11)
      port map (
         clk     => axilClk,        -- [in]
         rst     => axilRst,        -- [in]
         dataIn  => railGood,       -- [in]
         dataOut => railGoodSync);  -- [out]

   -- Policy decisions are registered on axilClk. Prerequisite loss sampled
   -- at edge N inhibits outputs after N; consumers observe that at N+1.
   comb : process (all) is
      variable v : RegType;
   begin
      v := r;

      -- Lock is required to turn on. Losing lock inhibits DAC outputs without
      -- turning off the analog supply.
      if request.analogPower = '0' then
         v.analogPower := '0';
      elsif lockedSync = '1' then
         v.analogPower := '1';
      end if;

      v.railsQualified := uAnd(railGoodSync) and v.analogPower;
      if RAIL_QUALIFIED_G then
         v.enabled := '0';
         v.clearEnable := '1';
         if ready = '1' and request.analogPower = '1' and
            uAnd(railGoodSync) = '1' and lockedSync = '1' then
            v.enabled := request.dacEnable;
            v.clearEnable := '0';
         end if;
      end if;

      if axilRst = '1' then
         v := REG_INIT_C;
      end if;
      rin <= v;

      -- Representation-only packing: policy fields belong to r; sequencer
      -- fields below retain the child's registered boundary without a copy.
      status.analogPower <= r.analogPower;
      status.enabled     <= r.enabled;
      status.clearEnable <= r.clearEnable;
   end process comb;

   seq : process (axilClk) is
   begin
      if rising_edge(axilClk) then
         r <= rin after TPD_G;
      end if;
   end process seq;

   GEN_QUALIFIED : if RAIL_QUALIFIED_G generate
      U_DacStartup : entity warm_tdm.WarmTdmDacStartup
         generic map (
            TPD_G               => TPD_G,
            SETTLE_CYCLES_G     => ite(SIMULATION_G, 16, integer(2.0*AXIL_CLK_FREQ_G)),
            -- 34 FE transactions at the simulated 100-ns SPI period need
            -- over 80 us. Allow 131 us at 125 MHz, including AXI overhead.
            TIMEOUT_CYCLES_G    => ite(SIMULATION_G, 16384, integer(5.0*AXIL_CLK_FREQ_G)),
            DAC_SETTLE_CYCLES_G => ite(SIMULATION_G, 16, integer(0.001*AXIL_CLK_FREQ_G)))
         port map (
            clk          => axilClk,              -- [in]
            rst          => axilRst,              -- [in]
            powerEnable  => request.analogPower,  -- [in]
            railsGood    => r.railsQualified,     -- [in]
            timingLocked => lockedSync,           -- [in]
            initIdle     => initIdle,             -- [in]
            initDone     => initDone,             -- [in]
            initError    => initError,            -- [in]
            initRequest  => status.initRequest,   -- [out]
            ready        => ready,                -- [out]
            state        => status.state,         -- [out]
            fault        => status.fault);        -- [out]
      status.railGood <= railGoodSync;
      status.ready    <= ready;
   end generate GEN_QUALIFIED;
   GEN_TIMED : if not RAIL_QUALIFIED_G generate
      -- Legacy DAC startup is timed in the timing clock domain at the board top.
      status.railGood    <= (others => '0');
      status.initRequest <= '1';
      ready              <= '0';
      status.ready       <= ready;
      status.state       <= (others => '0');
      status.fault       <= (others => '0');
   end generate GEN_TIMED;

end architecture rtl;
