-------------------------------------------------------------------------------
-- Title      : Fast DAC Driver
-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Platform   : 
-- Standard   : VHDL 2008
-------------------------------------------------------------------------------
-- Description: Drives AD9767 DACs for SQ1 Bias, SQ1 Feedback or SA Feedback
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to
-- the license terms in the LICENSE.txt file found in the top-level directory
-- of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be
-- copied, modified, propagated, or distributed except according to the terms
-- contained in the LICENSE.txt file.
-------------------------------------------------------------------------------
library ieee;
use ieee.std_logic_1164.all;
use ieee.std_logic_arith.all;
use ieee.std_logic_unsigned.all;

library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;

library warm_tdm;
use warm_tdm.TimingPkg.all;

entity FastDacDriver is

   generic (
      TPD_G            : time                 := 1 ns;
      BICEP_G          : boolean              := false;
      SIMULATION_G     : boolean              := false;
      USE_BRAM_G       : boolean              := false;
      ROW_ADDR_BITS_G  : integer range 3 to 8 := 8;
      AXIL_BASE_ADDR_G : slv(31 downto 0)     := (others => '0'));

   port (
      timingRxClk125 : in sl;
      timingRxRst125 : in sl;

      timingRxData : in LocalTimingType;
      -- Controls are already synchronized to timingRxClk125 by the application.
      initRequest : in sl := '1';
      outputEnable : in sl := '1';
      initDone : out sl := '0';
      initIdle : out sl := '1';

      -- Currently driven dac values
      dacOut : out slv14Array(7 downto 0);
--       dacIn       : in  slv14Array(7 downto 0);
--       dacRowIndex : in  slv(7 downto 0);
--       dacValid    : in  sl;

      -- DAC HW Interface
      dacDb    : out slv(13 downto 0);
      dacWrt   : out slv(3 downto 0);
      dacClk   : out slv(3 downto 0);
      dacSel   : out slv(3 downto 0);
      dacReset : out slv(3 downto 0) := (others => '0');

      axilClk         : in  sl;
      axilRst         : in  sl;
      axilWriteMaster : in  AxiLiteWriteMasterType;
      axilWriteSlave  : out AxiLiteWriteSlaveType;
      axilReadMaster  : in  AxiLiteReadMasterType;
      axilReadSlave   : out AxiLiteReadSlaveType);

end entity FastDacDriver;

architecture rtl of FastDacDriver is

   constant NUM_AXIL_C      : integer := 10;
   constant OVERRIDE_AXIL_C : integer := 8;
   constant LOCAL_AXIL_C    : integer := 9;

   constant XBAR_COFNIG_C : AxiLiteCrossbarMasterConfigArray(NUM_AXIL_C-1 downto 0) := genAxiLiteConfig(NUM_AXIL_C, AXIL_BASE_ADDR_G, 16, 12);

   signal locAxilWriteMasters : AxiLiteWriteMasterArray(NUM_AXIL_C-1 downto 0);
   signal locAxilWriteSlaves  : AxiLiteWriteSlaveArray(NUM_AXIL_C-1 downto 0);
   signal locAxilReadMasters  : AxiLiteReadMasterArray(NUM_AXIL_C-1 downto 0);
   signal locAxilReadSlaves   : AxiLiteReadSlaveArray(NUM_AXIL_C-1 downto 0);

   constant RAM_READ_LATENCY_C  : integer := ite(USE_BRAM_G, 3, 0);
   constant RAM_WAIT_INIT_C     : integer := maximum(RAM_READ_LATENCY_C - 2, 0);

   type StateType is (
      WAIT_LOAD_DACS_S,
      WAIT_RAM_S,
      DATA_S,
      WRITE_S,
      WRITE_FALL_S,
      IDLE_S,
      OVER_SEL_S,
      OVER_WRITE_S,
      OVER_WRITE_FALL_S,
      OVER_CLK_0_RISE_S,
      CLK_0_RISE_S,
      CLK_0_FALL_S,
      CLK_1_RISE_S);

   type RegType is record
      initDone       : sl;
      initIdle       : sl;
      startup        : sl;
      logicalRow       : slv(7 downto 0);
      state          : StateType;
      ramWaitCnt     : integer range 0 to 3;
      dacOutNext     : slv14array(7 downto 0);
      dacOut         : Slv14Array(7 downto 0);
      dacNum         : slv(2 downto 0);
      dacDb          : slv(13 downto 0);
      dacWrt         : slv(3 downto 0);
      dacClk         : slv(3 downto 0);
      dacSel         : slv(3 downto 0);
      axilWriteSlave : AxiLiteWriteSlaveType;
      axilReadSlave  : AxiLiteReadSlaveType;
   end record RegType;

   constant REG_INIT_C : RegType := (
      initDone       => '0',
      initIdle       => '1',
      startup        => '1',
      logicalRow       => (others => '0'),
      state          => IDLE_S,
      ramWaitCnt     => 0,
      dacOutNext     => (others => (others => '0')),
      dacOut         => (others => (others => '0')),
      dacNum         => (others => '0'),
      dacDb          => (others => '0'),
      dacWrt         => (others => '0'),
      dacClk         => (others => '0'),
      dacSel         => (others => '0'),
      axilWriteSlave => AXI_LITE_WRITE_SLAVE_INIT_C,
      axilReadSlave  => AXI_LITE_READ_SLAVE_INIT_C);

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

   signal ramDout : slv16Array(7 downto 0);

   signal overrideWrValid : sl;
   signal overrideWrAddr  : slv(2 downto 0);
   signal overrideWrData  : slv(15 downto 0);

   signal pwrUpWaitDone : sl;

   signal timingAxilWriteMaster : AxiLiteWriteMasterType;
   signal timingAxilWriteSlave  : AxiLiteWriteSlaveType;
   signal timingAxilReadMaster  : AxiLiteReadMasterType;
   signal timingAxilReadSlave   : AxiLiteReadSlaveType;
begin

   U_AxiLiteCrossbar_1 : entity surf.AxiLiteCrossbar
      generic map (
         TPD_G              => TPD_G,
         NUM_SLAVE_SLOTS_G  => 1,
         NUM_MASTER_SLOTS_G => NUM_AXIL_C,
         MASTERS_CONFIG_G   => XBAR_COFNIG_C,
         DEBUG_G            => false)
      port map (
         axiClk              => axilClk,              -- [in]
         axiClkRst           => axilRst,              -- [in]
         sAxiWriteMasters(0) => axilWriteMaster,      -- [in]
         sAxiWriteSlaves(0)  => axilWriteSlave,       -- [out]
         sAxiReadMasters(0)  => axilReadMaster,       -- [in]
         sAxiReadSlaves(0)   => axilReadSlave,        -- [out]
         mAxiWriteMasters    => locAxilWriteMasters,  -- [out]
         mAxiWriteSlaves     => locAxilWriteSlaves,   -- [in]
         mAxiReadMasters     => locAxilReadMasters,   -- [out]
         mAxiReadSlaves      => locAxilReadSlaves);   -- [in]

   GEN_AXIL_RAM : for i in 7 downto 0 generate
      U_AxiDualPortRam_1 : entity surf.AxiDualPortRam
         generic map (
            TPD_G            => TPD_G,
            SYNTH_MODE_G     => "xpm",
            MEMORY_TYPE_G    => ite(USE_BRAM_G, "block", "distributed"),
            READ_LATENCY_G   => ite(USE_BRAM_G, 3, 0),
            AXI_WR_EN_G      => true,
            SYS_WR_EN_G      => false,
            SYS_BYTE_WR_EN_G => false,
            COMMON_CLK_G     => false,
            ADDR_WIDTH_G     => ROW_ADDR_BITS_G,
            DATA_WIDTH_G     => 16,
            INIT_G           => X"2000")               -- init to midscale for DAC
         port map (
            axiClk         => axilClk,                 -- [in]
            axiRst         => axilRst,                 -- [in]
            axiReadMaster  => locAxilReadMasters(i),   -- [in]
            axiReadSlave   => locAxilReadSlaves(i),    -- [out]
            axiWriteMaster => locAxilWriteMasters(i),  -- [in]
            axiWriteSlave  => locAxilWriteSlaves(i),   -- [out]
            clk            => timingRxClk125,                          -- [in]
--            we             => r.ramWrite,                              -- [in]
            rst            => timingRxRst125,                          -- [in]
            addr           => r.logicalRow(ROW_ADDR_BITS_G-1 downto 0), -- [in]
--            din            => r.ramDin,                                -- [in]
            dout           => ramDout(i));                             -- [out]
   end generate GEN_AXIL_RAM;

   U_AxiDualPortRam_OVERRIDE : entity surf.AxiDualPortRam
      generic map (
         TPD_G            => TPD_G,
         SYNTH_MODE_G     => "xpm",
         MEMORY_TYPE_G    => "distributed",
         READ_LATENCY_G   => 0,
         AXI_WR_EN_G      => true,
         SYS_WR_EN_G      => false,
         SYS_BYTE_WR_EN_G => false,
         COMMON_CLK_G     => false,
         ADDR_WIDTH_G     => 3,
         DATA_WIDTH_G     => 16,
         INIT_G           => X"2000")   -- init to midscale for DAC         )
      port map (
         axiClk         => axilClk,     -- [in]
         axiRst         => axilRst,     -- [in]
         axiReadMaster  => locAxilReadMasters(OVERRIDE_AXIL_C),   -- [in]
         axiReadSlave   => locAxilReadSlaves(OVERRIDE_AXIL_C),    -- [out]
         axiWriteMaster => locAxilWriteMasters(OVERRIDE_AXIL_C),  -- [in]
         axiWriteSlave  => locAxilWriteSlaves(OVERRIDE_AXIL_C),   -- [out]
         clk            => timingRxClk125,                        -- [in]
         rst            => timingRxRst125,                        -- [in]
         addr           => (others => '0'),                       -- [in]
         dout           => open,        -- [out]
         axiWrValid     => overrideWrValid,                       -- [out]
         axiWrAddr      => overrideWrAddr,                        -- [out]
         axiWrData      => overrideWrData);                       -- [out]

   U_AxiLiteAsync_1 : entity surf.AxiLiteAsync
      generic map (
         TPD_G => TPD_G)
      port map (
         sAxiClk         => axilClk,                            -- [in]
         sAxiClkRst      => axilRst,                            -- [in]
         sAxiReadMaster  => locAxilReadMasters(LOCAL_AXIL_C),   -- [in]
         sAxiReadSlave   => locAxilReadSlaves(LOCAL_AXIL_C),    -- [out]
         sAxiWriteMaster => locAxilWriteMasters(LOCAL_AXIL_C),  -- [in]
         sAxiWriteSlave  => locAxilWriteSlaves(LOCAL_AXIL_C),   -- [out]
         mAxiClk         => timingRxClk125,                     -- [in]
         mAxiClkRst      => timingRxRst125,                     -- [in]
         mAxiReadMaster  => timingAxilReadMaster,               -- [out]
         mAxiReadSlave   => timingAxilReadSlave,                -- [in]
         mAxiWriteMaster => timingAxilWriteMaster,              -- [out]
         mAxiWriteSlave  => timingAxilWriteSlave);              -- [in]

   -- The startup DAC init (loads logicalRow[0] RAM, defaulting to midscale =
   -- zero current) is a one-shot write gated by this timer.  The board has no
   -- analog-rail PGOOD, and anaPwrEn self-enables on the same timing-clock lock
   -- that starts this countdown, so the wait must comfortably outlast the DAC
   -- supply ramp.  2 s (250e6 @ 125 MHz) replaces the old 0.5 s (62.5e6), which
   -- could expire before the rails settled and leave the fast DACs at their
   -- power-on default.  Software ZeroFastDacs commands provide a re-arm path
   -- after bring-up.
   -- BICEP ignores this legacy timer; the AXI-domain rail sequencer owns
   -- settling and the repeatable initRequest/initIdle/initDone handshake.
   U_PwrUpRst_1 : entity surf.PwrUpRst
      generic map (
         TPD_G         => TPD_G,
         SIM_SPEEDUP_G => SIMULATION_G,
         DURATION_G    => 250000000)
      port map (
         arst   => timingRxRst125,      -- [in]
         clk    => timingRxClk125,      -- [in]
         rstOut => pwrUpWaitDone);      -- [out]

   comb : process (all) is
      variable v       : RegType;
      variable dacInt  : integer range 0 to 7;
      variable dacChip : integer range 0 to 3;
      variable axilEp  : AxiLiteEndpointType;
   begin
      v := r;

--       if (dacValid = '1') then
--          v.ramWriteReq = '1';
--          v.ramDin      := dacIn;
--          v.ramReqRowId := dacRowIndex;
--       end if;

      dacInt  := conv_integer(r.dacNum);
      dacChip := conv_integer(r.dacNum(2 downto 1));

      v.dacWrt := (others => '0');
      v.dacClk := (others => '0');
--      v.dacSel := (others => '0');

      case r.state is
         when IDLE_S =>
            v.dacNum := (others => '0');
            -- At startup, load logicalRow[0] ram values into dacs
            if (r.startup = '1' and (BICEP_G or pwrUpWaitDone = '0')) then
--               v.startup  := '0';
               v.logicalRow := (others => '0');
               if (RAM_READ_LATENCY_C > 0) then
                  v.ramWaitCnt := RAM_WAIT_INIT_C;
                  v.state      := WAIT_RAM_S;
               else
                  v.state := DATA_S;
               end if;

            elsif (timingRxData.stageNextRow = '1') then
               v.logicalRow := timingRxData.nextLogicalRow;
               if (RAM_READ_LATENCY_C > 0) then
                  v.ramWaitCnt := RAM_WAIT_INIT_C;
                  v.state      := WAIT_RAM_S;
               else
                  v.state := DATA_S;
               end if;
            end if;

            if (overrideWrValid = '1' and (not BICEP_G or (r.initDone = '1' and outputEnable = '1'))) then
               v.dacDb := overrideWrData(13 downto 0);

               v.dacNum := overrideWrAddr;
               v.state  := OVER_SEL_S;
            end if;

         when WAIT_RAM_S =>
            if (r.ramWaitCnt = 0) then
               v.state := DATA_S;
            else
               v.ramWaitCnt := r.ramWaitCnt - 1;
            end if;

         when DATA_S =>
            v.dacSel(dacChip)    := not r.dacNum(0);
            v.dacDb              := ramDout(dacInt)(13 downto 0);
            v.dacOutNext(dacInt) := ramDout(dacInt)(13 downto 0);
            if BICEP_G and r.startup = '1' then
               -- Power-cycle initialization must not replay stale RAM contents.
               v.dacDb := toSlv(8192, 14);
               v.dacOutNext(dacInt) := toSlv(8192, 14);
            end if;
            v.state              := WRITE_S;

         when WRITE_S =>
            v.dacWrt(dacChip) := '1';
            v.state           := WRITE_FALL_S;

         when WRITE_FALL_S =>
            -- Wait 1 cycle for write strobe to fall back to 0
            -- Might not be necessary but doesn't hurt
            v.dacNum := r.dacNum + 1;
            v.state  := DATA_S;
            if (r.dacNum = 7) then
               v.startup := '0';
               if (r.startup = '0') then
                  v.state := CLK_0_RISE_S;
               else
                  v.state := OVER_CLK_0_RISE_S;
               end if;
            end if;

         when OVER_SEL_S =>
            v.dacOutNext(dacInt) := r.dacDb;
            v.dacSel(dacChip)    := not r.dacNum(0);
            v.state              := OVER_WRITE_S;

         when OVER_WRITE_S =>
            v.dacWrt(dacChip) := '1';
--            v.dacNum          := "111";
            v.state           := OVER_WRITE_FALL_S;

         when OVER_WRITE_FALL_S =>
            v.state := OVER_CLK_0_RISE_S;

         when OVER_CLK_0_RISE_S =>
            -- Don't wait for row strobe when doing over write
            v.dacOut := r.dacOutNext;
            v.dacClk := (others => '1');
            v.state  := CLK_0_FALL_S;

         when CLK_0_RISE_S =>
            if (timingRxData.rowStrobe = '1') then
               v.dacOut := r.dacOutNext;
               v.dacClk := (others => '1');
               v.state  := CLK_0_FALL_S;
            elsif (timingRxData.running = '0') then
               v.dacDb  := (others => '0');
               v.dacSel := (others => '0');
               v.state  := IDLE_S;
            end if;

         when CLK_0_FALL_S =>
            v.dacClk := (others => '0');
            v.state  := CLK_1_RISE_S;

         when CLK_1_RISE_S =>
            v.dacClk := (others => '1');
            if not BICEP_G then
               v.dacSel := (others => '0');
            end if;
            v.state  := IDLE_S;

         when others => null;
      end case;

      ----------------------------------------------------------------------------------------------
      -- AXI Lite
      ----------------------------------------------------------------------------------------------
      axiSlaveWaitTxn(axilEp, timingAxilWriteMaster, timingAxilReadMaster, v.axilWriteSlave, v.axilReadSlave);

      axiSlaveRegisterR(axilEp, X"00", 0, r.dacOut(0));
      axiSlaveRegisterR(axilEp, X"04", 0, r.dacOut(1));
      axiSlaveRegisterR(axilEp, X"08", 0, r.dacOut(2));
      axiSlaveRegisterR(axilEp, X"0C", 0, r.dacOut(3));
      axiSlaveRegisterR(axilEp, X"10", 0, r.dacOut(4));
      axiSlaveRegisterR(axilEp, X"14", 0, r.dacOut(5));
      axiSlaveRegisterR(axilEp, X"18", 0, r.dacOut(6));
      axiSlaveRegisterR(axilEp, X"1C", 0, r.dacOut(7));

      axiSlaveDefault(axilEp, v.axilWriteSlave, v.axilReadSlave, AXI_RESP_DECERR_C);


      if BICEP_G then
         v.initIdle := not initRequest;
         -- The second update pulse falls on entry to IDLE. Acknowledge only
         -- after that final edge, not when the input latches were written.
         if r.state = IDLE_S and r.dacClk(0) = '1' then
            v.initDone := '1';
         end if;
         if r.initDone = '1' and outputEnable = '0' then
            v.state := IDLE_S;
            v.dacWrt := (others => '0');
            v.dacClk := (others => '0');
            if r.dacClk = 0 and r.dacWrt = 0 then
               v.dacSel := (others => '0');
            end if;
         end if;
         if initRequest = '0' then
            v.initDone := '0';
            v.startup := '1';
            v.state := IDLE_S;
            v.dacDb := (others => '0');
            v.dacWrt := (others => '0');
            v.dacClk := (others => '0');
            v.dacSel := (others => '0');
         end if;
      end if;

      if (timingRxRst125 = '1') then
         v := REG_INIT_C;
      end if;

      dacOut <= r.dacOut;
      dacDb  <= r.dacDb;
      dacWrt <= r.dacWrt;
      dacSel <= r.dacSel;
      dacClk <= r.dacClk;

      timingAxilReadSlave  <= r.axilReadSlave;
      timingAxilWriteSlave <= r.axilWriteSlave;

      initDone <= r.initDone;
      initIdle <= r.initIdle;
      rin <= v;

   end process comb;

   seq : process (timingRxClk125) is
   begin
      if (rising_edge(timingRxClk125)) then
         r <= rin after TPD_G;
      end if;
   end process seq;

end architecture rtl;
