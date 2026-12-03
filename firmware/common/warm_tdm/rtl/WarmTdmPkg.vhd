-------------------------------------------------------------------------------
-- Title      : Warm TDM Support package
-------------------------------------------------------------------------------
-- Company    : SLAC National Accelerator Laboratory
-- Platform   :
-- Standard   : VHDL'93/02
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
use ieee.numeric_std.all;


library surf;
use surf.StdRtlPkg.all;
use surf.AxiStreamPkg.all;
use surf.SsiPkg.all;


library warm_tdm;

package WarmTdmPkg is

   -- Board identity is independent of role, FPGA size, front end and Ethernet.
   -- Add a new literal only alongside its hardware support (including Rev2).
   type WarmTdmBoardType is (REV1_C, BICEP_C);

   -- Physical RS connector number -> carrier DAC channel. Carrier banks are
   -- SAFB=0..7, SQ1FB=8..15, SQ1BIAS=16..23, AUX=24..31.
   -- Keep this distinct from the detector's logical RowMap RAM.
   constant REV1_ROW_DAC_MAP_C : IntegerArray(0 to 31) := (
      0  => 31, 1  => 15, 2  => 23, 3  => 7,
      4  => 30, 5  => 14, 6  => 22, 7  => 6,
      8  => 29, 9  => 13, 10 => 21, 11 => 5,
      12 => 28, 13 => 12, 14 => 20, 15 => 4,
      16 => 27, 17 => 11, 18 => 19, 19 => 3,
      20 => 26, 21 => 10, 22 => 18, 23 => 2,
      24 => 25, 25 => 9, 26 => 17, 27 => 1,
      28 => 24, 29 => 8, 30 => 16, 31 => 0);
   constant BICEP_ROW_DAC_MAP_C : IntegerArray(0 to 31) := (
      0  => 7, 1  => 6, 2  => 5, 3  => 4,
      4  => 3, 5  => 2, 6  => 1, 7  => 0,
      8  => 15, 9  => 14, 10 => 13, 11 => 12,
      12 => 11, 13 => 10, 14 => 9, 15 => 8,
      16 => 23, 17 => 22, 18 => 21, 19 => 20,
      20 => 19, 21 => 18, 22 => 17, 23 => 16,
      24 => 31, 25 => 30, 26 => 29, 27 => 28,
      28 => 27, 29 => 26, 30 => 25, 31 => 24);

   function rowDacChannels(boardType : WarmTdmBoardType) return IntegerArray;

   -- Physical thermistor port index -> XADC VAUX channel. Named associations
   -- avoid reversing the physical order in descending VHDL arrays.
   constant REV1_LOC_XADC_C : IntegerArray(5 downto 0) := (
      0 => 9,
      1 => 10,
      2 => 1,
      3 => 11,
      4 => 0,
      5 => 3);
   constant REV1_FE_XADC_C : IntegerArray(1 downto 0) := (
      0 => 2,
      1 => 8);
   constant BICEP_LOC_XADC_C : IntegerArray(5 downto 0) := (
      0 => 0,
      1 => 8,
      2 => 1,
      3 => 9,
      4 => 2,
      5 => 10);
   constant BICEP_FE_XADC_C : IntegerArray(1 downto 0) := (
      0 => 3,
      1 => 11);

   function localXadcChannels(boardType : WarmTdmBoardType) return IntegerArray;
   function frontEndXadcChannels(boardType : WarmTdmBoardType) return IntegerArray;

   constant AXIL_CLK_FREQ_C : real := 125.0E6;

   constant APP_BASE_ADDR_C : slv(31 downto 0) := X"C0000000";

   constant DATA_AXIS_CONFIG_C : AxiStreamConfigType := ssiAxiStreamConfig(dataBytes => 8, tDestBits => 4, tUserBits => 2);

   -- Register requests and board startup status, all in the AXI clock domain.
   -- WarmTdmConfig stores requests; WarmTdmBoardStartup owns sequencing.
   type WarmTdmStartupRequestType is record
      analogPower : sl;
      dacEnable   : sl;
   end record;
   type WarmTdmStartupStatusType is record
      analogPower : sl;
      railGood    : slv(10 downto 0);
      initRequest : sl;
      ready       : sl;
      enabled     : sl;
      state       : slv(2 downto 0);
      fault       : slv(5 downto 0);
      clearEnable : sl; -- hardware clear of the software enable request
   end record;
   constant WARM_TDM_STARTUP_STATUS_INIT_C : WarmTdmStartupStatusType := (
      analogPower => '0',
      railGood    => (others => '0'),
      initRequest => '0',
      ready       => '0',
      enabled     => '0',
      state       => (others => '0'),
      fault       => (others => '0'),
      clearEnable => '1');

   -- Board-level configuration + identity bus produced by WarmTdmConfig and
   -- distributed through the core to the board top (where the pin-facing fields
   -- drive physical pins) and to DataPath / the frame builders (which use the
   -- identity fields for the self-describing header, see FrameHeaderPkg).
   --
   -- Field notes:
   --   boardId     PGP ring address (hardware-discovered; a status input fed into
   --               WarmTdmConfig). Frame-header boardId.
   --   groupId     software-assigned Group id (0 until the multi-Group model, #80).
   --               Frame-header groupId.
   --   adcFilterEn per-channel ADC FIR filter enable (consumed by DataPath).
   --   ledEn/anaPwrEn/ampPdB  board-pin config (broken out at the board top).
   --   asicReset   ASIC reset *logic level* (the physical pin is open-drain: the
   --               board top drives '0'/'Z' from this, keeping tristate at the pad).
   -- All fields are in the config (axilClk) domain; cross-domain consumers (e.g.
   -- DataPath's builders on timingRxClk125) synchronize as needed.
   type WarmTdmConfigType is record
      boardId     : slv(2 downto 0);
      groupId     : slv(7 downto 0);
      adcFilterEn : slv(7 downto 0);
      ledEn       : sl;
      anaPwrEn    : sl;
      ampPdB      : slv(7 downto 0);
      asicReset   : sl;
      dacInit     : sl; -- axilClk-domain initialization request
      dacEnable   : sl; -- axilClk-domain qualified output enable
   end record WarmTdmConfigType;

   constant WARM_TDM_CONFIG_INIT_C : WarmTdmConfigType := (
      boardId     => (others => '0'),
      groupId     => (others => '0'),
      adcFilterEn => (others => '0'),
      ledEn       => '1',
      anaPwrEn    => '1',
      ampPdB      => (others => '1'),
      asicReset   => '1',
      dacInit     => '1',
      dacEnable   => '1');

   function warmTdmConfigInit(boardType : WarmTdmBoardType) return WarmTdmConfigType;

   --constant SQ1FB_DATA_AXIS_CONFIG_C : AxiStreamConfigType := ssiAxiStreamConfig(dataBytes => 2, tDestBits => 8);

   -- Data from AdcDsp to filter and downsampler (signed integer, 32-bit).
   -- Keep the sign-extension byte through both FIFOs: BiquadFilter feeds
   -- tData(31:0) directly to the Int32-to-float core.
   constant PID_DATA_AXIS_CFG_C : AxiStreamConfigType := (
      TSTRB_EN_C    => true,
      TDATA_BYTES_C => 4,
      TDEST_BITS_C  => 8,
      TID_BITS_C    => 8,
      TKEEP_MODE_C  => TKEEP_NORMAL_C,
      TUSER_BITS_C  => 8,
      TUSER_MODE_C  => TUSER_NORMAL_C);

   -- Data from AdcDspFp to filter (IEEE 754 float32, 32-bit)
   constant PID_DATA_FP_AXIS_CFG_C : AxiStreamConfigType := (
      TSTRB_EN_C    => true,
      TDATA_BYTES_C => 4,
      TDEST_BITS_C  => 8,
      TID_BITS_C    => 8,
      TKEEP_MODE_C  => TKEEP_NORMAL_C,
      TUSER_BITS_C  => 8,
      TUSER_MODE_C  => TUSER_NORMAL_C);

   constant DOWNSAMPLE_DATA_AXIS_CFG_C : AxiStreamConfigType := (
      TSTRB_EN_C => true,
      TDATA_BYTES_C => 8,
      TDEST_BITS_C => 8,
      TID_BITS_C => 8,
      TKEEP_MODE_C => TKEEP_NORMAL_C,
      TUSER_BITS_C => 8,
      TUSER_MODE_C => TUSER_NORMAL_C);

   type AdcAccumResultType is record
      accumError      : signed(31 downto 0);
      numSamples      : unsigned(7 downto 0);
      logicalRow        : slv(7 downto 0);
      sq1FbDac        : slv(13 downto 0);
      seqStart        : sl;
      daqReadoutStart : sl;
   end record AdcAccumResultType;

   constant ADC_ACCUM_RESULT_INIT_C : AdcAccumResultType := (
      accumError      => (others => '0'),
      numSamples      => (others => '0'),
      logicalRow        => (others => '0'),
      sq1FbDac        => (others => '0'),
      seqStart        => '0',
      daqReadoutStart => '0');

end package;

package body WarmTdmPkg is
   function rowDacChannels(boardType : WarmTdmBoardType) return IntegerArray is
   begin
      case boardType is
         when REV1_C =>
            return REV1_ROW_DAC_MAP_C;
         when BICEP_C =>
            return BICEP_ROW_DAC_MAP_C;
      end case;
   end function;

   function localXadcChannels(boardType : WarmTdmBoardType) return IntegerArray is
   begin
      case boardType is
         when REV1_C  => return REV1_LOC_XADC_C;
         when BICEP_C => return BICEP_LOC_XADC_C;
      end case;
   end function;

   function frontEndXadcChannels(boardType : WarmTdmBoardType) return IntegerArray is
   begin
      case boardType is
         when REV1_C  => return REV1_FE_XADC_C;
         when BICEP_C => return BICEP_FE_XADC_C;
      end case;
   end function;

   function warmTdmConfigInit(boardType : WarmTdmBoardType) return WarmTdmConfigType is
      variable ret : WarmTdmConfigType := WARM_TDM_CONFIG_INIT_C;
   begin
      if boardType = BICEP_C then
         ret.dacInit := '0';
         ret.dacEnable := '0';
         ret.anaPwrEn := '0';
         ret.ampPdB := (others => '0');
      end if;
      return ret;
   end function;
end package body WarmTdmPkg;
