-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Standard   : VHDL 2008
-- Description: Front-end serial DAC subsystem
-------------------------------------------------------------------------------
-- This file is part of Warm TDM. It is subject to the license terms in the
-- LICENSE.txt file found in the top-level directory of this distribution and at:
--    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
-- No part of Warm TDM, including this file, may be copied, modified, propagated,
-- or distributed except according to the terms contained in LICENSE.txt.
-------------------------------------------------------------------------------
-- Front-end serial DAC subsystem. Selects host-only or initialized SPI,
-- with device reset/LDAC and TES relay controls behind one interface.
-- All controls and initialization status use axilClk.

library ieee;
use ieee.std_logic_1164.all;

library surf;
use surf.StdRtlPkg.all;
use surf.AxiLitePkg.all;

library warm_tdm;

entity FeSpi is
   generic (
      TPD_G               : time                 := 1 ns;
      AUTO_INIT_G         : boolean              := false;
      FE_DAC_CHIPS_G      : integer range 2 to 3 := 3;
      CLK_PERIOD_G        : real                 := 8.0E-9;  -- seconds
      SPI_SCLK_PERIOD_G   : real                 := 1.0E-6;  -- seconds
      RESET_WAIT_CYCLES_G : positive             := 125000);
   port (
      -- AXI clock domain
      axilClk      : in  sl;
      axilRst      : in  sl;
      initRequest  : in  sl;
      outputEnable : in  sl;
      -- Both SPI engines must acknowledge idle/done; either can report error.
      -- Host-only mode has no automatic initialization: idle=1, done=0, error=0.
      initIdle  : out sl;
      initDone  : out sl;
      initError : out sl;
      -- Slow front-end DACs: existing AXI window, decoded by the board crossbar.
      feAxilReadMaster  : in  AxiLiteReadMasterType;
      feAxilReadSlave   : out AxiLiteReadSlaveType;
      feAxilWriteMaster : in  AxiLiteWriteMasterType;
      feAxilWriteSlave  : out AxiLiteWriteSlaveType;
      -- TES DACs: existing AXI window, decoded by the board crossbar.
      tesAxilReadMaster  : in  AxiLiteReadMasterType;
      tesAxilReadSlave   : out AxiLiteReadSlaveType;
      tesAxilWriteMaster : in  AxiLiteWriteMasterType;
      tesAxilWriteSlave  : out AxiLiteWriteSlaveType;
      -- TES relay and LDAC registers: existing AXI window, decoded by the board crossbar.
      ctrlAxilReadMaster  : in  AxiLiteReadMasterType;
      ctrlAxilReadSlave   : out AxiLiteReadSlaveType;
      ctrlAxilWriteMaster : in  AxiLiteWriteMasterType;
      ctrlAxilWriteSlave  : out AxiLiteWriteSlaveType;

      -- Serial device pins
      feDacSclk   : out sl;
      feDacMiso   : in  sl;
      feDacMosi   : out sl;
      feDacSyncB  : out slv(FE_DAC_CHIPS_G-1 downto 0);
      feDacResetB : out slv(FE_DAC_CHIPS_G-1 downto 0) := (others => '1');
      feDacLdacB  : out slv(FE_DAC_CHIPS_G-1 downto 0) := (others => '1');
      tesDacSclk  : out sl;
      tesDacDin   : out sl;
      tesDacCsL   : out slv(7 downto 0);
      tesDacLdacL : out sl                             := '0';
      tesDelatch  : out slv(7 downto 0)                := (others => '0'));
end entity FeSpi;

architecture rtl of FeSpi is

   constant INI_WRITE_REG_C : Slv32Array(1 downto 0) := (
      0 => X"00000000",
      1 => X"FFFFFFFF");
   type RegType is record
      tesDelatch  : slv(7 downto 0);
      tesDacLdacL : sl;
      initIdle    : sl;
      initDone    : sl;
      initError   : sl;
   end record;
   constant REG_INIT_C : RegType := (
      tesDelatch  => (others => '0'),
      tesDacLdacL => ite(AUTO_INIT_G, '1', '0'),
      initIdle    => '1',
      initDone    => '0',
      initError   => '0');
   signal r                : RegType := REG_INIT_C;
   signal rin              : RegType;
   signal tesDelatchInt    : slv(31 downto 0);
   signal tesDacLdacLInt   : slv(31 downto 0);
   signal tesDacPwrUpLdacL : sl;
   signal spiDone          : slv(1 downto 0);
   signal spiIdle          : slv(1 downto 0);
   signal spiError         : slv(1 downto 0);
   signal tesInitLdacL     : sl;
   signal feInitResetL     : sl;

begin

   U_AxiLiteRegs_1 : entity surf.AxiLiteRegs
      generic map (
         TPD_G           => TPD_G,
         NUM_WRITE_REG_G => 2,
         NUM_READ_REG_G  => 1,
         INI_WRITE_REG_G => INI_WRITE_REG_C)
      port map (
         axiClk           => axilClk,              -- [in]
         axiClkRst        => axilRst,              -- [in]
         axiReadMaster    => ctrlAxilReadMaster,   -- [in]
         axiReadSlave     => ctrlAxilReadSlave,    -- [out]
         axiWriteMaster   => ctrlAxilWriteMaster,  -- [in]
         axiWriteSlave    => ctrlAxilWriteSlave,   -- [out]
         writeRegister(0) => tesDelatchInt,        -- [out]
         writeRegister(1) => tesDacLdacLInt);      -- [out]

   GEN_HOST : if not AUTO_INIT_G generate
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
            axiClk         => axilClk,            -- [in]
            axiRst         => axilRst,            -- [in]
            axiReadMaster  => feAxilReadMaster,   -- [in]
            axiReadSlave   => feAxilReadSlave,    -- [out]
            axiWriteMaster => feAxilWriteMaster,  -- [in]
            axiWriteSlave  => feAxilWriteSlave,   -- [out]
            coreSclk       => feDacSclk,          -- [out]
            coreSDin       => feDacMiso,          -- [in]
            coreSDout      => feDacMosi,          -- [out]
            coreMCsb       => feDacSyncB);        -- [out]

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
            axiClk         => axilClk,             -- [in]
            axiRst         => axilRst,             -- [in]
            axiReadMaster  => tesAxilReadMaster,   -- [in]
            axiReadSlave   => tesAxilReadSlave,    -- [out]
            axiWriteMaster => tesAxilWriteMaster,  -- [in]
            axiWriteSlave  => tesAxilWriteSlave,   -- [out]
            coreSclk       => tesDacSclk,          -- [out]
            coreSDin       => '0',                 -- [in]
            coreSDout      => tesDacDin,           -- [out]
            coreMCsb       => tesDacCsL);          -- [out]

      spiDone     <= (others => '0');
      spiIdle     <= (others => '1');
      spiError    <= (others => '0');
      feDacResetB <= (others => '1');
      feDacLdacB  <= (others => '1');

      U_PwrUpRst_1 : entity surf.PwrUpRst
         generic map (
            TPD_G          => TPD_G,
            OUT_POLARITY_G => '0',
            DURATION_G     => 10)
         port map (
            clk    => axilClk,            -- [in]
            rstOut => tesDacPwrUpLdacL);  -- [out]

   end generate GEN_HOST;

   GEN_AUTO_INIT : if AUTO_INIT_G generate
      assert FE_DAC_CHIPS_G = 2 report "Automatic FE initialization requires two AD5679R devices" severity failure;
      U_FeDacs : entity warm_tdm.SerialDacDriver
         generic map (
            TPD_G               => TPD_G,
            AD5542_G            => false,
            CLK_PERIOD_G        => CLK_PERIOD_G,
            SPI_SCLK_PERIOD_G   => SPI_SCLK_PERIOD_G,
            RESET_WAIT_CYCLES_G => RESET_WAIT_CYCLES_G)
         port map (
            clk            => axilClk,            -- [in]
            rst            => axilRst,            -- [in]
            initRequest    => initRequest,        -- [in]
            outputEnable   => outputEnable,       -- [in]
            initIdle       => spiIdle(0),         -- [out]
            initDone       => spiDone(0),         -- [out]
            initError      => spiError(0),        -- [out]
            axiReadMaster  => feAxilReadMaster,   -- [in]
            axiReadSlave   => feAxilReadSlave,    -- [out]
            axiWriteMaster => feAxilWriteMaster,  -- [in]
            axiWriteSlave  => feAxilWriteSlave,   -- [out]
            sclk           => feDacSclk,          -- [out]
            mosi           => feDacMosi,          -- [out]
            csL            => feDacSyncB,         -- [out]
            resetL         => feInitResetL,       -- [out]
            ldacL          => open);              -- [out]
      feDacResetB <= (others => feInitResetL);
      feDacLdacB  <= (others => '1');
      U_TesDacs : entity warm_tdm.SerialDacDriver
         generic map (
            TPD_G               => TPD_G,
            AD5542_G            => true,
            CLK_PERIOD_G        => CLK_PERIOD_G,
            SPI_SCLK_PERIOD_G   => SPI_SCLK_PERIOD_G,
            RESET_WAIT_CYCLES_G => RESET_WAIT_CYCLES_G)
         port map (
            clk            => axilClk,             -- [in]
            rst            => axilRst,             -- [in]
            initRequest    => initRequest,         -- [in]
            outputEnable   => outputEnable,        -- [in]
            initIdle       => spiIdle(1),          -- [out]
            initDone       => spiDone(1),          -- [out]
            initError      => spiError(1),         -- [out]
            axiReadMaster  => tesAxilReadMaster,   -- [in]
            axiReadSlave   => tesAxilReadSlave,    -- [out]
            axiWriteMaster => tesAxilWriteMaster,  -- [in]
            axiWriteSlave  => tesAxilWriteSlave,   -- [out]
            sclk           => tesDacSclk,          -- [out]
            mosi           => tesDacDin,           -- [out]
            csL            => tesDacCsL,           -- [out]
            resetL         => open,                -- [out]
            ldacL          => tesInitLdacL);       -- [out]
   end generate GEN_AUTO_INIT;

   -- Selection and acknowledgement reduction each add one axilClk cycle.
   -- Host writes accepted by a serial engine finish even if enable is revoked;
   -- relay/LDAC selection follows the sampled enable on the next clock edge.
   comb : process (all) is
      variable v : RegType;
   begin
      v := r;
      v.initIdle := uAnd(spiIdle);
      v.initDone := uAnd(spiDone);
      v.initError := uOr(spiError);
      v.tesDelatch := tesDelatchInt(7 downto 0);
      v.tesDacLdacL := tesDacLdacLInt(0);
      if AUTO_INIT_G then
         -- Saved host values cannot change pins during initialization.
         if outputEnable = '0' then
            v.tesDelatch := (others => '0');
            v.tesDacLdacL := tesInitLdacL;
         end if;
      elsif tesDacPwrUpLdacL = '0' then
         v.tesDacLdacL := '0';
      end if;

      -- These pin registers deliberately keep sampling through AXI reset.
      -- The legacy LDAC pulse is cold-start only, so runtime reset must not
      -- reapply its configuration-time low initializer. Child register banks
      -- own reset of the host controls and engine acknowledgements.
      rin         <= v;
      tesDelatch  <= r.tesDelatch;
      tesDacLdacL <= r.tesDacLdacL;
      initIdle    <= r.initIdle;
      initDone    <= r.initDone;
      initError   <= r.initError;
   end process comb;

   seq : process (axilClk) is
   begin
      if rising_edge(axilClk) then
         r <= rin after TPD_G;
      end if;
   end process seq;

end architecture rtl;
