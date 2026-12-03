-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Standalone Rev1 column assembly with resistive load.
--
-- Closes the timing loop and exposes the existing Rogue simulation bridges
-- for interactive register and acquisition checks. This fixture does not
-- implement a self-checking system acceptance scenario.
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
----------------------------------------------------------------------------------------------------

entity Rev1ColumnBoardTb is

end entity Rev1ColumnBoardTb;

----------------------------------------------------------------------------------------------------

architecture rtl of Rev1ColumnBoardTb is

   -- component generics
   constant TPD_C                : time                  := 1 ns;
   constant NUM_COLUMN_MODULES_C : integer               := 1;
   constant ADC_R_GAIN_C         : RealArray(7 downto 0) := (others => 1.00E3);
   constant ADC_R_FB_C           : RealArray(7 downto 0) := (others => 3.66E3);

   -- component ports
   signal rj45TimingClkP  : slv(NUM_COLUMN_MODULES_C-1 downto 0);  -- [in]
   signal rj45TimingClkN  : slv(NUM_COLUMN_MODULES_C-1 downto 0);  -- [in]
   signal rj45TimingDataP : slv(NUM_COLUMN_MODULES_C-1 downto 0);  -- [in]
   signal rj45TimingDataN : slv(NUM_COLUMN_MODULES_C-1 downto 0);  -- [in]

begin

   -- component instantiation
   ColumnModGen : for i in 0 to NUM_COLUMN_MODULES_C-1 generate
      signal tesP     : RealArray(7 downto 0);
      signal tesN     : RealArray(7 downto 0);
      signal senseP   : RealArray(7 downto 0);
      signal senseN   : RealArray(7 downto 0);
      signal biasP    : CurrentArray(7 downto 0);
      signal biasN    : CurrentArray(7 downto 0);
      signal saFbP    : CurrentArray(7 downto 0);
      signal saFbN    : CurrentArray(7 downto 0);
      signal sq1BiasP : CurrentArray(7 downto 0);
      signal sq1BiasN : CurrentArray(7 downto 0);
      signal sq1FbP   : CurrentArray(7 downto 0);
      signal sq1FbN   : CurrentArray(7 downto 0);
   begin
      U_Load : entity warm_tdm.ColumnLoadBoard
         port map (
            tesBiasP   => tesP,      -- [in]
            tesBiasN   => tesN,      -- [in]
            saBiasOutP => biasP,     -- [in]
            saBiasOutN => biasN,     -- [in]
            saBiasInP  => senseP,    -- [out]
            saBiasInN  => senseN,    -- [out]
            saFbP      => saFbP,     -- [in]
            saFbN      => saFbN,     -- [in]
            sq1BiasP   => sq1BiasP,  -- [in]
            sq1BiasN   => sq1BiasN,  -- [in]
            sq1FbP     => sq1FbP,    -- [in]
            sq1FbN     => sq1FbN);   -- [in]

      U_Rev1ColumnBoardSim_1 : entity warm_tdm.Rev1ColumnBoardSim
         generic map (
            TPD_G                   => TPD_C,
            RING_ADDR_0_G           => (i = 0),
            SIM_PGP_PORT_NUM_G      => 7000,
            SIM_ETH_SRP_PORT_NUM_G  => 10000 + (1000*i),
            SIM_ETH_DATA_PORT_NUM_G => 20000 + (1000*i),
            ADC_R_GAIN_G            => ADC_R_GAIN_C,
            ADC_R_FB_G              => ADC_R_FB_C)
         port map (
            tesBiasP          => tesP,                                                      -- [out]
            tesBiasN          => tesN,                                                      -- [out]
            saBiasOutP        => biasP,                                                     -- [out]
            saBiasOutN        => biasN,                                                     -- [out]
            saBiasInP         => senseP,                                                    -- [in]
            saBiasInN         => senseN,                                                    -- [in]
            saFbP             => saFbP,                                                     -- [out]
            saFbN             => saFbN,                                                     -- [out]
            sq1BiasP          => sq1BiasP,                                                  -- [out]
            sq1BiasN          => sq1BiasN,                                                  -- [out]
            sq1FbP            => sq1FbP,                                                    -- [out]
            sq1FbN            => sq1FbN,                                                    -- [out]
            rj45TimingRxClkP  => rj45TimingClkP(ite(i = 0, NUM_COLUMN_MODULES_C-1, i-1)),   -- [in]
            rj45TimingRxClkN  => rj45TimingClkN(ite(i = 0, NUM_COLUMN_MODULES_C-1, i-1)),   -- [in]
            rj45TimingRxDataP => rj45TimingDataP(ite(i = 0, NUM_COLUMN_MODULES_C-1, i-1)),  -- [in]
            rj45TimingRxDataN => rj45TimingDataN(ite(i = 0, NUM_COLUMN_MODULES_C-1, i-1)),  -- [in]
            rj45TimingTxClkP  => rj45TimingClkP(i),                                         -- [out]
            rj45TimingTxClkN  => rj45TimingClkN(i),                                         -- [out]
            rj45TimingTxDataP => rj45TimingDataP(i),                                        -- [out]
            rj45TimingTxDataN => rj45TimingDataN(i));                                       -- [out]

   end generate;

end architecture rtl;

----------------------------------------------------------------------------------------------------
