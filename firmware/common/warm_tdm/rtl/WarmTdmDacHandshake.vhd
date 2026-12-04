-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Standard   : VHDL 2008
-- Description: DAC startup controls and acknowledgements across clock domains.
--
-- Bicep control levels cross from AXI to timing through two-stage synchronizers.
-- Rev1 starts initialization after its timing-domain power-up delay and keeps
-- normal outputs enabled. Timing-engine idle/done levels cross back to AXI;
-- their all-engine reduction, including optional AXI-domain engine status, is
-- registered for one additional AXI cycle. Each domain uses its local reset.
-- This bridge does not sequence rails or revoke outputs on a stopped clock;
-- WarmTdmBoardStartup owns that policy and the return-to-zero handshake.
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

entity WarmTdmDacHandshake is
   generic (
      TPD_G             : time              := 1 ns;
      BOARD_TYPE_G      : WarmTdmBoardType  := REV1_C;
      SIMULATION_G      : boolean           := false;
      NUM_TIMING_DACS_G : positive          := 1);
   port (
      -- AXI clock domain: board policy and optional local-engine status
      axilClk          : in  sl;
      axilRst          : in  sl;
      axilInitRequest  : in  sl;
      axilOutputEnable : in  sl;
      axilEngineIdle   : in  sl := '1';
      axilEngineDone   : in  sl := '1';
      axilInitIdle     : out sl;
      axilInitDone     : out sl;

      -- Timing clock domain: parallel DAC engines
      timingClk          : in  sl;
      timingRst          : in  sl;
      timingInitRequest  : out sl;
      timingOutputEnable : out sl;
      timingInitIdle     : in  slv(NUM_TIMING_DACS_G-1 downto 0);
      timingInitDone     : in  slv(NUM_TIMING_DACS_G-1 downto 0));
end entity WarmTdmDacHandshake;

architecture rtl of WarmTdmDacHandshake is

   -- Low half: done; high half: idle. Each bit is a stable engine status level.
   signal statusSync : slv(2*NUM_TIMING_DACS_G-1 downto 0);

   type RegType is record
      dacInitIdle : sl;
      dacInitDone : sl;
   end record RegType;

   constant REG_INIT_C : RegType := (
      dacInitIdle => '0',
      dacInitDone => '0');

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

begin

   -- Register the all-engine reduction after the CDC. The board sequencer
   -- consumes these acknowledgements on the following axilClk edge.
   comb : process (all) is
      variable v : RegType;
   begin
      v := r;
      v.dacInitIdle := uAnd(statusSync(2*NUM_TIMING_DACS_G-1 downto NUM_TIMING_DACS_G)) and axilEngineIdle;
      v.dacInitDone := uAnd(statusSync(NUM_TIMING_DACS_G-1 downto 0)) and axilEngineDone;
      if axilRst = '1' then
         v := REG_INIT_C;
      end if;
      rin <= v;
      axilInitIdle <= r.dacInitIdle;
      axilInitDone <= r.dacInitDone;
   end process comb;

   seq : process (axilClk) is
   begin
      if rising_edge(axilClk) then
         r <= rin after TPD_G;
      end if;
   end process seq;

   -- Board startup policy runs on axilClk; parallel DACs use the timing clock.
   GEN_BICEP_DAC_CONTROLS : if BOARD_TYPE_G = BICEP_C generate
      U_DacControlSync : entity surf.SynchronizerVector
         generic map (
            TPD_G   => TPD_G,
            WIDTH_G => 2)
         port map (
            clk        => timingClk,            -- [in]
            rst        => timingRst,            -- [in]
            dataIn(0)  => axilInitRequest,      -- [in]
            dataIn(1)  => axilOutputEnable,     -- [in]
            dataOut(0) => timingInitRequest,    -- [out]
            dataOut(1) => timingOutputEnable);  -- [out]
   end generate GEN_BICEP_DAC_CONTROLS;

   -- Legacy initialization repeats after timing reset; normal outputs stay enabled.
   GEN_REV1_DAC_CONTROLS : if BOARD_TYPE_G = REV1_C generate
      U_DacInitDelay : entity surf.PwrUpRst
         generic map (
            TPD_G          => TPD_G,
            SIM_SPEEDUP_G  => SIMULATION_G,
            DURATION_G     => 250000000,  -- 2 seconds at 125 MHz
            OUT_POLARITY_G => '0')
         port map (
            clk    => timingClk,           -- [in]
            arst   => timingRst,           -- [in]
            rstOut => timingInitRequest);  -- [out]
      timingOutputEnable <= '1';
   end generate GEN_REV1_DAC_CONTROLS;

   U_DacDoneSync : entity surf.SynchronizerVector
      generic map (
         TPD_G   => TPD_G,
         WIDTH_G => 2*NUM_TIMING_DACS_G)
      port map (
         clk     => axilClk,                          -- [in]
         rst     => axilRst,                          -- [in]
         dataIn  => timingInitIdle & timingInitDone,  -- [in]
         dataOut => statusSync);                      -- [out]

end architecture rtl;
