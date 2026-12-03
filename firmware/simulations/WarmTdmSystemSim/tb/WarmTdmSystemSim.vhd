-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-------------------------------------------------------------------------------
-- Description: Configured Rev1/Bicep board-group simulation.
--
-- The generated package selects board assemblies, timing/PGP ring wiring,
-- load topology and host endpoints. Production register/data transports and
-- the separate simulator identity/fault-control service remain independent.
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
use ieee.std_logic_unsigned.all;
use ieee.std_logic_arith.all;

library surf;
use surf.StdRtlPkg.all;

library warm_tdm;
use warm_tdm.SimPkg.all;
use warm_tdm.WarmTdmSystemSimConfigPkg.all;
use warm_tdm.WaferSimPkg.all;

entity WarmTdmSystemSim is
end entity WarmTdmSystemSim;

architecture rtl of WarmTdmSystemSim is

   function simulatedColumnsPerDetector (
      physicalColumns : positive;
      warmColumns     : positive;
      numDetectors    : positive)
      return positive is
      variable available : natural;
   begin
      available := warmColumns / numDetectors;
      if available = 0 then
         return 1;
      elsif available < physicalColumns then
         return available;
      else
         return physicalColumns;
      end if;
   end function simulatedColumnsPerDetector;

   constant ROW_BOARDS_C           : positive := 1;
   constant NUM_DETECTORS_C        : positive := DETECTORS_C;
   constant LOCAL_LOAD_C           : string := LOAD_C;
   constant USE_FLOAT_PID_C        : boolean := FLOAT_PID_C;
   constant LOCAL_VARIATION_SEED_C : natural := VARIATION_SEED_C;
   constant TES_CURRENT_SCALE_C    : real := 1.0;
   constant WAFER_PROFILE_C        : WaferProfileType := waferProfile(LOCAL_LOAD_C);

   constant NUM_ROW_SELECTS_C : integer range 1 to 32 :=
                                                         WAFER_PROFILE_C.topology.rowsPerBank;
   constant NUM_CHIP_SELECTS_C : integer range 0 to 8  :=
                                                          ite(WAFER_PROFILE_C.topology.twoLevel,
                                                                WAFER_PROFILE_C.topology.numBanks, 0);

   constant GROUP_SIZE_C           : integer := COLUMN_BOARDS_C + ROW_BOARDS_C;
   constant TPD_C                  : time    := 1 ns;
   constant NUM_WARM_COLUMNS_C     : positive := COLUMN_BOARDS_C*8;
   constant NUM_WARM_ROW_LINES_C   : positive := ROW_BOARDS_C*32;
   constant COLUMNS_PER_DETECTOR_C : positive :=
                                                 simulatedColumnsPerDetector(
                                                                               WAFER_PROFILE_C.topology.physicalColumns,
                                                                               NUM_WARM_COLUMNS_C,
                                                                               NUM_DETECTORS_C);
   constant WARM_DETECTOR_MAP_C : IntegerVector(0 to NUM_WARM_COLUMNS_C-1) :=
                                                                              presetWarmDetectorMap(
                                                                                                      LOCAL_LOAD_C, NUM_WARM_COLUMNS_C, NUM_DETECTORS_C,
                                                                                                      COLUMNS_PER_DETECTOR_C);
   constant WARM_COLUMN_MAP_C : IntegerVector(0 to NUM_WARM_COLUMNS_C-1) :=
                                                                            presetWarmColumnMap(
                                                                                                  LOCAL_LOAD_C, NUM_WARM_COLUMNS_C, NUM_DETECTORS_C,
                                                                                                  COLUMNS_PER_DETECTOR_C);
   constant RS_LINE_MAP_C : IntegerVector(
      0 to NUM_DETECTORS_C*WAFER_PROFILE_C.topology.rowsPerBank-1) :=
      presetRsLineMap(
      LOCAL_LOAD_C, NUM_DETECTORS_C,
      WAFER_PROFILE_C.topology.rowsPerBank,
      WAFER_PROFILE_C.topology.numBanks,
      WAFER_PROFILE_C.topology.twoLevel);
   constant CS_LINE_MAP_C : IntegerVector(
      0 to NUM_DETECTORS_C*WAFER_PROFILE_C.topology.numBanks-1) :=
      presetCsLineMap(
      LOCAL_LOAD_C, NUM_DETECTORS_C,
      WAFER_PROFILE_C.topology.rowsPerBank,
      WAFER_PROFILE_C.topology.numBanks,
      WAFER_PROFILE_C.topology.twoLevel);

   -------------------------------------------------------------------------------------------------
   -- Ring network
   -- Pgp carried on rj45TimingMgt for compatibility with older Column Module
   -------------------------------------------------------------------------------------------------
   signal rj45TimingClkP  : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45TimingClkN  : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45TimingDataP : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45TimingDataN : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45TimingMgtP  : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45TimingMgtN  : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45PgpMgtP     : slv(GROUP_SIZE_C-1 downto 0);
   signal rj45PgpMgtN     : slv(GROUP_SIZE_C-1 downto 0);

   signal measurements : Slv32Array(0 to GROUP_SIZE_C*64-1) := (others => (others => '0'));
   signal controls     : Slv32Array(0 to GROUP_SIZE_C-1);
   signal status       : Slv32Array(0 to GROUP_SIZE_C-1);
   signal columnDrive  : ColumnCryoDriveArray(0 to NUM_WARM_COLUMNS_C-1) :=
      (others => ZERO_COLUMN_CRYO_DRIVE_C);
   signal columnSense : ColumnCryoSenseArray(0 to NUM_WARM_COLUMNS_C-1) :=
      (others => ZERO_COLUMN_CRYO_SENSE_C);
   signal rowSelectDrive : DifferentialSourceArray(
      0 to NUM_WARM_ROW_LINES_C-1) :=
      (others => ZERO_DIFFERENTIAL_SOURCE_C);

begin

   U_Control : entity warm_tdm.SystemSimControl
      generic map (
         PORT_G   => CONTROL_PORT_C,
         BOARDS_G => GROUP_SIZE_C,
         DIGEST_G => CONFIG_DIGEST_C)
      port map (
         controls     => controls,       -- [out]
         status       => status,         -- [in]
         measurements => measurements);  -- [in]

   assert validLoadName(LOCAL_LOAD_C)
      report "WarmTdmSystemSim: LOCAL_LOAD_C must be LOAD_BOARD, WAFER, WAFER_32, " &
             "WAFER_8X10, BICEP3, NIST_50R, or BA4"
      severity failure;
   assert NUM_WARM_COLUMNS_C >= NUM_DETECTORS_C
      report "WarmTdmSystemSim: each detector needs at least one warm column"
      severity failure;
   assert NUM_DETECTORS_C*topologySelectLines(WAFER_PROFILE_C.topology) <=
          NUM_WARM_ROW_LINES_C
      report "WarmTdmSystemSim: detector assembly needs more physical select lines"
      severity failure;

   GEN_COL_BOARDS : for i in 0 to COLUMN_BOARDS_C-1 generate
      signal localTesBiasP   : RealArray(7 downto 0);
      signal localTesBiasN   : RealArray(7 downto 0);
      signal localSaBiasOutP : CurrentArray(7 downto 0);
      signal localSaBiasOutN : CurrentArray(7 downto 0);
      signal localSaBiasInP  : RealArray(7 downto 0);
      signal localSaBiasInN  : RealArray(7 downto 0);
      signal localSaFbP      : CurrentArray(7 downto 0);
      signal localSaFbN      : CurrentArray(7 downto 0);
      signal localSq1BiasP   : CurrentArray(7 downto 0);
      signal localSq1BiasN   : CurrentArray(7 downto 0);
      signal localSq1FbP     : CurrentArray(7 downto 0);
      signal localSq1FbN     : CurrentArray(7 downto 0);
   begin
      OBSERVE : for channel in 0 to 7 generate
         measurements(64*i+channel)    <= modelSample(localSaFbP(channel).voltage, localSaFbN(channel).voltage);
         measurements(64*i+8+channel)  <= modelSample(localSq1FbP(channel).voltage, localSq1FbN(channel).voltage);
         measurements(64*i+16+channel) <= modelSample(localSq1BiasP(channel).voltage, localSq1BiasN(channel).voltage);
         measurements(64*i+24+channel) <= modelSample(localTesBiasP(channel), localTesBiasN(channel), 0.5E9);
         measurements(64*i+32+channel) <= modelSample(localSaBiasOutP(channel).voltage, localSaBiasOutN(channel).voltage);
      end generate;
      GEN_REV1 : if not BICEP_C generate
         status(i) <= (others => '0');

         U_Rev1ColumnBoardSim : entity warm_tdm.Rev1ColumnBoardSim
            generic map (
               ROW_ADDR_BITS_G         => ROW_ADDR_BITS_C,
               TPD_G                   => TPD_C,
               RING_ADDR_0_G           => (i = 0),
               ETH_10G_G               => ETH_10G_C,
               USE_FLOAT_PID_G         => USE_FLOAT_PID_C,
               SIM_PGP_PORT_NUM_G      => PGP_PORTS_C(i),
               SIM_ETH_SRP_PORT_NUM_G  => SRPBASE_PORTS_C(i),
               SIM_ETH_DATA_PORT_NUM_G => DATABASE_PORTS_C(i))
            port map (
               tesBiasP   => localTesBiasP,    -- [out]
               tesBiasN   => localTesBiasN,    -- [out]
               saBiasOutP => localSaBiasOutP,  -- [out]
               saBiasOutN => localSaBiasOutN,  -- [out]
               saBiasInP  => localSaBiasInP,   -- [in]
               saBiasInN  => localSaBiasInN,   -- [in]
               saFbP      => localSaFbP,       -- [out]
               saFbN      => localSaFbN,       -- [out]
               sq1BiasP   => localSq1BiasP,    -- [out]
               sq1BiasN   => localSq1BiasN,    -- [out]
               sq1FbP     => localSq1FbP,      -- [out]
               sq1FbN     => localSq1FbN,      -- [out]

               -- Incoming connections from last in loop
               rj45TimingRxClkP  => rj45TimingClkP(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxClkN  => rj45TimingClkN(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxDataP => rj45TimingDataP(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               rj45TimingRxDataN => rj45TimingDataN(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               -- PGP ring: RX from the previous node, TX to this node's slot. The
               -- lanes stay wired in both modes; in bypass mode the GTX endpoint is
               -- not generated, so the TX outputs hold their port defaults.
               rj45TimingRxMgtP => rj45TimingMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45TimingRxMgtN => rj45TimingMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45PgpRxMgtP    => rj45PgpMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               rj45PgpRxMgtN    => rj45PgpMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               -- Outgoing connections
               rj45TimingTxClkP  => rj45TimingClkP(i),   -- [out]
               rj45TimingTxClkN  => rj45TimingClkN(i),   -- [out]
               rj45TimingTxDataP => rj45TimingDataP(i),  -- [out]
               rj45TimingTxDataN => rj45TimingDataN(i),  -- [out]
               rj45TimingTxMgtP  => rj45TimingMgtP(i),   -- [out]
               rj45TimingTxMgtN  => rj45TimingMgtN(i),   -- [out]
               rj45PgpTxMgtP     => rj45PgpMgtP(i),      -- [out]
               rj45PgpTxMgtN     => rj45PgpMgtN(i));     -- [out]
      end generate;
      GEN_BICEP : if BICEP_C generate
         U_BicepColumnBoardSim : entity warm_tdm.BicepColumnBoardSim
            generic map (
               ROW_ADDR_BITS_G         => ROW_ADDR_BITS_C,
               TPD_G                   => TPD_C,
               RING_ADDR_0_G           => (i = 0),
               ETH_10G_G               => ETH_10G_C,
               USE_FLOAT_PID_G         => USE_FLOAT_PID_C,
               SIM_PGP_PORT_NUM_G      => PGP_PORTS_C(i),
               SIM_ETH_SRP_PORT_NUM_G  => SRPBASE_PORTS_C(i),
               SIM_ETH_DATA_PORT_NUM_G => DATABASE_PORTS_C(i))
            port map (
               railFault     => controls(i)(10 downto 0),          -- [in]
               timingDisable => controls(i)(11),                   -- [in]
               pgpDisable    => controls(i)(13),                   -- [in]
               sensorNack    => controls(i)(12),                   -- [in]
               sensorValue   => controls(i)(31 downto 16),         -- [in]
               modelStatus   => status(i),                         -- [out]
               analogMonitor => measurements(64*i+40 to 64*i+63),  -- [out]
               tesBiasP      => localTesBiasP,                     -- [out]
               tesBiasN      => localTesBiasN,                     -- [out]
               saBiasOutP    => localSaBiasOutP,                   -- [out]
               saBiasOutN    => localSaBiasOutN,                   -- [out]
               saBiasInP     => localSaBiasInP,                    -- [in]
               saBiasInN     => localSaBiasInN,                    -- [in]
               saFbP         => localSaFbP,                        -- [out]
               saFbN         => localSaFbN,                        -- [out]
               sq1BiasP      => localSq1BiasP,                     -- [out]
               sq1BiasN      => localSq1BiasN,                     -- [out]
               sq1FbP        => localSq1FbP,                       -- [out]
               sq1FbN        => localSq1FbN,                       -- [out]

               -- Incoming connections from last in loop
               rj45TimingRxClkP  => rj45TimingClkP(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxClkN  => rj45TimingClkN(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxDataP => rj45TimingDataP(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               rj45TimingRxDataN => rj45TimingDataN(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               -- PGP ring: RX from the previous node, TX to this node's slot. The
               -- lanes stay wired in both modes; in bypass mode the GTX endpoint is
               -- not generated, so the TX outputs hold their port defaults.
               rj45TimingRxMgtP => rj45TimingMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45TimingRxMgtN => rj45TimingMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45PgpRxMgtP    => rj45PgpMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               rj45PgpRxMgtN    => rj45PgpMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               -- Outgoing connections
               rj45TimingTxClkP  => rj45TimingClkP(i),   -- [out]
               rj45TimingTxClkN  => rj45TimingClkN(i),   -- [out]
               rj45TimingTxDataP => rj45TimingDataP(i),  -- [out]
               rj45TimingTxDataN => rj45TimingDataN(i),  -- [out]
               rj45TimingTxMgtP  => rj45TimingMgtP(i),   -- [out]
               rj45TimingTxMgtN  => rj45TimingMgtN(i),   -- [out]
               rj45PgpTxMgtP     => rj45PgpMgtP(i),      -- [out]
               rj45PgpTxMgtN     => rj45PgpMgtN(i));     -- [out]
      end generate;

      WAFER_CONNECTION : if LOCAL_LOAD_C /= "LOAD_BOARD" generate
         GEN_CHANNELS : for channel in 0 to 7 generate
            constant WARM_COLUMN_C : natural := i*8 + channel;
         begin
            columnDrive(WARM_COLUMN_C).tesBias.p     <= localTesBiasP(channel);
            columnDrive(WARM_COLUMN_C).tesBias.n     <= localTesBiasN(channel);
            columnDrive(WARM_COLUMN_C).ssaBias.p     <= localSaBiasOutP(channel);
            columnDrive(WARM_COLUMN_C).ssaBias.n     <= localSaBiasOutN(channel);
            columnDrive(WARM_COLUMN_C).ssaFeedback.p <= localSaFbP(channel);
            columnDrive(WARM_COLUMN_C).ssaFeedback.n <= localSaFbN(channel);
            columnDrive(WARM_COLUMN_C).sq1Bias.p     <= localSq1BiasP(channel);
            columnDrive(WARM_COLUMN_C).sq1Bias.n     <= localSq1BiasN(channel);
            columnDrive(WARM_COLUMN_C).sq1Feedback.p <= localSq1FbP(channel);
            columnDrive(WARM_COLUMN_C).sq1Feedback.n <= localSq1FbN(channel);
            localSaBiasInP(channel)                  <=
                                       columnSense(WARM_COLUMN_C).saSenseVoltage.p;
            localSaBiasInN(channel) <=
                                       columnSense(WARM_COLUMN_C).saSenseVoltage.n;
         end generate GEN_CHANNELS;
      end generate WAFER_CONNECTION;

      LOAD_BOARD_CONNECTION : if LOCAL_LOAD_C = "LOAD_BOARD" generate
         U_ColumnLoadBoard : entity warm_tdm.ColumnLoadBoard
            port map (
               tesBiasP   => localTesBiasP,    -- [in]
               tesBiasN   => localTesBiasN,    -- [in]
               saBiasOutP => localSaBiasOutP,  -- [in]
               saBiasOutN => localSaBiasOutN,  -- [in]
               saBiasInP  => localSaBiasInP,   -- [out]
               saBiasInN  => localSaBiasInN,   -- [out]
               saFbP      => localSaFbP,       -- [in]
               saFbN      => localSaFbN,       -- [in]
               sq1BiasP   => localSq1BiasP,    -- [in]
               sq1BiasN   => localSq1BiasN,    -- [in]
               sq1FbP     => localSq1FbP,      -- [in]
               sq1FbN     => localSq1FbN);     -- [in]
      end generate LOAD_BOARD_CONNECTION;

   end generate GEN_COL_BOARDS;

   GEN_ROW_BOARDS : for i in COLUMN_BOARDS_C to GROUP_SIZE_C-1 generate
      constant ROW_BOARD_C : natural := i-COLUMN_BOARDS_C;
      signal   localRsP    : CurrentArray(31 downto 0);
      signal   localRsN    : CurrentArray(31 downto 0);
   begin
      OBSERVE : for line in 0 to 31 generate
         measurements(64*i+line) <= modelSample(localRsP(line).voltage, localRsN(line).voltage);
      end generate;
      GEN_REV1 : if not BICEP_C generate
         status(i) <= (others => '0');

         U_Rev1RowBoardSim : entity warm_tdm.Rev1RowBoardSim
            generic map (
               ROW_ADDR_BITS_G         => ROW_ADDR_BITS_C,
               TPD_G                   => TPD_C,
               RING_ADDR_0_G           => (i = 0),
               ETH_10G_G               => ETH_10G_C,
               SIM_PGP_PORT_NUM_G      => PGP_PORTS_C(i),
               SIM_ETH_SRP_PORT_NUM_G  => SRPBASE_PORTS_C(i),
               SIM_ETH_DATA_PORT_NUM_G => DATABASE_PORTS_C(i),
               NUM_WAFERS_G            => NUM_DETECTORS_C,
               NUM_ROW_SELECTS_G       => NUM_ROW_SELECTS_C,
               NUM_CHIP_SELECTS_G      => NUM_CHIP_SELECTS_C)
            port map (
               rsP => localRsP,  -- [out]
               rsN => localRsN,  -- [out]

               rj45TimingRxClkP  => rj45TimingClkP(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxClkN  => rj45TimingClkN(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxDataP => rj45TimingDataP(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               rj45TimingRxDataN => rj45TimingDataN(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               -- PGP ring: RX from the previous node, TX to this node's slot. The
               -- lanes stay wired in both modes; in bypass mode the GTX endpoint is
               -- not generated, so the TX outputs hold their port defaults.
               rj45TimingRxMgtP  => rj45TimingMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45TimingRxMgtN  => rj45TimingMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45PgpRxMgtP     => rj45PgpMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               rj45PgpRxMgtN     => rj45PgpMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               rj45TimingTxClkP  => rj45TimingClkP(i),                                    -- [out]
               rj45TimingTxClkN  => rj45TimingClkN(i),                                    -- [out]
               rj45TimingTxDataP => rj45TimingDataP(i),                                   -- [out]
               rj45TimingTxDataN => rj45TimingDataN(i),                                   -- [out]
               rj45TimingTxMgtP  => rj45TimingMgtP(i),                                    -- [out]
               rj45TimingTxMgtN  => rj45TimingMgtN(i),                                    -- [out]
               rj45PgpTxMgtP     => rj45PgpMgtP(i),                                       -- [out]
               rj45PgpTxMgtN     => rj45PgpMgtN(i));                                      -- [out]
      end generate;
      GEN_BICEP : if BICEP_C generate
         U_BicepRowBoardSim : entity warm_tdm.BicepRowBoardSim
            generic map (
               ROW_ADDR_BITS_G         => ROW_ADDR_BITS_C,
               TPD_G                   => TPD_C,
               SIM_PGP_PORT_NUM_G      => PGP_PORTS_C(i),
               SIM_ETH_SRP_PORT_NUM_G  => SRPBASE_PORTS_C(i),
               SIM_ETH_DATA_PORT_NUM_G => DATABASE_PORTS_C(i))
            port map (
               railFault     => controls(i)(10 downto 0),   -- [in]
               timingDisable => controls(i)(11),            -- [in]
               pgpDisable    => controls(i)(13),            -- [in]
               sensorNack    => controls(i)(12),            -- [in]
               sensorValue   => controls(i)(31 downto 16),  -- [in]
               modelStatus   => status(i),                  -- [out]
               rsP           => localRsP,                   -- [out]
               rsN           => localRsN,                   -- [out]

               rj45TimingRxClkP  => rj45TimingClkP(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxClkN  => rj45TimingClkN(ite(i = 0, GROUP_SIZE_C-1, i-1)),   -- [in]
               rj45TimingRxDataP => rj45TimingDataP(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               rj45TimingRxDataN => rj45TimingDataN(ite(i = 0, GROUP_SIZE_C-1, i-1)),  -- [in]
               -- PGP ring: RX from the previous node, TX to this node's slot. The
               -- lanes stay wired in both modes; in bypass mode the GTX endpoint is
               -- not generated, so the TX outputs hold their port defaults.
               rj45TimingRxMgtP  => rj45TimingMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45TimingRxMgtN  => rj45TimingMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),  -- [in]
               rj45PgpRxMgtP     => rj45PgpMgtP((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               rj45PgpRxMgtN     => rj45PgpMgtN((i+GROUP_SIZE_C-1) mod GROUP_SIZE_C),     -- [in]
               rj45TimingTxClkP  => rj45TimingClkP(i),                                    -- [out]
               rj45TimingTxClkN  => rj45TimingClkN(i),                                    -- [out]
               rj45TimingTxDataP => rj45TimingDataP(i),                                   -- [out]
               rj45TimingTxDataN => rj45TimingDataN(i),                                   -- [out]
               rj45TimingTxMgtP  => rj45TimingMgtP(i),                                    -- [out]
               rj45TimingTxMgtN  => rj45TimingMgtN(i),                                    -- [out]
               rj45PgpTxMgtP     => rj45PgpMgtP(i),                                       -- [out]
               rj45PgpTxMgtN     => rj45PgpMgtN(i));                                      -- [out]
      end generate;

      WAFER_CONNECTION : if LOCAL_LOAD_C /= "LOAD_BOARD" generate
         GEN_LINES : for line in 0 to 31 generate
            constant WARM_LINE_C : natural := ROW_BOARD_C*32 + line;
         begin
            rowSelectDrive(WARM_LINE_C).p <= localRsP(line);
            rowSelectDrive(WARM_LINE_C).n <= localRsN(line);
         end generate GEN_LINES;
      end generate WAFER_CONNECTION;

      LOAD_BOARD_CONNECTION : if LOCAL_LOAD_C = "LOAD_BOARD" generate
         U_RowLoadBoard : entity warm_tdm.RowLoadBoard
            port map (
               rsP => localRsP,   -- [in]
               rsN => localRsN);  -- [in]
      end generate LOAD_BOARD_CONNECTION;

   end generate GEN_ROW_BOARDS;

   WAFER_GEN : if (LOCAL_LOAD_C /= "LOAD_BOARD") generate
      U_GroupDetectorHarness : entity warm_tdm.GroupDetectorHarnessSim
         generic map (
            NUM_WARM_COLUMNS_G     => NUM_WARM_COLUMNS_C,
            NUM_WARM_ROW_LINES_G   => NUM_WARM_ROW_LINES_C,
            NUM_DETECTORS_G        => NUM_DETECTORS_C,
            COLUMNS_PER_DETECTOR_G => COLUMNS_PER_DETECTOR_C,
            NUM_BANKS_G            => WAFER_PROFILE_C.topology.numBanks,
            ROWS_PER_BANK_G        => WAFER_PROFILE_C.topology.rowsPerBank,
            TWO_LEVEL_G            => WAFER_PROFILE_C.topology.twoLevel,
            WARM_DETECTOR_MAP_G    => WARM_DETECTOR_MAP_C,
            WARM_COLUMN_MAP_G      => WARM_COLUMN_MAP_C,
            RS_LINE_MAP_G          => RS_LINE_MAP_C,
            CS_LINE_MAP_G          => CS_LINE_MAP_C,
            SSA_PARAMS_G           => WAFER_PROFILE_C.ssa,
            SQ1_PARAMS_G           => WAFER_PROFILE_C.sq1,
            ROW_FAS_PARAMS_G       => WAFER_PROFILE_C.rowFas,
            CHIP_FAS_PARAMS_G      => WAFER_PROFILE_C.chipFas,
            COLUMN_PARAMS_G        => WAFER_PROFILE_C.muxColumn,
            TES_CURRENT_SCALE_G    => TES_CURRENT_SCALE_C,
            VARIATION_SEED_G       => LOCAL_VARIATION_SEED_C)
         port map (
            columnDrive    => columnDrive,      -- [in]
            columnSense    => columnSense,      -- [out]
            rowSelectDrive => rowSelectDrive);  -- [in]
   end generate WAFER_GEN;

end architecture rtl;
