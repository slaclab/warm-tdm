-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Rev1 row front-end analog circuit model.
--
-- Converts the carrier DAC currents into nominal differential row-select
-- sources with the Rev1 gain and impedance. Continuous equations retain
-- the original connector order without adding sampling or settling.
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

entity Rev1RowFebModel is

   generic (
      TPD_G : time := 1 ns);

   port (
      -- FEB Connector
      feThermistor : out   slv(1 downto 0) := "00";
      feI2cScl     : inout slv(3 downto 0);
      feI2cSda     : inout slv(3 downto 0);
      resetB       : in    sl;
      fePwrSyncA   : in    sl;
      fePwrSyncB   : in    sl;
      feDacMosi    : in    sl;
      feDacMiso    : out   sl;
      feDacSclk    : in    sl;
      feDacSyncB   : in    slv(2 downto 0);
      feDacLdacB   : in    slv(2 downto 0) := (others => '1');
      feDacResetB  : in    slv(2 downto 0) := (others => '1');
      tesDelatch   : in    slv(7 downto 0) := (others => '0');
      rsDacP       : in    RealArray(31 downto 0);
      rsDacN       : in    RealArray(31 downto 0);

      -- CRYO Connector
      rsP : out   CurrentArray(31 downto 0);
      rsN : out   CurrentArray(31 downto 0));

end entity Rev1RowFebModel;

architecture rtl of Rev1RowFebModel is

   constant REMAP_C : IntegerArray(0 to 31) := (
      31, 27, 23, 19, 15, 11, 7, 3,
      29, 25, 21, 17, 13, 9, 5, 1,
      30, 26, 22, 18, 14, 10, 6, 2,
      28, 24, 20, 16, 12, 8, 4, 0);

begin

   GEN_CHANNELS : for i in 31 downto 0 generate

      U_ColumnFebFastDacAmp_SA_FB : entity warm_tdm.RowFebFastDacAmp
         --         generic map (
         --             IN_LOAD_R_G => IN_LOAD_R_G,
         --             FB_R_G      => FB_R_G,
         --             GAIN_R_G    => GAIN_R_G,
         --            SHUNT_R_G => 1.00e3)
         port map (
            dacP => rsDacP(i),         -- [in]
            dacN => rsDacN(i),         -- [in]
            outP => rsP(REMAP_C(i)),   -- [out]
            outN => rsN(REMAP_C(i)));  -- [out]

   end generate GEN_CHANNELS;

end architecture rtl;
