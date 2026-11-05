-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Standard   : VHDL 2008
-- Description: Automatic initialization and host access for serial DACs
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Exclusive initialization/host access to an existing SURF SPI engine.
-- FE: two AD5679R-2, external 2.5 V reference, GAIN=0. TES: eight AD5542.
-- An in-flight host transaction drains even if power/enable is revoked; a new
-- initialization cannot overtake it. AXI shadows remain the SURF engine's map.

library ieee;
use ieee.std_logic_1164.all;

library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;

entity SerialDacDriver is
   generic (
      TPD_G               : time     := 1 ns;
      AD5542_G            : boolean  := false;
      CLK_PERIOD_G        : real     := 8.0E-9;  -- seconds
      SPI_SCLK_PERIOD_G   : real     := 1.0E-6;  -- seconds
      RESET_WAIT_CYCLES_G : positive := 125000);
   port (
      -- Controller clock domain
      clk            : in  sl;
      rst            : in  sl;
      initRequest    : in  sl;
      outputEnable   : in  sl;
      initDone       : out sl := '0';
      initIdle       : out sl := '1';
      initError      : out sl := '0';
      axiReadMaster  : in  AxiLiteReadMasterType;
      axiReadSlave   : out AxiLiteReadSlaveType;
      axiWriteMaster : in  AxiLiteWriteMasterType;
      axiWriteSlave  : out AxiLiteWriteSlaveType;

      -- Serial device pins
      sclk   : out sl;
      mosi   : out sl;
      csL    : out slv(ite(AD5542_G, 8, 2)-1 downto 0);
      resetL : out sl := '0';
      ldacL  : out sl := '1');
end entity SerialDacDriver;

architecture rtl of SerialDacDriver is

   constant NUM_WRITES_C : positive := ite(AD5542_G, 8, 34);
   type StateType is (IDLE_S, RESET_WAIT_S, INIT_WRITE_S, WRITE_S, READ_S, LOAD_S);
   type RegType is record
      state       : StateType;
      count       : natural range 0 to RESET_WAIT_CYCLES_G;
      index       : natural range 0 to NUM_WRITES_C-1;
      autoTxn     : sl;
      idle        : sl;
      done        : sl;
      error       : sl;
      load        : sl;
      writeMaster : AxiLiteWriteMasterType;
      readMaster  : AxiLiteReadMasterType;
      writeSlave  : AxiLiteWriteSlaveType;
      readSlave   : AxiLiteReadSlaveType;
   end record;
   constant REG_INIT_C : RegType := (
      state       => IDLE_S,
      count       => 0,
      index       => 0,
      autoTxn     => '0',
      idle        => '1',
      done        => '0',
      error       => '0',
      load        => '1',
      writeMaster => AXI_LITE_WRITE_MASTER_INIT_C,
      readMaster  => AXI_LITE_READ_MASTER_INIT_C,
      writeSlave  => AXI_LITE_WRITE_SLAVE_INIT_C,
      readSlave   => AXI_LITE_READ_SLAVE_INIT_C);
   signal r          : RegType := REG_INIT_C;
   signal rin        : RegType;
   signal writeSlave : AxiLiteWriteSlaveType;
   signal readSlave  : AxiLiteReadSlaveType;

begin

   U_Spi : entity surf.AxiSpiMaster
      generic map (
         TPD_G             => TPD_G,
         ADDRESS_SIZE_G    => ite(AD5542_G, 0, 8),
         DATA_SIZE_G       => 16,
         MODE_G            => "WO",
         SHADOW_EN_G       => true,
         SHADOW_MEM_TYPE_G => "distributed",
         CPHA_G            => ite(AD5542_G, '0', '1'),
         CPOL_G            => '0',
         CLK_PERIOD_G      => CLK_PERIOD_G,
         SPI_SCLK_PERIOD_G => SPI_SCLK_PERIOD_G,
         SPI_NUM_CHIPS_G   => ite(AD5542_G, 8, 2))
      port map (
         axiClk         => clk,            -- [in]
         axiRst         => rst,            -- [in]
         axiWriteMaster => r.writeMaster,  -- [in]
         axiWriteSlave  => writeSlave,     -- [out]
         axiReadMaster  => r.readMaster,   -- [in]
         axiReadSlave   => readSlave,      -- [out]
         coreSclk       => sclk,           -- [out]
         coreSDin       => '0',            -- [in]
         coreSDout      => mosi,           -- [out]
         coreMCsb       => csL);           -- [out]

   comb : process (all) is
      variable v       : RegType;
      variable status  : AxiLiteStatusType;
      variable address : natural;
      variable command : slv(3 downto 0);
   begin
      v := r;
      axiSlaveWaitTxn(axiWriteMaster, axiReadMaster, v.writeSlave, v.readSlave, status);
      command := axiWriteMaster.awaddr(9 downto 6);
      -- Independent handshakes: never assume AW and W are accepted together.
      if writeSlave.awready = '1' then
         v.writeMaster.awvalid := '0';
      end if;
      if writeSlave.wready = '1' then
         v.writeMaster.wvalid := '0';
      end if;
      if readSlave.arready = '1' then
         v.readMaster.arvalid := '0';
      end if;

      case r.state is
         when IDLE_S =>
            v.load := '1';
            if initRequest = '1' and r.done = '0' and r.error = '0' then
               v.count := 0;
               v.index := 0;
               v.state := RESET_WAIT_S;
            elsif status.readEnable = '1' then
               if initRequest = '1' and r.done = '1' then
                  v.readMaster := axiReadMaster;
                  v.readMaster.arvalid := '1';
                  v.readMaster.rready := '1';
                  v.state := READ_S;
               else
                  v.readSlave.rdata := (others => '0');
                  axiSlaveReadResponse(v.readSlave, AXI_RESP_SLVERR_C);
               end if;
            elsif status.writeEnable = '1' then
               -- Reset/reference commands would invalidate readiness or drive
               -- against the fitted external reference. They are startup-owned.
               if initRequest = '1' and r.done = '1' and outputEnable = '1' and
                  (AD5542_G or (command /= X"6" and command /= X"7")) then
                  v.writeMaster := axiWriteMaster;
                  v.writeMaster.awvalid := '1';
                  v.writeMaster.wvalid := '1';
                  v.writeMaster.bready := '1';
                  v.autoTxn := '0';
                  v.state := WRITE_S;
               else
                  axiSlaveWriteResponse(v.writeSlave, AXI_RESP_SLVERR_C);
               end if;
            end if;
         when RESET_WAIT_S =>
            v.count := r.count + 1;
            if r.count = RESET_WAIT_CYCLES_G-1 then
               v.state := INIT_WRITE_S;
            end if;
         when INIT_WRITE_S =>
            v.writeMaster := AXI_LITE_WRITE_MASTER_INIT_C;
            v.writeMaster.awvalid := '1';
            v.writeMaster.wvalid := '1';
            v.writeMaster.wstrb := "1111";
            v.writeMaster.bready := '1';
            v.writeMaster.wdata := (others => '0');
            if AD5542_G then
               address := r.index*4; -- eight AD5542 zero-scale codes
            elsif r.index < 2 then
               address := r.index*1024 + 16#70#*4;
               v.writeMaster.wdata := X"00000001"; -- disable internal reference
            else
               -- Write-and-update each AD5679 channel, independent of channel
               -- permutation: both slow SQ1 legs and all SA bias/offset = 0 V.
               address := ((r.index-2)/16)*1024 + (16#30# + (r.index-2) mod 16)*4;
            end if;
            v.writeMaster.awaddr := toSlv(address, 32);
            v.autoTxn := '1';
            v.state := WRITE_S;
         when WRITE_S =>
            if writeSlave.bvalid = '1' then
               v.writeMaster := AXI_LITE_WRITE_MASTER_INIT_C;
               v.state := IDLE_S;
               if r.autoTxn = '1' then
                  if writeSlave.bresp /= AXI_RESP_OK_C then
                     v.error := '1';
                  elsif r.index = NUM_WRITES_C-1 then
                     v.count := 0;
                     v.load := ite(AD5542_G, '0', '1');
                     v.state := LOAD_S;
                  else
                     v.index := r.index + 1;
                     v.state := INIT_WRITE_S;
                  end if;
               else
                  axiSlaveWriteResponse(v.writeSlave, writeSlave.bresp);
               end if;
            end if;
         when READ_S =>
            if readSlave.rvalid = '1' then
               v.readSlave.rdata := readSlave.rdata;
               axiSlaveReadResponse(v.readSlave, readSlave.rresp);
               v.readMaster := AXI_LITE_READ_MASTER_INIT_C;
               v.state := IDLE_S;
            end if;
         when LOAD_S =>
            -- A conservative LDAC pulse; FE uses write-and-update commands.
            v.count := r.count + 1;
            if r.count = RESET_WAIT_CYCLES_G-1 then
               v.load := '1';
               v.done := '1';
               v.state := IDLE_S;
            end if;
      end case;
      if initRequest = '0' then
         v.done := '0';
         v.error := '0';
         v.load := '1';
         -- Drain accepted transfers before returning idle, including on the
         -- cycle that revoked power. Do not reset the shared AXI/SPI engine.
         if r.state /= WRITE_S and r.state /= READ_S then
            v.state := IDLE_S;
            v.writeMaster := AXI_LITE_WRITE_MASTER_INIT_C;
            v.readMaster := AXI_LITE_READ_MASTER_INIT_C;
         elsif (r.state = WRITE_S and writeSlave.bvalid = '1') or
               (r.state = READ_S and readSlave.rvalid = '1') then
            v.state := IDLE_S;
         end if;
      end if;
      -- Decode resolved state before the register so idle and done agree on
      -- the same edge, including completion and cancellation.
      v.idle := ite(v.state = IDLE_S and v.done = '0', '1', '0');
      if rst = '1' then
         v := REG_INIT_C;
      end if;
      rin           <= v;
      axiWriteSlave <= r.writeSlave;
      axiReadSlave  <= r.readSlave;
      initDone      <= r.done;
      initError     <= r.error;
      initIdle      <= r.idle;
      resetL        <= initRequest;
      ldacL         <= r.load;
   end process comb;
   seq : process (clk) is
   begin
      if rising_edge(clk) then
         r <= rin after TPD_G;
      end if;
   end process seq;

end architecture rtl;
