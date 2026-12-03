-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Nominal TMP451 conversion and coherent temperature-read model.
--
-- temperature is unsigned Q8.8 degrees C. Conversion is accelerated to 100 us
-- with the assembly's 100-MHz clk. rst synchronously restores device defaults.
-- A high-byte pointer command captures the temperature for later fraction
-- reads. The register read mux and alert comparator model asynchronous device
-- outputs; they do not add clock cycles to the I2C transaction interface.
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

entity Tmp451Model is
   port (
      clk         : in    sl;
      rst         : in    sl;
      nack        : in    sl;
      temperature : in    slv(15 downto 0);
      scl         : inout sl;
      sda         : inout sl;
      alertL      : out   sl);
end entity Tmp451Model;

architecture rtl of Tmp451Model is

   constant CONVERSION_CYCLES_C : positive := 10000;

   type RegisterArray is array(0 to 255) of slv(7 downto 0);

   type RegType is record
      registers       : RegisterArray;
      converted       : slv(15 downto 0);
      fractionLatch   : slv(15 downto 0);
      conversionTicks : natural range 0 to CONVERSION_CYCLES_C-1;
   end record RegType;

   constant REG_INIT_C : RegType := (
      registers       => (others => (others => '0')),
      converted       => x"1900",
      fractionLatch   => x"1900",
      conversionTicks => 0);

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

   signal address   : slv(7 downto 0);
   signal writeData : slv(7 downto 0);
   signal readData  : slv(7 downto 0);
   signal byteIndex : natural range 0 to 7;
   signal command   : sl;
   signal writeByte : sl;
   signal readByte  : sl;

begin

   U_Bus : entity warm_tdm.I2cRegisterModel
      generic map (
         ADDRESS_G => 16#4C#)
      port map (
         clk       => clk,        -- [in]
         rst       => rst,        -- [in]
         nack      => nack,       -- [in]
         scl       => scl,        -- [inout]
         sda       => sda,        -- [inout]
         address   => address,    -- [out]
         byteIndex => byteIndex,  -- [out]
         command   => command,    -- [out]
         writeByte => writeByte,  -- [out]
         readByte  => readByte,   -- [out]
         writeData => writeData,  -- [out]
         readData  => readData);  -- [in]
   -- The device read mux and alert pin are continuous functions of the
   -- retained register state; no additional I2C handshake cycle is introduced.
   readout : process (all) is
      variable registerAddress : natural;
      variable data            : slv(7 downto 0);
      variable alert           : sl;
   begin
      alert := '1';
      if unsigned(r.converted(15 downto 8)) > unsigned(r.registers(5)) and r.registers(3)(7) = '0' then
         alert := '0';
      end if;

      registerAddress := to_integer(unsigned(address));
      data            := r.registers(registerAddress);
      case registerAddress is
         when 0 | 1 =>
            data := r.fractionLatch(15 downto 8);
         when 16#10# | 16#15# =>
            data := r.fractionLatch(7 downto 4) & "0000";
         when 2 =>
            data := "0" & not alert & "000000";
         when 16#FE# =>
            data := x"55";
         when others =>
            null;
      end case;

      readData <= data;
      alertL   <= alert;
   end process readout;

   comb : process (all) is
      variable v               : RegType;
      variable registerAddress : natural;
   begin
      v := r;

      v.conversionTicks := (r.conversionTicks+1) mod CONVERSION_CYCLES_C;
      if r.conversionTicks = CONVERSION_CYCLES_C-1 and r.registers(3)(6) = '0' then
         v.converted := temperature;
         if r.registers(3)(2) = '1' then
            v.converted := slv(unsigned(temperature)+16#4000#);
         end if;
      end if;
      registerAddress := to_integer(unsigned(address));
      if command = '1' and (registerAddress = 0 or registerAddress = 1) then
         v.fractionLatch := r.converted;
      end if;
      if writeByte = '1' then
         if registerAddress >= 9 and registerAddress <= 15 then
            v.registers(registerAddress-6) := writeData;
         else
            v.registers(registerAddress) := writeData;
         end if;
      end if;

      if rst = '1' then
         v              := REG_INIT_C;
         v.registers(5) := x"7F";
      end if;

      rin <= v;
   end process comb;

   seq : process (clk) is
   begin
      if rising_edge(clk) then
         r <= rin;
      end if;
   end process seq;

end architecture rtl;
