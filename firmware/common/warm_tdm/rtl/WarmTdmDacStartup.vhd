-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Standard   : VHDL 2008
-- Description: Rail-qualified DAC initialization sequencer
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Rail-qualified, repeatable DAC initialization. All ports use axilClk.
-- initRequest/initIdle/initDone form a return-to-zero handshake: every engine
-- must acknowledge idle before a new initialization can be accepted.

library ieee;
use ieee.std_logic_1164.all;

library surf;
use surf.StdRtlPkg.all;

entity WarmTdmDacStartup is
   generic (
      TPD_G               : time     := 1 ns;
      SETTLE_CYCLES_G     : positive := 250000000; -- 2 s at 125 MHz
      TIMEOUT_CYCLES_G    : positive := 625000000; -- 5 s per phase
      DAC_SETTLE_CYCLES_G : positive := 125000); -- 1 ms after programming
   port (
      clk          : in  sl;
      rst          : in  sl;
      powerEnable  : in  sl;
      railsGood    : in  sl;
      timingLocked : in  sl;
      initIdle     : in  sl;
      initDone     : in  sl;
      initError    : in  sl;
      initRequest  : out sl := '0';
      ready        : out sl := '0';
      state        : out slv(2 downto 0);
      fault        : out slv(5 downto 0));
end entity WarmTdmDacStartup;

architecture rtl of WarmTdmDacStartup is

   type StateType is (OFF_S, QUALIFY_S, INIT_S, SETTLE_S, READY_S, FAULT_S);
   type RegType is record
      state   : StateType;
      count   : natural range 0 to maximum(SETTLE_CYCLES_G, DAC_SETTLE_CYCLES_G);
      timeout : natural range 0 to TIMEOUT_CYCLES_G;
      request : sl;
      ready   : sl;
      fault   : slv(5 downto 0);
   end record;
   constant REG_INIT_C : RegType := (
      state   => OFF_S,
      count   => 0,
      timeout => 0,
      request => '0',
      ready   => '0',
      fault   => (others => '0'));
   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

begin

   comb : process (all) is
      variable v : RegType;
   begin
      v := r;
      case r.state is
         when OFF_S =>
            v.state := QUALIFY_S;
         when QUALIFY_S =>
            v.timeout := r.timeout + 1;
            if railsGood = '1' and timingLocked = '1' and initIdle = '1' then
               v.count := r.count + 1;
               if r.count = SETTLE_CYCLES_G-1 then
                  v.request := '1';
                  v.count := 0;
                  v.timeout := 0;
                  v.state := INIT_S;
               end if;
            else
               v.count := 0;
            end if;
            if r.timeout = TIMEOUT_CYCLES_G-1 then
               v.fault(0) := '1';
               v.state := FAULT_S;
            end if;
         when INIT_S =>
            v.timeout := r.timeout + 1;
            if initDone = '1' then
               v.count := 0;
               v.state := SETTLE_S;
            elsif r.timeout = TIMEOUT_CYCLES_G-1 then
               v.fault(1) := '1';
               v.state := FAULT_S;
            end if;
         when SETTLE_S =>
            v.count := r.count + 1;
            if r.count = DAC_SETTLE_CYCLES_G-1 then
               v.ready := '1';
               v.state := READY_S;
            end if;
         when READY_S => null;
         when FAULT_S =>
            v.request := '0';
            v.ready := '0';
      end case;

      -- Loss of a prerequisite revokes readiness without using the timing
      -- clock. Restart automatically, but software must explicitly re-enable
      -- outputs. Sticky diagnostics survive this automatic recovery.
      if r.request = '1' and (railsGood = '0' or timingLocked = '0') then
         v.fault(2) := r.fault(2) or not railsGood;
         v.fault(3) := r.fault(3) or not timingLocked;
         v.request := '0';
         v.ready := '0';
         v.count := 0;
         v.timeout := 0;
         v.state := QUALIFY_S;
      elsif r.request = '1' and initError = '1' then
         v.fault(4) := '1';
         v.state := FAULT_S;
      elsif (r.state = SETTLE_S or r.state = READY_S) and initDone = '0' then
         v.fault(5) := '1';
         v.request := '0';
         v.ready := '0';
         v.count := 0;
         v.timeout := 0;
         v.state := QUALIFY_S;
      end if;
      if v.state = FAULT_S then
         v.request := '0';
         v.ready := '0';
      end if;
      -- Power-off is also the explicit timeout/error acknowledgement.
      if powerEnable = '0' or rst = '1' then
         v := REG_INIT_C;
      end if;
      rin         <= v;
      initRequest <= r.request;
      ready       <= r.ready;
      state       <= toSlv(StateType'pos(r.state), 3);
      fault       <= r.fault;
   end process;
   seq : process (clk) is
   begin
      if rising_edge(clk) then
         r <= rin after TPD_G;
      end if;
   end process;

end architecture rtl;
