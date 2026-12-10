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
      TPD_G   : time    := 1 ns;
      BOARD_TYPE_G: WarmTdmBoardType := REV1_C);
   port (
      axilClk         : in  sl;
      axilRst         : in  sl;
      axilWriteMaster : in  AxiLiteWriteMasterType;
      axilWriteSlave  : out AxiLiteWriteSlaveType := AXI_LITE_WRITE_SLAVE_EMPTY_DECERR_C;
      axilReadMaster  : in  AxiLiteReadMasterType;
      axilReadSlave   : out AxiLiteReadSlaveType  := AXI_LITE_READ_SLAVE_EMPTY_DECERR_C;

      startupRequest : out WarmTdmStartupRequestType;
      startupStatus  : in  WarmTdmStartupStatusType;

      -- PGP ring address (hardware-discovered, same axilClk domain), aggregated
      -- into the config bus as the frame-header boardId.
      boardId : in  slv(2 downto 0) := "000";

      -- Aggregated board configuration + identity bus. Pin-facing fields are
      -- broken out to physical pins at the board top; identity/filter fields are
      -- consumed by DataPath. asicReset is a logic level (open-drain tristate is
      -- applied at the pad).
      config : out WarmTdmConfigType := warmTdmConfigInit(BOARD_TYPE_G);
      -- Asynchronous physical input, synchronized internally
      tempAlertL : in  sl);

end entity WarmTdmConfig;

architecture rtl of WarmTdmConfig is

   type RegType is record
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
      anaPwrEnAxi    => ite(BOARD_TYPE_G = BICEP_C, '0', '1'),
      asicReset      => '1',
      adcFilterEn    => (others => '0'),
      groupId        => (others => '0'),
      ledEn          => '1',
      dacEnable      => '0',
      axilWriteSlave => AXI_LITE_WRITE_SLAVE_INIT_C,
      axilReadSlave  => AXI_LITE_READ_SLAVE_INIT_C);

   signal r   : RegType := REG_INIT_C;
   signal rin : RegType;

   signal tempAlertSync    : sl;
   constant CARRIER_TYPE_C : slv(7 downto 0) := toSlv(ite(BOARD_TYPE_G = BICEP_C, 1, 0), 8);
   -- Bit 0: rail-good; bit 1: guarded static/OSC SYNC; bit 2: DAC startup.
   constant CARRIER_CAPS_C : slv(31 downto 0) := toSlv(ite(BOARD_TYPE_G = BICEP_C, 7, 0), 32);

begin

   U_TempAlertSync : entity surf.Synchronizer
      generic map (
         TPD_G  => TPD_G,
         INIT_G => "11")
      port map (
         clk     => axilClk,         -- [in]
         rst     => axilRst,         -- [in]
         dataIn  => tempAlertL,      -- [in]
         dataOut => tempAlertSync);  -- [out]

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
      axiSlaveRegisterR(axilEp, X"00", 1, startupStatus.analogPower);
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
      if BOARD_TYPE_G = BICEP_C then
         axiSlaveRegisterR(axilEp, X"38", 0, startupStatus.railGood);
         axiSlaveRegister(axilEp, X"3C", 0, v.dacEnable);
         axiSlaveRegisterR(axilEp, X"40", 0, startupStatus.ready);
         axiSlaveRegisterR(axilEp, X"40", 1, startupStatus.enabled);
         axiSlaveRegisterR(axilEp, X"40", 2, startupStatus.initRequest);
         axiSlaveRegisterR(axilEp, X"40", 8, startupStatus.state);
         axiSlaveRegisterR(axilEp, X"44", 0, startupStatus.fault);
         -- Enabling before readiness is deliberately not queued. Recovered
         -- hardware needs a fresh explicit enable, never a stale request.
         if startupStatus.clearEnable = '1' or v.anaPwrEnAxi = '0' then
            v.dacEnable := '0';
         end if;
      else
         axiSlaveRegisterR(axilEp, X"38", 0, toSlv(0, 11));
      end if;

      axiSlaveDefault(axilEp, v.axilWriteSlave, v.axilReadSlave, AXI_RESP_DECERR_C);

      if (axilRst = '1') then
         v := REG_INIT_C;
      end if;

      rin <= v;

      axilWriteSlave <= r.axilWriteSlave;
      axilReadSlave  <= r.axilReadSlave;

      -- Drive the aggregated config bus. boardId is a status input passed
      -- through; asicReset is exposed as a logic level (the open-drain tristate
      -- is applied at the board-top pad, not here).
      config.boardId             <= boardId;
      config.groupId             <= r.groupId;
      config.adcFilterEn         <= r.adcFilterEn;
      config.ledEn               <= r.ledEn;
      config.anaPwrEn            <= startupStatus.analogPower;
      config.ampPdB              <= (others => startupStatus.enabled);
      config.dacInit             <= startupStatus.initRequest;
      config.dacEnable           <= startupStatus.enabled;
      config.asicReset           <= r.asicReset;
      startupRequest.analogPower <= r.anaPwrEnAxi;
      startupRequest.dacEnable   <= r.dacEnable;

   end process comb;

   seq : process (axilClk) is
   begin
      if (rising_edge(axilClk)) then
         r <= rin after TPD_G;
      end if;
   end process seq;

end architecture rtl;
