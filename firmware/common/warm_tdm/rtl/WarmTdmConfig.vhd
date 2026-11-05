-------------------------------------------------------------------------------
-- Title      : Warm TDM Configuration Registers
-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Platform   : 
-- Standard   : VHDL 2008
-------------------------------------------------------------------------------
-- Description: 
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
use warm_tdm.WarmTdmPkg.all;

entity WarmTdmConfig is

   generic (
      TPD_G           : time    := 1 ns;
      BICEP_G         : boolean := false;
      SIMULATION_G    : boolean := false;
      AXIL_CLK_FREQ_G : real    := 125.0e6);
   port (
      axilClk         : in  sl;
      axilRst         : in  sl;
      axilWriteMaster : in  AxiLiteWriteMasterType;
      axilWriteSlave  : out AxiLiteWriteSlaveType := AXI_LITE_WRITE_SLAVE_EMPTY_DECERR_C;
      axilReadMaster  : in  AxiLiteReadMasterType;
      axilReadSlave   : out AxiLiteReadSlaveType  := AXI_LITE_READ_SLAVE_EMPTY_DECERR_C;

      -- Status inputs
      timingRxClkLocked : in sl;
      tempAlertL        : in sl;
      -- Raw carrier rail-good inputs; synchronized by WarmTdmConfig.
      railGood : in slv(10 downto 0) := (others => '0');
      -- Application feedback, already synchronized to axilClk.
      dacInitIdle  : in sl := '1';
      dacInitDone  : in sl := '0';
      dacInitError : in sl := '0';

      -- PGP ring address (hardware-discovered, same axilClk domain), aggregated
      -- into the config bus as the frame-header boardId.
      boardId           : in slv(2 downto 0) := "000";

      -- Aggregated board configuration + identity bus. Pin-facing fields are
      -- broken out to physical pins at the board top; identity/filter fields are
      -- consumed by DataPath. asicReset is a logic level (open-drain tristate is
      -- applied at the pad).
      config      : out WarmTdmConfigType := warmTdmConfigInit(BICEP_G)

      );

end entity WarmTdmConfig;

architecture rtl of WarmTdmConfig is

   type RegType is record
      anaPwrEn       : sl;
      anaPwrEnAxi    : sl;
      asicReset      : sl;
      adcFilterEn    : slv(7 downto 0);
      groupId        : slv(7 downto 0);
      ledEn          : sl;
      dacEnable      : sl;
      axilWriteSlave : AxiLiteWriteSlaveType;
      axilReadSlave  : AxiLiteReadSlaveType;
   end record;

   constant REG_INIT_C : RegType := (
      anaPwrEn       => '0',
      anaPwrEnAxi    => ite(BICEP_G, '0', '1'),
      asicReset      => '1',
      adcFilterEn    => (others => '0'),
      groupId        => (others => '0'),
      ledEn          => '1',
      dacEnable      => '0',
      axilWriteSlave => AXI_LITE_WRITE_SLAVE_INIT_C,
      axilReadSlave  => AXI_LITE_READ_SLAVE_INIT_C);

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

   signal timingRxClkLockedSync : sl;
   signal tempAlertSync : sl;
   signal dacInitRequest, dacReady : sl;
   signal dacState : slv(2 downto 0);
   signal dacFault : slv(5 downto 0);
   signal dacEnable : sl;
   signal railGoodSync : slv(10 downto 0);
   constant CARRIER_TYPE_C : slv(7 downto 0) := toSlv(ite(BICEP_G, 1, 0), 8);
   -- Bit 0: rail-good; bit 1: guarded HIGH/OSC SYNC; bit 2: DAC startup.
   constant CARRIER_CAPS_C : slv(31 downto 0) := toSlv(ite(BICEP_G, 7, 0), 32);

begin

   U_TempAlertSync : entity surf.Synchronizer
      generic map (
         TPD_G  => TPD_G,
         INIT_G => "11")
      port map (
         clk     => axilClk,
         rst     => axilRst,
         dataIn  => tempAlertL,
         dataOut => tempAlertSync);

   GEN_BICEP_STARTUP : if BICEP_G generate
      U_DacStartup : entity warm_tdm.WarmTdmDacStartup
         generic map (
            TPD_G => TPD_G,
            SETTLE_CYCLES_G => ite(SIMULATION_G, 16, integer(2.0*AXIL_CLK_FREQ_G)),
            TIMEOUT_CYCLES_G => ite(SIMULATION_G, 1024, integer(5.0*AXIL_CLK_FREQ_G)),
            DAC_SETTLE_CYCLES_G => ite(SIMULATION_G, 16, integer(0.001*AXIL_CLK_FREQ_G)))
         port map (
            clk          => axilClk,
            rst          => axilRst,
            powerEnable  => r.anaPwrEnAxi,
            railsGood    => uAnd(railGoodSync) and r.anaPwrEn,
            timingLocked => timingRxClkLockedSync,
            initIdle     => dacInitIdle,
            initDone     => dacInitDone,
            initError    => dacInitError,
            initRequest  => dacInitRequest,
            ready        => dacReady,
            state        => dacState,
            fault        => dacFault);
      dacEnable <= r.dacEnable and dacReady and r.anaPwrEnAxi and
                   uAnd(railGoodSync) and timingRxClkLockedSync;
   end generate;
   GEN_LEGACY_STARTUP : if not BICEP_G generate
      dacInitRequest <= '1';
      dacEnable <= '1';
      dacReady <= '0';
      dacState <= (others => '0');
      dacFault <= (others => '0');
   end generate;

   U_RailGoodSync : entity surf.SynchronizerVector
      generic map (
         TPD_G   => TPD_G,
         WIDTH_G => 11)
      port map (
         clk     => axilClk,       -- [in]
         rst     => axilRst,       -- [in]
         dataIn  => railGood,      -- [in]
         dataOut => railGoodSync); -- [out]

   U_Synchronizer_1 : entity surf.Synchronizer
      generic map (
         TPD_G => TPD_G)
      port map (
         clk     => axilClk,                 -- [in]
         rst     => axilRst,                 -- [in]
         dataIn  => timingRxClkLocked,       -- [in]
         dataOut => timingRxClkLockedSync);  -- [out]

   -------------------------------------------------------------------------------------------------
   -- Reset ASIC at startup
   -------------------------------------------------------------------------------------------------
--    U_PwrUpRst_1 : entity surf.PwrUpRst
--       generic map (
--          TPD_G          => TPD_G,
--          SIM_SPEEDUP_G  => SIMULATION_G,
--          OUT_POLARITY_G => '0',
-- --         USE_DSP_G      => USE_DSP_G,
--          DURATION_G     => ite(SIMULATION_G, 1250, 5*125000000))
--       port map (
--          arst   => r.asicReset,         -- [in]
--          clk    => axilClk,             -- [in]
--          rstOut => asicResetB);         -- [out]


   comb : process (all) is
      variable v      : RegType;
      variable axilEp : AxiLiteEndpointType;
   begin
      v := r;

      --------------------
      -- AXI Lite
      --------------------
      axiSlaveWaitTxn(axilEp, axilWriteMaster, axilReadMaster, v.axilWriteSlave, v.axilReadSlave);

      axiSlaveRegister(axilEp, X"00", 0, v.anaPwrEnAxi);
      axiSlaveRegisterR(axilEp, X"00", 1, r.anaPwrEn);
      axiSlaveRegister(axilEp, X"14", 0, v.ledEn);
      axiSlaveRegisterR(axilEp, X"18", 0, tempAlertSync);
      axiSlaveRegister(axilEp, X"20", 0, v.asicReset);
      axiSlaveRegister(axilEp, X"24", 0, v.adcFilterEn);
      axiSlaveRegister(axilEp, X"28", 0, v.groupId);
      -- Read-only: the PGP ring address this board discovered (frame-header
      -- boardId). Software cannot otherwise see it.
      axiSlaveRegisterR(axilEp, X"2C", 0, boardId);

      axiSlaveRegisterR(axilEp, X"30", 0, CARRIER_TYPE_C);
      axiSlaveRegisterR(axilEp, X"34", 0, CARRIER_CAPS_C);
      if BICEP_G then
         axiSlaveRegisterR(axilEp, X"38", 0, railGoodSync);
         axiSlaveRegister(axilEp, X"3C", 0, v.dacEnable);
         axiSlaveRegisterR(axilEp, X"40", 0, dacReady);
         axiSlaveRegisterR(axilEp, X"40", 1, dacEnable);
         axiSlaveRegisterR(axilEp, X"40", 2, dacInitRequest);
         axiSlaveRegisterR(axilEp, X"40", 8, dacState);
         axiSlaveRegisterR(axilEp, X"44", 0, dacFault);
         -- Enabling before readiness is deliberately not queued. Recovered
         -- hardware needs a fresh explicit enable, never a stale request.
         if dacReady = '0' or uAnd(railGoodSync) = '0' or
            timingRxClkLockedSync = '0' or v.anaPwrEnAxi = '0' then
            v.dacEnable := '0';
         end if;
      else
         axiSlaveRegisterR(axilEp, X"38", 0, toSlv(0, 11));
      end if;

      axiSlaveDefault(axilEp, v.axilWriteSlave, v.axilReadSlave, AXI_RESP_DECERR_C);

      -- Turn on analog power on startup once rx clock is locked
      if (r.anaPwrEn = '0' and r.anaPwrEnAxi = '1' and timingRxClkLockedSync = '1') then
         v.anaPwrEn := '1';
      end if;

      if (r.anaPwrEnAxi = '0') then
         v.anaPwrEn := '0';
      end if;

      if (axilRst = '1') then
         v := REG_INIT_C;
      end if;

      rin <= v;

      axilWriteSlave <= r.axilWriteSlave;
      axilReadSlave  <= r.axilReadSlave;

      -- Drive the aggregated config bus. boardId is a status input passed
      -- through; asicReset is exposed as a logic level (the open-drain tristate
      -- is applied at the board-top pad, not here).
      config.boardId     <= boardId;
      config.groupId     <= r.groupId;
      config.adcFilterEn <= r.adcFilterEn;
      config.ledEn       <= r.ledEn;
      config.anaPwrEn    <= r.anaPwrEn;
      config.ampPdB      <= (others => dacEnable);
      config.dacInit     <= dacInitRequest;
      config.dacEnable   <= dacEnable;
      config.asicReset   <= r.asicReset;

   end process;

   seq : process (axilClk) is
   begin
      if (rising_edge(axilClk)) then
         r <= rin after TPD_G;
      end if;
   end process;

end architecture rtl;
