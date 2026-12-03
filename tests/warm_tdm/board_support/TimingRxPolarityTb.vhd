-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Description: Vendor-primitive timing link test for both RX clock polarities.
-- Uses production TX/RX, PLLs, delay and SERDES models. Stimulus, clocks and
-- scoreboards are testbench processes rather than synthesizable two-process RTL.
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

library unisim;
use unisim.vcomponents.all;

library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;

library warm_tdm;
use warm_tdm.WarmTdmPkg.all;
use warm_tdm.TimingPkg.all;

entity TimingRxPolarityTb is
   generic (
      COMPENSATE_G : boolean := true);
end entity TimingRxPolarityTb;

architecture rtl of TimingRxPolarityTb is
   constant TPD_C : time := 100 ps;
   signal clk          : sl := '0';
   signal refClk       : sl := '0';
   signal rst          : sl := '1';
   signal txClkP       : sl;
   signal txClkN       : sl;
   signal txDataP      : sl;
   signal txDataN      : sl;
   signal rxClkP       : slv(1 downto 0);
   signal rxClkN       : slv(1 downto 0);
   signal rxClk        : slv(1 downto 0);
   signal rxRst        : slv(1 downto 0);
   signal pllLocked    : slv(1 downto 0);
   signal linkLocked   : slv(1 downto 0);
   type LocalTimingArray is array (natural range <>) of LocalTimingType;
   signal data         : LocalTimingArray(1 downto 0);
   signal wm           : AxiLiteWriteMasterArray(0 to 2) := (others => AXI_LITE_WRITE_MASTER_INIT_C);
   signal ws           : AxiLiteWriteSlaveArray(0 to 2);
   signal rows         : IntegerArray(0 to 1) := (others => 0);
   signal starts       : IntegerArray(0 to 1) := (others => 0);
   signal samples      : IntegerArray(0 to 1) := (others => 0);
   signal sampleEnds   : IntegerArray(0 to 1) := (others => 0);
   signal ends         : IntegerArray(0 to 1) := (others => 0);
   signal checkPhase   : boolean := false;
   signal clockPresent : boolean := true;
   signal done         : boolean := false;
begin
   clk <= not clk after 4 ns;
   refClk <= not refClk after 2.5 ns;
   rst <= '0' after 200 ns;

   -- Emulate the physical pair crossing on BICEP only. Data wiring is identical.
   rxClkP(0) <= txClkP when clockPresent else '0';
   rxClkN(0) <= txClkN when clockPresent else '1';
   rxClkP(1) <= txClkN when clockPresent else '1';
   rxClkN(1) <= txClkP when clockPresent else '0';

   U_IdelayCtrl : IDELAYCTRL
      port map (
         REFCLK => refClk,
         RST    => rst,
         RDY    => open);

   U_Tx : entity warm_tdm.TimingTx
      generic map (
         TPD_G        => TPD_C,
         BOARD_TYPE_G      => BICEP_C,
         RING_ADDR_0_G => true,
         SIMULATION_G => true)
      port map (
         timingRefClk    => clk,
         timingRefRst    => rst,
         xbarDataSel     => open,
         xbarClkSel      => open,
         xbarMgtSel      => open,
         xbarTimingSel   => open,
         timingTxClkP    => txClkP,
         timingTxClkN    => txClkN,
         timingTxDataP   => txDataP,
         timingTxDataN   => txDataN,
         pwrSyncA        => open,
         pwrSyncB        => open,
         pwrSyncC        => open,
         axilClk         => clk,
         axilRst         => rst,
         axilWriteMaster => wm(0),
         axilWriteSlave  => ws(0),
         axilReadMaster  => AXI_LITE_READ_MASTER_INIT_C,
         axilReadSlave   => open);

   GEN_RX : for i in 0 to 1 generate
      U_Rx : entity warm_tdm.TimingRx
         generic map (
            TPD_G           => TPD_C,
            CLK_INVERT_G    => i = 1 and COMPENSATE_G,
            SIMULATION_G    => true,
            AXIL_CLK_FREQ_G => 125.0E6)
         port map (
            timingRxClkP      => rxClkP(i),
            timingRxClkN      => rxClkN(i),
            timingRxDataP     => txDataP,
            timingRxDataN     => txDataN,
            timingRxClkOut    => rxClk(i),
            timingRxRstOut    => rxRst(i),
            timingRxClkLocked => pllLocked(i),
            timingRxDataOut   => data(i),
            timingRxLocked    => linkLocked(i),
            axilClk           => clk,
            axilRst           => rst,
            axilWriteMaster   => wm(i+1),
            axilWriteSlave    => ws(i+1),
            axilReadMaster    => AXI_LITE_READ_MASTER_INIT_C,
            axilReadSlave     => open);

      score : process
         variable activeRow : integer := 0;
         variable sawRow : boolean := false;
      begin
         wait until rising_edge(rxClk(i));
         wait for 2*TPD_C;
         if rxRst(i) = '0' then
            if data(i).startRun = '1' then
               starts(i) <= starts(i)+1;
               sawRow := false;
            end if;
            if data(i).rowStrobe = '1' then
               rows(i) <= rows(i)+1;
               activeRow := to_integer(unsigned(data(i).rowSeq));
               assert to_integer(unsigned(data(i).logicalRow)) = 7 + activeRow
                  report "Wrong logical row after serial decode" severity failure;
               assert data(i).rowTime = x"00000000"
                  report "Row strobe is not at row time zero" severity failure;
               sawRow := true;
            end if;
            if data(i).firstSample = '1' then
               assert sawRow and data(i).sample = '1'
                  report "Sample start before row commit" severity failure;
               -- TX compares the previous rowTime, then registers the marker.
               assert data(i).rowTime = x"00000009"
                  report "Sample start misaligned with row" severity failure;
               samples(i) <= samples(i)+1;
            end if;
            if data(i).lastSample = '1' then
               sampleEnds(i) <= sampleEnds(i)+1;
               assert data(i).sample = '0' and data(i).rowTime = x"00000019"
                  report "Sample end misaligned with row" severity failure;
            end if;
            if data(i).endRun = '1' then
               ends(i) <= ends(i)+1;
            end if;
         end if;
      end process score;
   end generate GEN_RX;

   phaseCheck : process
   begin
      wait until rising_edge(rxClk(0));
      if checkPhase then
         wait for 50 ps;
         assert rxClk(1) = '1' and rxClk(1)'last_event < 100 ps
            report "Compensated word clock differs from legacy phase" severity failure;
      end if;
   end process phaseCheck;

   stimulus : process
   begin
      wait until rst = '0';
      wait until linkLocked = "11" for 200 us;
      assert linkLocked = "11" report "Initial timing link lock timed out" severity failure;
      checkPhase <= true;
      axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000008", x"00000040"); -- 64 clocks/row
      axiLiteBusSimWrite(clk, wm(0), ws(0), x"0000000C", x"00000003"); -- three rows
      axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000010", x"00000008");
      axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000014", x"00000018");
      axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000024", x"00000008");
      axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000018", x"00000001"); -- hardware mode
      for i in 0 to 2 loop
         axiLiteBusSimWrite(clk, wm(0), ws(0), toSlv(16#1000#+4*i, 32), toSlv(7+i, 32));
      end loop;
      for episode in 1 to 3 loop
         axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000000", x"00000001");
         wait for 20 us;
         axiLiteBusSimWrite(clk, wm(0), ws(0), x"00000004", x"00000001");
         wait for 2 us;
         report "Episode " & integer'image(episode) &
            " starts=" & integer'image(starts(0)) & "," & integer'image(starts(1)) &
            " ends=" & integer'image(ends(0)) & "," & integer'image(ends(1)) &
            " rows=" & integer'image(rows(0)) & "," & integer'image(rows(1)) &
            " samples=" & integer'image(samples(0)) & "," & integer'image(samples(1)) &
            " locked=" & to_hstring(linkLocked);
         assert starts(0) = episode and starts(1) = episode and
                ends(0) = episode and ends(1) = episode
            report "Missing run boundary" severity failure;
         assert rows(0) > 20*episode and rows(0) = rows(1) and samples(0) > 20*episode and samples(0) = samples(1)
            report "Polarities disagree on row/sample count" severity failure;
         assert sampleEnds(0) = samples(0) and sampleEnds(1) = samples(1)
            report "Missing sample end marker" severity failure;
         if episode = 1 then
            checkPhase <= false;
            axiLiteBusSimWrite(clk, wm(1), ws(1), x"00000004", x"00000002");
            axiLiteBusSimWrite(clk, wm(2), ws(2), x"00000004", x"00000002");
            wait for 1 us;
            assert pllLocked = "00" and rxRst = "11"
               report "PLL reset did not reset both receiver domains" severity failure;
            axiLiteBusSimWrite(clk, wm(1), ws(1), x"00000004", x"00000000");
            axiLiteBusSimWrite(clk, wm(2), ws(2), x"00000004", x"00000000");
            wait until linkLocked = "11" for 200 us;
            assert linkLocked = "11" report "Timing link relock timed out" severity failure;
            checkPhase <= true;
         elsif episode = 2 then
            checkPhase <= false;
            clockPresent <= false;
            wait for 10 us;
            assert pllLocked = "00" and rxRst = "11"
               report "Clock loss did not reset both receiver domains" severity failure;
            -- The 7-Series PLL model requires reset after an input-clock loss.
            -- Exercise the existing software ResetPll recovery path.
            axiLiteBusSimWrite(clk, wm(1), ws(1), x"00000004", x"00000002");
            axiLiteBusSimWrite(clk, wm(2), ws(2), x"00000004", x"00000002");
            clockPresent <= true;
            wait for 1 us;
            axiLiteBusSimWrite(clk, wm(1), ws(1), x"00000004", x"00000000");
            axiLiteBusSimWrite(clk, wm(2), ws(2), x"00000004", x"00000000");
            wait until linkLocked = "11" for 200 us;
            assert linkLocked = "11" report "Clock-loss recovery timed out" severity failure;
            checkPhase <= true;
         end if;
      end loop;
      done <= true;
      report "TimingRxPolarityTb PASSED" severity note;
      std.env.finish;
      wait;
   end process stimulus;

   watchdog : process
   begin
      wait for 500 us;
      assert done report "TimingRxPolarityTb timed out" severity failure;
      wait;
   end process watchdog;
end architecture rtl;
