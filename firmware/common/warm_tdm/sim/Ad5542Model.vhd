-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Pin-event model of a 16-bit AD5542 DAC.
--
-- SCLK rising edges shift serial data while CS is low; CS rising commits a
-- complete word. Active-low LDAC transparently loads the output latch.
-- Power loss clears both latches. These asynchronous device-pin events and
-- the transparent latch intentionally use event processes rather than a
-- system-clock state machine. Voltage conversion is nominal and continuous.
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

entity Ad5542Model is
   generic (
      REFERENCE_G : real := 2.5);
   port (
      sclk    : in    sl;
      din     : in    sl;
      csL     : in    sl;
      ldacL   : in    sl;
      powered : in    sl := '1';
      vout    : out   real);
end entity Ad5542Model;

architecture rtl of Ad5542Model is

   signal inputCode  : unsigned(15 downto 0) := (others => '0');
   signal outputCode : unsigned(15 downto 0) := (others => '0');

begin

   serial : process(sclk, csL, powered) is
      variable shiftCode : unsigned(15 downto 0) := (others => '0');
      variable bitCount  : natural := 0;
   begin
      if powered /= '1' then
         shiftCode := (others => '0');
         inputCode <= (others => '0');
         bitCount  := 0;
      elsif falling_edge(csL) then
         bitCount := 0;
      elsif rising_edge(sclk) and csL = '0' then
         shiftCode := shiftCode(14 downto 0) & din;
         bitCount  := bitCount + 1;
      elsif rising_edge(csL) and bitCount = 16 then
         inputCode <= shiftCode;
      end if;
   end process;
   -- LDAC is a transparent device latch, not a clocked FPGA register.
   latch : process (all) is
   begin
      if powered /= '1' then
         outputCode <= (others => '0');
      elsif ldacL = '0' then
         outputCode <= inputCode;
      end if;
   end process;
   vout <= REFERENCE_G * real(to_integer(outputCode))/65536.0;

end architecture rtl;
