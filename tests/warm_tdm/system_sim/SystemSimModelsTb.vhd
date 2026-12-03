-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Focused serial-device and row-connector model regression.
--
-- Exercises converter staging/latching, independent row mapping, I2C byte
-- order, snapshots, temperature conversion and NACK recovery. Timed stimulus
-- is retained here as an existing self-checking bench; no vendor primitives
-- or complete board behavior are qualified by these checks.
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
use ieee.numeric_std.all;

library surf;
use surf.StdRtlPkg.all;

library warm_tdm;
use warm_tdm.SimPkg.all;

entity SystemSimModelsTb is
end entity SystemSimModelsTb;

architecture rtl of SystemSimModelsTb is

   signal clk         : sl := '0';
   signal rst         : sl := '1';
   signal scl         : sl := 'H';
   signal sda         : sl := 'H';
   signal sclDrive    : sl := '1';
   signal sdaDrive    : sl := '1';
   signal nack        : sl := '0';
   signal alertL      : sl := '0';
   signal sampleValue : slv(15 downto 0) := x"1234";
   signal spiClk      : sl := '0';
   signal spiData     : sl := '0';
   signal ldacL       : sl := '0';
   signal spiCsL      : sl := '1';
   signal tesV        : real;
   signal slowClk     : sl := '0';
   signal slowData    : sl := '0';
   signal slowCsL     : sl := '1';
   signal slowLdacL   : sl := '1';
   signal slowResetB  : sl := '1';
   signal slowV       : RealArray(15 downto 0);
   signal dacP        : RealArray(31 downto 0) := (others => 0.0);
   signal dacN        : RealArray(31 downto 0) := (others => 0.0);
   signal rowP        : CurrentArray(31 downto 0);
   signal rowN        : CurrentArray(31 downto 0);
   signal rowEnabled  : sl := '0';
   signal fastDb      : slv(13 downto 0) := (others => '0');
   signal fastWrt     : sl := '0';
   signal fastClk     : sl := '0';
   signal fastSel     : sl := '0';
   signal fastSleep   : sl := '0';
   signal fastP       : real;
   signal fastN       : real;

begin

   clk <= not clk after 5 ns;
   rst <= '0' after 100 ns;
   scl <= '0' when sclDrive = '0' else
          'H';
   sda <= '0' when sdaDrive = '0' else
          'H';
   U_Pac : entity warm_tdm.Pac1954Model
      port map (
         clk         => clk,          -- [in]
         rst         => rst,          -- [in]
         nack        => nack,         -- [in]
         sampleValue => sampleValue,  -- [in]
         scl         => scl,          -- [inout]
         sda         => sda);         -- [inout]

   U_Tmp : entity warm_tdm.Tmp451Model
      port map (
         clk         => clk,          -- [in]
         rst         => rst,          -- [in]
         nack        => nack,         -- [in]
         temperature => sampleValue,  -- [in]
         scl         => scl,          -- [inout]
         sda         => sda,          -- [inout]
         alertL      => alertL);      -- [out]

   U_Tes : entity warm_tdm.Ad5542Model
      port map (
         sclk  => spiClk,   -- [in]
         din   => spiData,  -- [in]
         csL   => spiCsL,   -- [in]
         ldacL => ldacL,    -- [in]
         vout  => tesV);    -- [out]

   U_Slow : entity warm_tdm.Ad5679R
      generic map (
         EXTERNAL_REFERENCE_G => true)
      port map (
         sclk   => slowClk,     -- [in]
         sdi    => slowData,    -- [in]
         sdo    => open,        -- [out]
         syncB  => slowCsL,     -- [in]
         ldacB  => slowLdacL,   -- [in]
         resetB => slowResetB,  -- [in]
         vout   => slowV);      -- [out]

   U_Row : entity warm_tdm.BicepRowFebModel
      port map (
         dacP    => dacP,        -- [in]
         dacN    => dacN,        -- [in]
         enabled => rowEnabled,  -- [in]
         rsP     => rowP,        -- [out]
         rsN     => rowN);       -- [out]

   U_Fast : entity warm_tdm.Ad9767
      generic map (
         REFERENCE_G => 1.25)
      port map (
         db     => fastDb,     -- [in]
         iqsel  => fastSel,    -- [in]
         iqwrt  => fastWrt,    -- [in]
         iqclk  => fastClk,    -- [in]
         sleep  => fastSleep,  -- [in]
         iOut1A => fastP,      -- [out]
         iOut1B => fastN,      -- [out]
         iOut2A => open,       -- [out]
         iOut2B => open);      -- [out]

   test : process is
      procedure startBus is
      begin
         sclDrive <= '0';
         sdaDrive <= '1';
         wait for 1 us;
         sclDrive <= '1';
         wait for 1 us;
         sdaDrive <= '0';
         wait for 1 us;
         sclDrive <= '0';
         wait for 1 us;
      end procedure;

      procedure stopBus is
      begin
         sclDrive <= '0';
         sdaDrive <= '0';
         wait for 1 us;
         sclDrive <= '1';
         wait for 1 us;
         sdaDrive <= '1';
         wait for 1 us;
      end procedure;

      procedure writeBus(data : slv(7 downto 0);
         ack : boolean := true) is
      begin
         for i in 7 downto 0 loop
            sdaDrive <= data(i);
            wait for 1 us;
            sclDrive <= '1';
            wait for 1 us;
            sclDrive <= '0';
            wait for 1 us;
         end loop;
         sdaDrive <= '1';
         wait for 1 us;
         sclDrive <= '1';
         wait for 1 us;
         assert (to_x01(sda) = '0') = ack report "I2C ACK mismatch for " & to_hstring(data) severity failure;
         sclDrive <= '0';
         wait for 1 us;
      end procedure;

      procedure readBus(expected : slv(7 downto 0);
         last          : boolean := false) is
         variable data : slv(7 downto 0);
      begin
         sdaDrive <= '1';
         for i in 7 downto 0 loop
            wait for 1 us;
            sclDrive <= '1';
            wait for 1 us;
            data(i)  := to_x01(sda);
            sclDrive <= '0';
            wait for 1 us;
         end loop;
         assert data = expected report "I2C read: expected " & to_hstring(expected) & " got " & to_hstring(data) severity failure;
         if not last then
            sdaDrive <= '0';
         end if;
         wait for 1 us;
         sclDrive <= '1';
         wait for 1 us;
         sclDrive <= '0';
         wait for 1 us;
         sdaDrive <= '1';
      end procedure;

      procedure pointer(device, reg : slv(7 downto 0)) is
      begin
         startBus;
         writeBus(device);
         writeBus(reg);
         startBus;
         writeBus(device or x"01");
      end procedure;

      procedure slowWrite(data : slv(23 downto 0)) is
      begin
         slowCsL <= '0';
         wait for 100 ns;
         for i in 23 downto 0 loop
            slowClk  <= '1';
            slowData <= data(i);
            wait for 100 ns;
            slowClk <= '0';
            wait for 100 ns;
         end loop;
         slowCsL <= '1';
         wait for 200 ns;
      end procedure;

   begin
      wait for 1 us;
      -- Real serial models: staging and output latch semantics.
      ldacL  <= '1';
      spiCsL <= '0';
      wait for 100 ns;
      for i in 15 downto 0 loop
         spiData <= '1';
         wait for 50 ns;
         spiClk <= '1';
         wait for 50 ns;
         spiClk <= '0';
         wait for 50 ns;
      end loop;
      spiCsL <= '1';
      wait for 100 ns;
      assert tesV = 0.0 report "AD5542 changed before LDAC" severity failure;
      ldacL <= '0';
      wait for 100 ns;
      assert abs(tesV-2.5*65535.0/65536.0) < 1.0E-9 severity failure;
      slowWrite(x"30FFFF");
      assert slowV(0) = 0.0 report "External reference accepted before disable" severity failure;
      slowWrite(x"700001");
      assert abs(slowV(0)-2.5*65535.0/65536.0) < 1.0E-9 report "AD5679 reference/update" severity failure;
      slowWrite(x"110123");
      assert slowV(1) = 0.0 severity failure;
      slowLdacL <= '0';
      wait for 100 ns;
      assert abs(slowV(1)-2.5*291.0/65536.0) < 1.0E-9 report "AD5679 LDAC" severity failure;
      slowResetB <= '0';
      wait for 100 ns;
      assert slowV(0) = 0.0 and slowV(1) = 0.0 severity failure;

      fastDb  <= std_logic_vector(to_unsigned(12288,14));
      fastSel <= '1';
      wait for 10 ns;
      fastWrt <= '1';
      wait for 10 ns;
      fastWrt <= '0';
      for i in 0 to 3 loop
         fastClk <= '1';
         wait for 10 ns;
         fastClk <= '0';
         wait for 10 ns;
      end loop;
      assert abs(fastP-0.015) < 1.0E-9 report "AD9767 reference/channel" severity failure;
      fastSleep <= '1';
      wait for 10 ns;
      assert fastP = 0.0 and fastN = 0.0 report "AD9767 sleep" severity failure;
      for i in 0 to 31 loop
         dacP(i) <= real(i+1)*0.0001;
         dacN(i) <= 0.00005;
      end loop;
      rowEnabled <= '1';
      wait for 10 ns;
      for bank in 0 to 3 loop
         for line in 0 to 7 loop
            assert abs(rowP(8*bank+line).voltage - real(8*bank+8-line)*0.0001*24.9*5.02*49900.0/51049.7) < 1.0E-9
               report "Physical row mapping/gain" severity failure;
         end loop;
      end loop;
      rowEnabled <= '0';
      wait for 10 ns;
      for i in 0 to 31 loop
         assert rowP(i).voltage = 0.0 and rowN(i).voltage = 0.0 severity failure;
      end loop;

      startBus;
      writeBus(x"20");
      writeBus(x"00");
      stopBus;
      pointer(x"20", x"07");
      readBus(x"12");
      readBus(x"34",true);
      stopBus;
      pointer(x"20", x"08");
      readBus(x"12");
      readBus(x"35",true);
      stopBus;
      sampleValue <= x"4321";
      wait for 1 us;
      pointer(x"20", x"07");
      readBus(x"12");
      readBus(x"34",true);
      stopBus;
      startBus;
      writeBus(x"20");
      writeBus(x"1F");
      stopBus;
      pointer(x"20", x"07");
      readBus(x"43");
      readBus(x"21",true);
      stopBus;
      pointer(x"20", x"17");
      readBus(x"43");
      readBus(x"21");
      readBus(x"00");
      readBus(x"00",true);
      stopBus;
      startBus;
      writeBus(x"20");
      writeBus(x"01");
      writeBus(x"AA");
      writeBus(x"55");
      stopBus;
      startBus;
      writeBus(x"20");
      writeBus(x"1F");
      stopBus;
      pointer(x"20", x"23");
      readBus(x"07");
      readBus(x"00",true);
      stopBus;
      startBus;
      writeBus(x"20");
      writeBus(x"00");
      stopBus;
      pointer(x"20", x"21");
      readBus(x"AA");
      readBus(x"55",true);
      stopBus;
      startBus;
      writeBus(x"20");
      writeBus(x"49");
      writeBus(x"00");
      writeBus(x"80");
      writeBus(x"00");
      stopBus;
      startBus;
      writeBus(x"20");
      writeBus(x"1F");
      stopBus;
      pointer(x"20", x"26");
      readBus(x"00");
      readBus(x"80");
      readBus(x"00",true);
      stopBus;
      pointer(x"20", x"26");
      readBus(x"00");
      readBus(x"00");
      readBus(x"00",true);
      stopBus;
      pointer(x"20", x"FE");
      readBus(x"54",true);
      stopBus;
      sampleValue <= x"1234";
      wait for 110 us;
      pointer(x"98", x"00");
      readBus(x"12",true);
      stopBus;
      pointer(x"98", x"15");
      readBus(x"30",true);
      stopBus;
      startBus;
      writeBus(x"98");
      writeBus(x"09");
      writeBus(x"04");
      stopBus;
      wait for 110 us;
      pointer(x"98", x"00");
      readBus(x"52",true);
      stopBus;
      nack <= '1';
      wait for 1 us;
      startBus;
      writeBus(x"20", false);
      stopBus;
      nack <= '0';
      wait for 1 us;
      pointer(x"20", x"FE");
      readBus(x"54",true);
      stopBus;
      report "System simulation model checks passed" severity note;
      std.env.stop;
      wait;
   end process;

end architecture rtl;
