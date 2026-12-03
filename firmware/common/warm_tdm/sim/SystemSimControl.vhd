-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Independent simulator-only AXI-Lite memory service.
--
-- A local 100-MHz clock drives the Rogue memory bridge and register bank.
-- Read-only registers expose the compiled digest, time, board status and
-- connector observations. Writable control words inject deterministic board
-- stimulus. This service is absent from production register maps.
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
use surf.AxiLitePkg.all;

entity SystemSimControl is
   generic (
      PORT_G   : natural;
      BOARDS_G : positive;
      DIGEST_G : slv(255 downto 0));
   port (
      controls     : out   Slv32Array(0 to BOARDS_G-1);
      status       : in    Slv32Array(0 to BOARDS_G-1);
      measurements : in    Slv32Array(0 to BOARDS_G*64-1));
end entity SystemSimControl;

architecture rtl of SystemSimControl is

   signal axilClk         : sl;
   signal axilRst         : sl;
   signal axilReadMaster  : AxiLiteReadMasterType;
   signal axilWriteMaster : AxiLiteWriteMasterType;

   type RegType is record
      axilReadSlave  : AxiLiteReadSlaveType;
      axilWriteSlave : AxiLiteWriteSlaveType;
      controls       : Slv32Array(0 to BOARDS_G-1);
      ticks          : unsigned(63 downto 0);
   end record RegType;

   constant REG_INIT_C : RegType := (
      axilReadSlave  => AXI_LITE_READ_SLAVE_INIT_C,
      axilWriteSlave => AXI_LITE_WRITE_SLAVE_INIT_C,
      controls       => (others => x"19000000"),
      ticks          => (others => '0'));

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType := REG_INIT_C;

begin

   U_Clock : entity surf.ClkRst
      generic map (
         CLK_PERIOD_G => 10 ns)
      port map (
         clkP => axilClk,   -- [out]
         rst  => axilRst);  -- [out]

   U_Bridge : entity surf.RogueTcpMemoryWrap
      generic map (
         PORT_NUM_G => PORT_G)
      port map (
         axilClk         => axilClk,            -- [in]
         axilRst         => axilRst,            -- [in]
         axilReadMaster  => axilReadMaster,     -- [out]
         axilReadSlave   => r.axilReadSlave,    -- [in]
         axilWriteMaster => axilWriteMaster,    -- [out]
         axilWriteSlave  => r.axilWriteSlave);  -- [in]

   comb : process (all) is
      variable v  : RegType;
      variable ep : AxiLiteEndpointType;
   begin
      v := r;

      v.ticks := r.ticks+1;
      axiSlaveWaitTxn(ep, axilWriteMaster, axilReadMaster, v.axilWriteSlave, v.axilReadSlave);
      for i in 0 to 7 loop
         axiSlaveRegisterR(ep, toSlv(4*i, 16), 0, DIGEST_G(32*i+31 downto 32*i));
      end loop;
      axiSlaveRegisterR(ep, x"0020", 0, slv(r.ticks));
      axiSlaveRegisterR(ep, x"0028", 0, toSlv(BOARDS_G, 32));
      for i in 0 to BOARDS_G-1 loop
         axiSlaveRegister(ep, toSlv(16#100#+16*i,16), 0, v.controls(i));
         axiSlaveRegisterR(ep, toSlv(16#104#+16*i,16), 0, status(i));
      end loop;
      for i in measurements'range loop
         axiSlaveRegisterR(ep, toSlv(16#1000#+4*i,16), 0, measurements(i));
      end loop;
      axiSlaveDefault(ep, v.axilWriteSlave, v.axilReadSlave, AXI_RESP_DECERR_C);
      if axilRst = '1' then
         v := REG_INIT_C;
      end if;

      rin      <= v;
      controls <= r.controls;
   end process;

   seq : process (axilClk) is
   begin
      if rising_edge(axilClk) then
         r <= rin after 1 ns;
      end if;
   end process;

end architecture rtl;
