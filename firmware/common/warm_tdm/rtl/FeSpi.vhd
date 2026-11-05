-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Front-end serial DAC subsystem. Keeps legacy and BICEP SPI, initialization,
-- reset/LDAC and TES relay policies behind the same board-level interface.
-- All controls and initialization status use axilClk.
library ieee;
use ieee.std_logic_1164.all;
library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;
library warm_tdm;

entity FeSpi is
   generic (
      TPD_G               : time := 1 ns;
      BICEP_G             : boolean := false;
      FE_DAC_CHIPS_G      : integer range 2 to 3 := 3;
      CLK_PERIOD_G        : real := 8.0e-9;
      SPI_SCLK_PERIOD_G   : real := 1.0e-6;
      RESET_WAIT_CYCLES_G : positive := 125000);
   port (
      axilClk      : in sl;
      axilRst      : in sl;
      initRequest  : in sl;
      outputEnable : in sl;
      -- Both SPI engines must acknowledge idle/done; either can report error.
      -- Legacy has no automatic initialization: idle=1, done=0, error=0.
      initIdle     : out sl;
      initDone     : out sl;
      initError    : out sl;
      -- Slow front-end DACs: existing AXI window, decoded by the board crossbar.
      feAxilReadMaster    : in  AxiLiteReadMasterType;
      feAxilReadSlave     : out AxiLiteReadSlaveType;
      feAxilWriteMaster   : in  AxiLiteWriteMasterType;
      feAxilWriteSlave    : out AxiLiteWriteSlaveType;
      -- TES DACs: existing AXI window, decoded by the board crossbar.
      tesAxilReadMaster   : in  AxiLiteReadMasterType;
      tesAxilReadSlave    : out AxiLiteReadSlaveType;
      tesAxilWriteMaster  : in  AxiLiteWriteMasterType;
      tesAxilWriteSlave   : out AxiLiteWriteSlaveType;
      -- TES relay and LDAC registers: existing AXI window, decoded by the board crossbar.
      ctrlAxilReadMaster  : in  AxiLiteReadMasterType;
      ctrlAxilReadSlave   : out AxiLiteReadSlaveType;
      ctrlAxilWriteMaster : in  AxiLiteWriteMasterType;
      ctrlAxilWriteSlave  : out AxiLiteWriteSlaveType;
      feDacSclk   : out sl;
      feDacMiso   : in sl;
      feDacMosi   : out sl;
      feDacSyncB  : out slv(FE_DAC_CHIPS_G-1 downto 0);
      feDacResetB : out slv(FE_DAC_CHIPS_G-1 downto 0) := (others => '1');
      feDacLdacB  : out slv(FE_DAC_CHIPS_G-1 downto 0) := (others => '1');
      tesDacSclk  : out sl;
      tesDacDin   : out sl;
      tesDacCsL   : out slv(7 downto 0);
      tesDacLdacL : out sl := '0';
      tesDelatch  : out slv(7 downto 0) := (others => '0'));
end entity FeSpi;

architecture rtl of FeSpi is
   constant INI_WRITE_REG_C : Slv32Array(1 downto 0) := (0 => X"00000000", 1 => X"FFFFFFFF");
   signal tesDelatchInt, tesDacLdacLInt : slv(31 downto 0);
   signal tesDacPwrUpLdacL : sl;
   signal serialDone, serialIdle, serialError : slv(1 downto 0);
   signal tesInitLdacL, feInitResetL : sl;
begin
   U_AxiLiteRegs_1 : entity surf.AxiLiteRegs
      generic map (
         TPD_G           => TPD_G,
         NUM_WRITE_REG_G => 2,
         NUM_READ_REG_G  => 1,
         INI_WRITE_REG_G => INI_WRITE_REG_C)
      port map (
         axiClk           => axilClk,
         axiClkRst        => axilRst,
         axiReadMaster    => ctrlAxilReadMaster,
         axiReadSlave     => ctrlAxilReadSlave,
         axiWriteMaster   => ctrlAxilWriteMaster,
         axiWriteSlave    => ctrlAxilWriteSlave,
         writeRegister(0) => tesDelatchInt,
         writeRegister(1) => tesDacLdacLInt);

   GEN_LEGACY : if not BICEP_G generate
      U_FE_SPI : entity surf.AxiSpiMaster
         generic map (
            TPD_G             => TPD_G,
            ADDRESS_SIZE_G    => 8,
            DATA_SIZE_G       => 16,
            MODE_G            => "WO",
            SHADOW_EN_G       => true,
            CPHA_G            => '1',
            CPOL_G            => '0',
            CLK_PERIOD_G      => CLK_PERIOD_G,
            SPI_SCLK_PERIOD_G => SPI_SCLK_PERIOD_G,
            SPI_NUM_CHIPS_G   => FE_DAC_CHIPS_G)
         port map (
            axiClk         => axilClk,
            axiRst         => axilRst,
            axiReadMaster  => feAxilReadMaster,
            axiReadSlave   => feAxilReadSlave,
            axiWriteMaster => feAxilWriteMaster,
            axiWriteSlave  => feAxilWriteSlave,
            coreSclk       => feDacSclk,
            coreSDin       => feDacMiso,
            coreSDout      => feDacMosi,
            coreMCsb       => feDacSyncB);

      U_AxiSpiMaster_FE_TES_DACS : entity surf.AxiSpiMaster
         generic map (
            TPD_G             => TPD_G,
            ADDRESS_SIZE_G    => 0,
            DATA_SIZE_G       => 16,
            MODE_G            => "WO",
            SHADOW_EN_G       => true,
            SHADOW_MEM_TYPE_G => "distributed",
            CPHA_G            => '0',
            CPOL_G            => '0',
            CLK_PERIOD_G      => CLK_PERIOD_G,
            SPI_SCLK_PERIOD_G => SPI_SCLK_PERIOD_G,
            SPI_NUM_CHIPS_G   => 8)
         port map (
            axiClk         => axilClk,
            axiRst         => axilRst,
            axiReadMaster  => tesAxilReadMaster,
            axiReadSlave   => tesAxilReadSlave,
            axiWriteMaster => tesAxilWriteMaster,
            axiWriteSlave  => tesAxilWriteSlave,
            coreSclk       => tesDacSclk,
            coreSDin       => '0',
            coreSDout      => tesDacDin,
            coreMCsb       => tesDacCsL);

      serialDone <= (others => '0');
      serialIdle <= (others => '1');
      serialError <= (others => '0');
      feDacResetB <= (others => '1');
      feDacLdacB <= (others => '1');

      tesDelatch <= tesDelatchInt(7 downto 0);

      U_PwrUpRst_1 : entity surf.PwrUpRst
         generic map (
            TPD_G          => TPD_G,
            OUT_POLARITY_G => '0',
            DURATION_G     => 10)
         port map (
            clk    => axilClk,
            rstOut => tesDacPwrUpLdacL);

      tesDacLdacL <= tesDacPwrUpLdacL when tesDacPwrUpLdacL = '0' else tesDacLdacLInt(0);
   end generate GEN_LEGACY;

   GEN_BICEP : if BICEP_G generate
      assert FE_DAC_CHIPS_G = 2 report "BICEP requires two AD5679R devices" severity failure;
      U_FeDacs : entity warm_tdm.BicepDacSpi
         generic map (
            TPD_G               => TPD_G,
            TES_G               => false,
            CLK_PERIOD_G        => CLK_PERIOD_G,
            SPI_SCLK_PERIOD_G   => SPI_SCLK_PERIOD_G,
            RESET_WAIT_CYCLES_G => RESET_WAIT_CYCLES_G)
         port map (
            clk            => axilClk,
            rst            => axilRst,
            initRequest    => initRequest,
            outputEnable   => outputEnable,
            initIdle       => serialIdle(0),
            initDone       => serialDone(0),
            initError      => serialError(0),
            axiReadMaster  => feAxilReadMaster,
            axiReadSlave   => feAxilReadSlave,
            axiWriteMaster => feAxilWriteMaster,
            axiWriteSlave  => feAxilWriteSlave,
            sclk           => feDacSclk,
            mosi           => feDacMosi,
            csL            => feDacSyncB,
            resetL         => feInitResetL,
            ldacL          => open);
      feDacResetB <= (others => feInitResetL);
      feDacLdacB <= (others => '1');
      U_TesDacs : entity warm_tdm.BicepDacSpi
         generic map (
            TPD_G               => TPD_G,
            TES_G               => true,
            CLK_PERIOD_G        => CLK_PERIOD_G,
            SPI_SCLK_PERIOD_G   => SPI_SCLK_PERIOD_G,
            RESET_WAIT_CYCLES_G => RESET_WAIT_CYCLES_G)
         port map (
            clk            => axilClk,
            rst            => axilRst,
            initRequest    => initRequest,
            outputEnable   => outputEnable,
            initIdle       => serialIdle(1),
            initDone       => serialDone(1),
            initError      => serialError(1),
            axiReadMaster  => tesAxilReadMaster,
            axiReadSlave   => tesAxilReadSlave,
            axiWriteMaster => tesAxilWriteMaster,
            axiWriteSlave  => tesAxilWriteSlave,
            sclk           => tesDacSclk,
            mosi           => tesDacDin,
            csL            => tesDacCsL,
            resetL         => open,
            ldacL          => tesInitLdacL);
      -- Saved host relay/LDAC values cannot change pins during initialization.
      tesDelatch <= tesDelatchInt(7 downto 0) when outputEnable = '1' else (others => '0');
      tesDacLdacL <= tesDacLdacLInt(0) when outputEnable = '1' else tesInitLdacL;
   end generate GEN_BICEP;

   initIdle <= uAnd(serialIdle);
   initDone <= uAnd(serialDone);
   initError <= uOr(serialError);
end architecture rtl;
