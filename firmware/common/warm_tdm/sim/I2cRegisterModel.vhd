-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Byte-transaction adapter for simulated I2C register devices.
--
-- SURF I2cSlave owns the wire protocol. The first received byte selects a
-- register and pulses command, including command-only writes. Later bytes
-- pulse writeByte; completed transmitted bytes pulse readByte. The pointer
-- is retained across repeated starts and byteIndex restarts at each transfer.
-- Consumers sample the current byte index on each pulse before it advances.
-- All transaction state uses clk and synchronous active-high rst. The device
-- model supplies readData combinationally and implements register semantics.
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
use surf.I2cPkg.all;

entity I2cRegisterModel is
   generic (
      ADDRESS_G : natural);
   port (
      -- Model clock domain
      clk  : in    sl;
      rst  : in    sl;
      nack : in    sl;

      -- Open-drain device pins
      scl : inout sl;
      sda : inout sl;

      -- Byte-transaction interface
      address   : out   slv(7 downto 0);
      byteIndex : out   natural range 0 to 7;
      command   : out   sl;
      writeByte : out   sl;
      readByte  : out   sl;
      writeData : out   slv(7 downto 0);
      readData  : in    slv(7 downto 0));
end entity I2cRegisterModel;

architecture rtl of I2cRegisterModel is

   type RegType is record
      pointer       : slv(7 downto 0);
      byteIndex     : natural range 0 to 7;
      rxActiveLast  : sl;
      rxValidLast   : sl;
      txActiveLast  : sl;
      txAckLast     : sl;
      expectPointer : sl;
      command       : sl;
      writeByte     : sl;
      readByte      : sl;
   end record RegType;

   constant REG_INIT_C : RegType := (
      pointer       => (others => '0'),
      byteIndex     => 0,
      rxActiveLast  => '0',
      rxValidLast   => '0',
      txActiveLast  => '0',
      txAckLast     => '0',
      expectPointer => '0',
      command       => '0',
      writeByte     => '0',
      readByte      => '0');

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

   signal i2cSlaveIn  : I2cSlaveInType;
   signal i2cSlaveOut : I2cSlaveOutType;
   signal pinsIn      : i2c_in_type;
   signal pinsOut     : i2c_out_type;

begin

   -- Open-drain pad behavior: release the bus when the slave is not driving.
   pinsIn.scl <= to_x01(scl);
   pinsIn.sda <= to_x01(sda);
   scl        <= '0' when pinsOut.scloen = '0' else
          'Z';
   sda <= '0' when pinsOut.sdaoen = '0' else
          'Z';

   -- This fixture never backpressures received bytes. The child retains rxData
   -- until the next wire byte; writeByte is consumed within that stable window.
   -- Read data is selected by the external device model for each wire byte.
   U_Slave : entity surf.I2cSlave
      generic map (
         I2C_ADDR_G => ADDRESS_G,
         FILTER_G   => 2)
      port map (
         clk         => clk,          -- [in]
         sRst        => rst,          -- [in]
         i2cSlaveIn  => i2cSlaveIn,   -- [in]
         i2cSlaveOut => i2cSlaveOut,  -- [out]
         i2ci        => pinsIn,       -- [in]
         i2co        => pinsOut);     -- [out]

   comb : process (all) is
      variable v          : RegType;
      variable slaveInput : I2cSlaveInType;
   begin
      v                  := r;
      slaveInput         := I2C_SLAVE_IN_INIT_C;
      slaveInput.enable  := not nack;
      slaveInput.txValid := '1';
      slaveInput.txData  := readData;
      slaveInput.rxAck   := i2cSlaveOut.rxValid;

      v.command      := '0';
      v.writeByte    := '0';
      v.readByte     := '0';
      v.rxActiveLast := i2cSlaveOut.rxActive;
      v.rxValidLast  := i2cSlaveOut.rxValid;
      v.txActiveLast := i2cSlaveOut.txActive;
      v.txAckLast    := i2cSlaveOut.txAck;

      if i2cSlaveOut.rxActive = '1' and r.rxActiveLast = '0' then
         v.expectPointer := '1';
         v.byteIndex     := 0;
      end if;
      if i2cSlaveOut.txActive = '1' and r.txActiveLast = '0' then
         v.byteIndex := 0;
      end if;

      if i2cSlaveOut.rxValid = '1' and r.rxValidLast = '0' then
         if r.expectPointer = '1' then
            v.pointer       := i2cSlaveOut.rxData;
            v.command       := '1';
            v.expectPointer := '0';
         else
            v.writeByte := '1';
         end if;
      end if;

      -- Advance after consumers sample the registered pulse and old index.
      if r.writeByte = '1' then
         v.byteIndex := (r.byteIndex+1) mod 8;
      end if;
      if i2cSlaveOut.txAck = '1' and r.txAckLast = '0' then
         v.readByte := '1';
      end if;
      if r.readByte = '1' then
         v.byteIndex := (r.byteIndex+1) mod 8;
      end if;

      if rst = '1' then
         v := REG_INIT_C;
      end if;

      rin        <= v;
      i2cSlaveIn <= slaveInput;
      address    <= r.pointer;
      byteIndex  <= r.byteIndex;
      command    <= r.command;
      writeByte  <= r.writeByte;
      readByte   <= r.readByte;
      writeData  <= i2cSlaveOut.rxData;
   end process comb;

   seq : process (clk) is
   begin
      if rising_edge(clk) then
         r <= rin;
      end if;
   end process seq;

end architecture rtl;
