# BICEP schematic support analysis

Analysis date: 2026-10-23. BICEP denotes the new FPGA carrier and its row and
column front ends. The carrier remains Kintex-7 based, with an AD9681 ADC and
16 dual AD9767 fast DACs. Existing timing, transport and DSP are useful starting
points, but this is **not a pinout-only port**: power-sync behavior, monitoring,
row ordering, slow-DAC allocation and analog conversions need board-specific
support.

This is a firmware/software intake and focused schematic comparison, not full
electrical signoff. Findings describe the supplied drawings and current source,
not measurements of assembled hardware. The active handoff is
[BICEP support](../plans/bicep-support/README.md).

**Later assembly evidence (2026-12-03):** the
[C00 loading corrections and circuit rework](bicep-fpga-loading.md) transcribe a
2026-11-03 board-tracking update. It distinguishes wrong-BOM corrections from
startup fixes, including replacement of digital-regulator U30A/B/C AND gates
with XOR gates, enable rewiring and a PWR_SYNC_A pulldown. Consequently BCP-01's
AND-gate static-level analysis below describes the original drawing, not the
reworked digital supply path. The user confirms the enable rewiring and
PWR_SYNC_A LOW for free-running digital supplies, with oscillation intended
for synchronization. Synchronized operation remains untested pending firmware;
see that record for the confirmed loading and remaining evidence limits.

## Evidence and revision boundary

Repository baseline: `channelization`, commit
`8bcec1b1b7b9cad5eb95d6b292751fb54b270187`; SURF
`49c1168c6cc5c9d5698c90f005ed0278dbc78743`; ruckus
`d9b775a8f0538fedb8134e809a976e5287c2cbb7`.

Page references below are **one-based PDF pages**, not printed sheet numbers.
The exports expand repeated hierarchical sheets and have inconsistent printed
sheet totals. Source PDFs remain outside this repository.

**Export limitation and older corroborating evidence (2026-10-23):** the user
confirmed that the repeated regulator divider values in FPGA are a generated-
schematic issue. A subsequently supplied export, FPGA-JUN, shows distinct
instance values and DNL selections, but its printed date is June 2, 2026 versus
October 23, 2026 for FPGA. Both carry drawing revision 00. FPGA-JUN also differs
in FPGA, temperature-monitor and regulator part choices and several control
connections. Use it as historical corroboration, not as a replacement for the
current design. A current export with correct instance/variant rendering remains
needed. Current fitted values and population-dependent findings remain
provisional; independently traced circuit behavior and the user-confirmed
timing-clock inversion remain applicable.

| Alias | Source | Pages | Drawing and revision |
| --- | --- | ---: | --- |
| FPGA | `~/Downloads/BICEP_FPGA_BOARD.pdf` | 64 | SD-261-704-03, rev 00 |
| FPGA-JUN | `~/Library/CloudStorage/OneDrive-SLACNationalAcceleratorLaboratory/Altium/PDF/BICEP FPGA Board C00.PDF` | 64 | SD-261-704-03, rev 00; printed export 2026-06-02 |
| ROW | `~/Downloads/BICEP_ROW_FEB.pdf` | 81 | SD-261-704-04, rev 00 |
| COL | `~/Downloads/BICEP_COL_FEB.pdf` | 112 | SD-261-704-05, rev 00 |
| OLD | `~/nss2026/submissions/tdm-squid-readout/TDM_FPGA_BOARD.pdf` | 70 | SD-261-702-00, rev 01 |

SHA-256, for matching later exports:

```text
FPGA 3e2607157eef1e2a34d2ebe3887882f94e98baa08773f8d39b1fdd84c2e67582
FPGA-JUN 1575a7a2beb95ed9ac1c8c7b6403972ffbe8e41aaaaa7666af24455f90ec0e97
ROW  841592d5c82ed73e00cd01bb154e30b4512df2f6a82daf7dbe8404961846c2d9
COL  a993b935c2307845156c612941093ae2822dea439b018acd485acb39ac67452e
OLD  ee3f4a85ed8276a3e3018f9eb7db426522748aa8d21bed818e519e8089b4f31a
```

Existing `topic_brief.md`, `firmware_reference_notes.md` and relevant portions
of `HANDOFF.md` in the NSS directory were also read. They establish the common
carrier architecture, eight columns/32 row drives and detector topology context;
they do not resolve BICEP component population. The topic brief's regulator
daughter-board description applies to the earlier carrier; FPGA pp10-24 show
the new regulator circuits. Historical target names in those notes are not the
current target catalog.

The firmware reference notes describe a dual-BA4 example with three column
assemblies, one row assembly and **120 logical slots**. That remains a deployment
example, not a requirement inferred from the BICEP board name. If selected, it
requires at least seven row-address bits; copying a current six-bit column target
would be insufficient. Board support and detector RowMap selection are separate.

### June export comparison

FPGA-JUN is a BICEP design: its title block and project name identify BICEP,
and its PAC1954 monitors, new ADC-control pins and inverted timing RX clock
match the BICEP architecture. Its PDF metadata creation date is June 1, 2026;
the printed export footer is June 2. Neither establishes the assembled revision.

| Evidence | FPGA-JUN (June export) | FPGA (October export) |
| --- | --- | --- |
| FPGA labels | XC7K160T-2FFG676C | XC7K325T-2FFG676I |
| Temperature monitor U7, p8 | SA56004EDP,118 | TMP451 |
| Positive converters, pp13-18 | TPS62912RPUR | TPS62913RPUR |
| S-CONF R201A-F | 27.4k, with TODO to use 52.3k | 52.3k |
| Analog-enable alternatives, p10 | R119 fitted; R120/R121 DNL | DNL selection not rendered |
| LTC4151 address straps, pp11-12 | A grounded; B DNL/open | Both rendered grounded |
| Timing RX clock | P=AB4/native N, N=AA4/native P (p43) | Same inversion (p44) |

Page ordering changes: FPGA-JUN ADC/AD9681/FEB connector/HR IO/HP IO are
pp26/39/40/42/43, versus FPGA pp25/40/41/43/44. Always retain the source alias
with page references; equal page counts do not imply equal page contents.
Do not combine the June population and October wiring into an assumed as-built
configuration. The row and column FEB PDFs have not been replaced by this file.

## Carrier reuse and hardware changes

FPGA pp2/8/43/44 identify `XC7K325T-2FFG676I`. Existing 325T targets already use
the matching family, package and speed grade. OLD p49 specifies a 160T, but this
does not require a new FPGA-family abstraction.

- AD9681 acquisition and 16 dual AD9767 DACs remain (FPGA pp40/45-64).
- Reference clock 0 remains 250 MHz at H6/H5. BICEP reference clock 1 is
  **156.25 MHz** at K6/K5 (FPGA p2); OLD p2 specifies 125 MHz. Use a 6.4 ns
  constraint for BICEP, not the current row XDC's 8 ns.
- MGT timing-lane pins M2/M1 and N4/N3, PGP-lane pins P2/P1 and R4/R3,
  and SFP0 K2/K1 and L4/L3 match existing assignments. The active firmware's
  `pgp[0]` uses the schematic's MGT timing lane. Names alone are not routing proof.
- The ADC data, FCLK/DCLK and output-clock bank32 assignments match the checked
  current XDC. Preserve the schematic channel/lane to RTL lane/channel transpose.
- OLD p1 and FPGA p1 both cross the local `SQ1_BIAS_DAC` and `SA_FB_DAC`
  harness names. This is inherited, documented by existing XDC comments, and
  must be followed when assigning functional ports.
- Boot flash is MT25QL256 and local EEPROM is 24LC64FT (FPGA p8). Retain these
  as separate device identities; validate the existing N25Q-compatible boot
  controller and 256-Mbit SPI image recipe against the actual flash before
  programming. The current EEPROM RTL mapping is commented out.

## BCP-01 Power-sync behavior must change before a BICEP build is used

**Confirmed RTL/circuit mismatch; high-confidence startup risk.** FPGA p10
routes `PWR_SYNC_A` through U10 to the digital regulator SYNC inputs. On p13,
U30A ANDs ENABLE and SYNC into TPS62913 U29A's **EN/SYNC** input; repeated
instances pp14-18 use the same structure. Holding SYNC low disables this path.

The legacy `TimingTx.vhd` profile initializes A/B low and explicitly converts A's HIGH
selection to low. `_TimingTx.py:AnaPowerOn` also sets B low. With the shown
BICEP routing and population, a pin-corrected build retaining those defaults
can disable the FPGA's own digital supply chain, and analog enable alone will
not make the B-group regulators run. Software issued after boot cannot repair
a default that removes power during configuration/startup.

Use a BICEP-specific reset/startup policy with a defined free-running enable
state before clocks and software are available. Separate regulator enable
semantics from timing sequence synchronization. Preserve existing-board behavior.
The p10 note says R180/R181/R182 are DNL in release loading and regulators can
free-run during bootstrap; this does not make the existing driven-low runtime
state compatible.

R201A-F are shown as 52.3k, which would select 1 MHz operation with a 0.9-1.2 MHz
external sync range. These instance values need rechecking in the corrected
export. The legacy timing divider starts near 2 MHz. The BICEP frequency
policy below covers the shown regulator types and retains the row-sequence
`pwrSync` contract. TPS62913 EN/SYNC behavior and S-CONF values are specified in
[TI TPS6291x, sections 7.3.1-7.3.2](https://www.ti.com/lit/ds/symlink/tps62913.pdf).

FPGA-JUN pp13-18 retain the ENABLE/SYNC AND gate into EN/SYNC, corroborating
the static-low incompatibility. Its R201A-F=27.4k selects 2.2 MHz operation and
1.9-2.42 MHz synchronization; the red note calls for 52.3k/1 MHz, as subsequently
shown in FPGA. This is a revision-dependent frequency choice. FPGA-JUN p10 also
uses rail-good chaining for digital enables and omits the later R258/R259
`DIG_PWR_EN` selection, so its complete startup sequence must not be substituted
for the October circuit. Mode values: [TI TPS6291x, Table 7-1](https://www.ti.com/lit/ds/symlink/tps62913.pdf).

### BICEP OSC frequency decision

The October FPGA export pp13–18 shows R201A–F=52.3k. TPS62913 Table 7-1
specifies 1 MHz internal switching and 0.9–1.2 MHz external synchronization
for that S-CONF value. HIGH selects internal switching; LOW for at least 10 µs
shuts the regulator down. See [TI TPS6291x, sections 7.3.1–7.3.3](https://www.ti.com/lit/ds/symlink/tps62913.pdf).

FPGA p23 shows LTM8003 RT resistor R240=40.2k, corresponding to 1 MHz in
Table 2. Its synchronization range is 200 kHz–3 MHz, but the RT setting must
not exceed the lowest applied synchronization frequency. It requires 20–80%
duty cycle. HIGH selects spread-spectrum switching; LOW selects Burst Mode,
not shutdown. See [ADI LTM8003, Table 2 and Synchronization](https://www.analog.com/media/en/technical-documentation/data-sheets/ltm8003.pdf).

The common nominal band is therefore **1.0–1.2 MHz**. At TimingTx's fixed
125 MHz word clock, `f = 125e6 / (2 * D)` gives integer half-period dividers
**53–62**, or 1.179245–1.008065 MHz at 50% duty. The BICEP default **D=57**
gives **1.096491 MHz**, with 456 ns half-cycles. This choice uses the timing
clock, not the configurable AXI clock frequency. The legacy divider is unchanged.

The initial `bicep-support` implementation accepted HIGH/OSC on all groups.
That static-A policy was superseded by the
[confirmed digital XOR rework](bicep-fpga-loading.md#confirmed-loading-and-startup-mechanism):
the current profile accepts A LOW/OSC and B/C HIGH/OSC. Mode changes apply at
half-period boundaries; divider changes/resets require A LOW, B/C HIGH and
`PwrSyncIdle=1`. Clock-manager reset restores those static levels asynchronously.
The divider band below still depends on the fitted regulator settings.
These settings target October's shown values, not June's 27.4k/2.2 MHz variant;
component population and physical waveform acceptance remain hardware checks.

## BCP-02 Regulator export correction and enable-strapping review

**Confirmed schematic-export issue; current per-instance values still pending.**
FPGA p10 assigns the six TPS62913 instances to 1.0, 1.8, 3.3, 3.5, 2.0 and 5.3 V.
However pp13-18 all label R200A-F=7.5k and R202A-F=4.99k. The feedback formula
gives `0.8 * (1 + 7.5/4.99) = 2.002 V` for those displayed values. The user
confirmed that the repetition is an export issue and will regenerate the
schematic with all sheets and instance variants. Withdraw the earlier inference
of an actual power-rail divider error: the displayed pair is not reliable
evidence for every instance. Reconcile the replacement against the distinct
values in the embedded resistor-selection table. Formula source:
[TI TPS6291x, section 8.2.2.2.6](https://www.ti.com/lit/ds/symlink/tps62913.pdf).

FPGA-JUN pp13-18 now supply historical instance-specific evidence. R202A-F
remain 4.99k; the displayed R200 values are:

| Instance/page | Hierarchy output on p10 | R200 | Calculated nominal output |
| --- | --- | ---: | ---: |
| A/p13 | P1.0VD | 1.24k | 0.999 V |
| B/p14 | P1.8VD | 6.2k | 1.794 V |
| C/p15 | P3.3VD | 6.2k | 1.794 V |
| D/p16 | P3.5VA | 16.9k | 3.509 V |
| E/p17 | P2.0VA | 7.5k | 2.002 V |
| F/p18 | P5.3VA | 28k | 5.289 V |

This corroborates the export explanation and restores a nominal 1 V value for
instance A in June. It does not establish all current values: June instance C
still conflicts with its P3.3VD output label (its sheet instance is also named
`C_VREG_1.8V`). Carry that discrepancy into the comparison with the corrected
current export, rather than declaring all divider values resolved or applying
this historical mismatch to current hardware.

**Enable-source population recheck; June analog selection is resolved.**
FPGA p10 shows R119/R120/R121 as zero-ohm links joining
FPGA_APWR_EN, P3.3VD_GOOD and AUX_3.3V to APWR_EN. R258/R259 similarly join
AUX_3.3V and TEMP_TRIP_L to DIG_PWR_EN. No selection is visible in that crop.
Loading all alternatives defeats independent control and can connect a driven
rail to an asserted-low output. Obtain the intended fitted/DNL selection and
hardware shutdown behavior. OLD p10 already had alternative analog-enable
links; their mere presence is not proof of a newly introduced assembly error.

FPGA-JUN p10 explicitly fits R119=0 and marks R120/R121 DNL, selecting FPGA
control without tying the other sources together. The analog-enable contention
concern is therefore absent in that historical population. Retain only a
current-population recheck for those links. The later digital-enable alternatives
R258/R259 are absent from FPGA-JUN and remain unresolved for FPGA.

**2026-12-03 loading clarification:** the user confirms R258 fitted and R259
absent, selecting AUX_3.3V for DIG_PWR_EN. The permanent R200C rework is two
parallel 31.6k resistors (15.8k); with R202C=4.99k this gives a nominal 3.333 V.
The intended 15.6k design value gives 3.301 V and matches the October p15
selection table, despite its incorrect 7.5k component annotation and p10's stale
`C_VREG_1.8V` name. These resolve the intended digital-enable selection and the
R200C value question, while board-by-board coverage and measured rail values
remain separate. The user also confirms AUX_3.3V precedes FPGA VCCO, allowing
unpowered FPGA pins to load pulled-up control signals toward ground. See the
[loading record](bicep-fpga-loading.md#confirmed-loading-and-startup-mechanism)
for the resulting startup dependencies, rework and remaining details. The
preceding discussion retains the original intake evidence.

The same follow-up records the user's historical measurements of approximately
0.6 V on an FPGA-connected PGOOD net and 1.4 V on the intended 1.2 V MGT output.
Unpowered I/O protection clamping is the working PGOOD diagnosis; 270 uA is a
pullup-current estimate, not a measured clamp current. R232A=8.06k programs a
nominal 1.209 V, supporting the intended correction, but original fitted value
and post-change output remain unrecorded. A separate drawing/datasheet mismatch
is now identified: U33A is fed from P1.8VD while TPS7A96 specifies a 1.9 V
minimum input. See the [MGT LDO analysis](bicep-fpga-loading.md#mgt-ldo-output-setting-and-the-reported-14-v-observation)
for evidence and limits; the resistor change does not close that input-range
finding.

**Monitoring-scale inconsistency.** FPGA pp13-18 label every R197 shunt 25mOhm,
while the p10 table specifies 10mOhm for 1.0 V and 50mOhm for 1.8/2.0 V.
Recheck this instance-dependent discrepancy in the corrected export before
choosing software scales. The negative-converter monitor senses
its **12 V input path**, not the negative output rail (FPGA p23 R237=50mOhm).
FPGA-JUN also shows 25mOhm for all six R197 instances while retaining the differing
rail-current table. It does not resolve the current calibration choices.

**C00 follow-up (2026-12-15).** The A.3 column BOM supplies the software
defaults of 25 mΩ for R197A–F and R187 and 50 mΩ for R237. The installed
values still need independent confirmation. See the [power distribution
study](bicep-c00-power/README.md) for the 12 V balance, measured sense
voltages, layout model and differential probe points.

## BCP-03 Monitoring requires new devices and explicit power-good status

FPGA p8/p10 add two PAC1954 four-channel monitors on PWR_SCL/SDA: U26 at 0x10
and U28 at 0x11, consistent with shown 0/499-ohm address selection. U26 monitors
1.0VD, 1.8VD, 3.3VD and AUX_3.3V; U28 monitors 3.5VA, 2.0VA, 5.3VA and the
negative converter's input path. Current `WarmTdmCommon` only maps two LTC4151s
on that bus. Add suitable register/command transport and drivers, rather than
treating PAC1954 as another fixed 8-bit LTC4151 register bank. Its measurements
are latched by REFRESH, with a specified settling interval before readback;
polling must account for that.
[Microchip PAC1951/2/3/4, sections 5.2 and 6](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/PAC1951-2-3-4-Single-Multi-Channel-Power-Monitor-with-Accumulator-32V-Full-Scale-Range-DS20006539.pdf).

U7 changes from SA56004 (OLD p8) to TMP451 at the same 0x4C local-bus address
(FPGA p8). The existing byte transport is a candidate for reuse, but the
`Sa56004x` device and hardcoded `BoardTemp` links need an explicit replacement.
TMP451 has fractional local/remote results, range configuration, separate
read/write pointers for some controls and THERM/ALERT behavior. Implement those
against [TI TMP451, sections 7.5-7.6](https://www.ti.com/lit/ds/symlink/tmp451.pdf),
not a class rename.

FPGA-JUN p8 still shows SA56004. The TMP451 requirement follows the October
source; the older export must not silently revert device selection.

FPGA p8 routes 11 rail-good inputs to bank14. Expose synchronized physical status
and distinguish it from `WarmTdmConfig.AnaPwrStatus`, which currently reports the
internal enable state, not measured rail-good. Startup zeroing/calibration should
wait for the relevant rails and device readiness. Preserve the hardware thermal
shutdown path independently of host polling once strap population is resolved.

## BCP-04 Input power monitor addressing needs current population confirmation

**Historical population resolves the apparent collision; current straps still
need confirmation.** FPGA p8's
address table lists both U19A and U19B at 0x6F. Pages11/12 show both address pins
grounded through R138A/B and R139A/B, with no DNL indication visible. Both
instances share PWR_SCL/SDA on p10. The LTC4151 addressing table maps grounded
ADR1/ADR0 to 7-bit 0x6F. They cannot provide separately addressed analog and
digital readings in that configuration.

FPGA-JUN p11 fits R138A/R139A=0, but p12 marks R138B/R139B DNL, leaving both
U19B address inputs open. That gives U19A=0x6F and U19B=0x6A (7-bit), so this
export does not have the collision. The RTL maps addresses to offsets. The
original software assigned rail names using the Rev1 wiring. Source:
[ADI LTC4151, Table 1](https://www.analog.com/media/en/technical-documentation/data-sheets/4151ff.pdf).
The 20mOhm input shunts themselves match the existing driver assumption.

**C00 clarification (2026-12-15).** The FPGA p10 hierarchy places U19B in
`U_POWER_INPUT_DIG` (J8 pin 2) and the other instance, U19A, on 12VA
(J8 pin 1). BOM item 70 fits R138A/R139A. The [loading corrections](bicep-fpga-loading.md)
omit R138B/R139B. This gives analog at 0x6F and digital at 0x6A on C00.
See the [software guide](../../software/SOFTWARE_GUIDE.md#bicep-monitoring)
for interpreting earlier BICEP logs.

## BCP-05 Confirmed timing receive clock inversion requires RTL compensation

OLD p49 and current XDC use RX clock P=AA3/native P and N=AA2/native N.
FPGA p44 instead labels P=AB4/**native N** and N=AA4/**native P**. RX data W1/Y1,
TX clock U7/V6 and TX data V4/W4 are unchanged.

**User-confirmed hardware condition (2026-10-23):** the timing RX clock inversion
is unintended, and RTL must compensate for it. This requirement is independent
of the pending schematic export correction.
FPGA-JUN p43 also shows the same AB4/AA4 inversion.

`TimingRx` now selects 180-degree PLL output phases for BICEP while preserving
the existing-board settings. The buffer inputs
retain native P/N pin assignments. Validate the resulting receive sampling phase
with vendor-model simulation, Vivado pin/clock DRC and routed timing analysis;
the [firmware guide](../../firmware/FIRMWARE_GUIDE.md#bicep-timing-rx-clock-polarity)
describes the implementation. Remaining qualification belongs to
[#111](https://github.com/slaclab/warm-tdm/issues/111).

## BCP-06 Board pinout and XADC mapping

The development wrappers now have complete pin coverage in
[bicep-fpga-pins.csv](bicep-fpga-pins.csv), transcribed from FPGA pp2/8/43/44 and
checked against the rendered sheets. The `roles` column distinguishes common,
column-only and coordinator-only ports. It records schematic connectivity, not
fitted population or Vivado package/clock qualification. The differences below
remain a compact comparison with the old board.

The wrappers expose only active PGP lane 0 (the schematic MGT timing lane).
The unused MGT PGP lane, SFP1 serial lane, FEB spare pins, and row-unused ADC/FEB
digital interfaces have no top-level ports. Row ADC power-down is driven HIGH.
The ADC table uses RTL `[lane][channel]` versus schematic `[channel][lane]`;
all bank32 ADC pin assignments retain the existing physical connections.
Timing clock port names refer to native P/N, so `timingRxClkP` is AA4 (external
`TIMING_RX_CLK_N`) and `timingRxClkN` is AB4 (external `TIMING_RX_CLK_P`).
The BICEP tops now select dedicated receiver-PLL polarity compensation; see the
[clock convention](../../firmware/FIRMWARE_GUIDE.md#bicep-timing-rx-clock-polarity).
Routed timing and physical-board acceptance remain separate from this mapping.

| RTL signal | Current column XDC | BICEP FPGA p44 |
| --- | --- | --- |
| adcSclk | AF2 | AE6 |
| adcSdio | AE2 | AE5 |
| adcCsb | AE1 | AF3 |
| adcSync | AF3 | AE2 |
| adcPdwn | AE6 | AF2 |

HP bank supply is 1.8 V; HR banks12/13/15/16 are 3.3 V. Representative functional
fast-DAC pins, after applying the inherited harness-name crossing (FPGA pp1/43):

| Functional RTL bus endpoints | Current | BICEP |
| --- | --- | --- |
| saFbDb[0], [13] | AE26, U25 | U21, AA25 |
| sq1FbDb[0], [13] | U19, P26 | N16, N19 |
| sq1BiasDb[0], [13] | J18, D18 | E15, F20 |
| auxDb[0], [13] | No active column XDC entries | J8, F9 |
| xbarDataSel[0], [1] | U24, U22 | Y21, AD23 |
| xbarClkSel[0], [1] | U26, W25 | AD24, AB22 |
| xbarMgtSel[0], [1] | W20, V21 | AC22, AB21 |
| xbarTimingSel[0], [1] | U21, Y20 | AC21, AD21 |

All DAC WRT/CLK/SEL/RESET pins need the same complete treatment. New local SLEEP
nets are SQ1_BIAS_SLEEP=AE25, SA_FB_SLEEP=AE22, SQ1_FB_SLEEP=AF22,
AUX_SLEEP=Y20, with 10k pulldowns. Add deliberate reset/runtime handling; apply
the harness crossing to functional names. `ampPdB` already exists in RTL, but
needs BICEP assignments and a startup policy: channels0-7 are
AE21, AF24, AF25, AD26, AE26, AE23, AF23, AD25.

XADC channel changes require both VHDL `vAux` wiring/channel enables and Python
channel lists; renaming temperature variables alone is insufficient.

| BICEP physical label | P/N package pins | XADC auxiliary channel |
| --- | --- | ---: |
| Local thermistor0 | C16/B16 | 0 |
| Local thermistor1 | A18/A19 | 8 |
| Local thermistor2 | B17/A17 | 1 |
| Local thermistor3 | C19/B19 | 9 |
| Local thermistor4 | C17/C18 | 2 |
| Local thermistor5 | H16/G16 | 10 |
| FEB thermistor0 | G15/F15 | 3 |
| FEB thermistor1 | J15/J16 | 11 |

Additional checked BICEP pins (FPGA pp8/41/43):

| Interface | Pins in index order |
| --- | --- |
| Local I2C SCL/SDA; alert; analog enable | D21/C22; D26; E21 |
| Power I2C SCL/SDA | B20/A20 |
| SFP0 I2C; SFP1 I2C | E22/C21; B21/D23 |
| PWR_SYNC A/B/C | F23/G24/F24 |
| LEMO in0/1; out0/1 | G25/G26; F25/E26 |
| LED0-7 | J21,H22,J24,J25,L22,K22,K23,J23 |
| RJ45 RX green/yellow; TX green/yellow | F13/G12; F12/D14 |
| Slow DAC SCLK/MOSI/MISO | T25/T20/R20 |
| Slow DAC SYNC0/1; LDAC0/1; RESET0/1 | T22/T23; U20/T18; P16/N17 |
| TES SCLK/DIN/LDAC_L | D13/E13/A14 |
| TES CS0-7 | E12,C14,C13,B12,B11,B14,B10,A10 |
| TES_SWITCH0-7 | R17,N18,M19,U17,T17,R18,P18,U16 |
| FEB spare0/1 | A15/A13 |

## BCP-07 Row output mapping changes but capacity stays 32

ROW p81 maps outputs as follows; pp73/75/77/80 carry them through the board and
connectors. The FEB is analog-only: no local programmable DAC/ADC or physical
row/chip demultiplexer is shown. Spare paths are resistor-selected.

| Physical row-select label | Carrier analog input |
| --- | --- |
| RS0-7 | SAFB7-0 |
| RS8-15 | SQ1FB7-0 |
| RS16-23 | SQ1BIAS7-0 |
| RS24-31 | AUX7-0 |

`RowDacDriver.REMAP_C` currently interleaves AUX7, SQ1FB7, SQ1BIAS7, SAFB7,
then the corresponding channel6 outputs. Add a board-selected physical mapping,
covering manual writes and FasOn/FasOff as well as timed RowMap operations.
Do not hide this board permutation inside a detector-specific logical RowMap.

If internal carrier channels remain SAFB0-7=0-7, SQ1FB0-7=8-15,
SQ1BIAS0-7=16-23 and AUX0-7=24-31, the candidate physical permutation is
`[7..0,15..8,23..16,31..24]`. This remains conditional until all carrier control
and DAC channel wiring is traced; it is not an approved RTL constant.

**2026-12-02 follow-up:** the carrier bank/control wiring, AD9767 port-select
polarity, mating connector pins and row output hierarchy have now been traced
against these same PDFs. The candidate above is implemented as
`BICEP_ROW_DAC_MAP_C`, selected by the board profile; the Rev1 default is
preserved. The [trace and mapping contract](../design/row-mapping.md#bicep-schematic-trace-2026-12-02)
record the source pages and independent all-32-output regression. This resolves
the firmware permutation work, with Vivado and physical output validation still
pending. The preceding paragraphs retain the original intake assessment.

Representative ROW p9 has gain `1+402/100=5.02`, three 49.9-ohm filter resistors
and a final 1k series resistor per leg. Existing row amplifier parameters are a
useful baseline. The 49.9k output-to-ground loads are absent from the current
model. FEB input loads R142/R143=24.9 are DNL; FPGA p49 supplies 24.9-ohm loads
and 2k full-scale-setting resistors. Confirm actual population and cable/load
values before treating conversions as calibrated.

**2026-12-02 row software follow-up:** `BicepRowFeb` uses the carrier's 1.25 V
reference (FPGA pp45-48), 2 kohm FSADJ and 24.9 ohm termination (p49). The repeated
row amplifier sheets (pp9,11,...,71) show the same nominal resistor values.
`BicepRowAmplifier` adds the 49.9 kohm output bleeders to the differential DC
model. For per-leg series resistance `S = 1000 + 3*49.9`, external loop `L` and
per-leg bleed resistance `B = 49900`, the external current is
`Vdiff / (2*S + L*(1 + S/B))`. Positive DAC differential voltage drives positive
RS_P-to-RS_N loop current. The DNL FEB input loads are excluded; the carrier
termination supplies the DAC load. This resolves the nominal software conversion
work, not fitted-population, transient or hardware calibration acceptance.

## BCP-08 Column slow DAC allocation and startup

COL pp99-101 have **two AD5679RBCPZ-2 devices**:

| Device/select | Outputs shown in hierarchy |
| --- | --- |
| U1A / SYNC0 | Slow SQ1 bias P0-7 and N0-7 |
| U1B / SYNC1 | SA bias0-7 and SA offset0-7 |

The buses indicate contiguous low/high groups; verify expanded channel ordering
before implementation. Existing software instead creates separate SA-bias and
SA-offset chips at 0xC0800400/0xC0800800 and uses even/odd P/N channel pairs.
Blind reuse would write the wrong outputs. Current RTL has three slow-DAC control
sets; BICEP exposes only two. Reuse the serial engine with an explicit BICEP map.

Slow SQ1 bias is a population choice: COL p11 R236/R237 slow links are DNL and
R238/R239 fast links are populated. Do not expose this as an existing runtime mux.

**Startup/reference risk.** COL pp100-101 show external LTC6655 2.5 V references
directly on AD5679R VREF, with GAIN grounded. The -2 part starts/resets at
midscale, nominally 1.25 V at gain1, and its internal reference is enabled by
default. Software must explicitly establish reference/output state; it cannot
eliminate pre-configuration reference-driver contention. Resolve the actual
part/reference population and permitted initial bias with the hardware design.
The current `_Ad5679R.py` declares INT_REF_CMD but does not expose its setup.
Source: [ADI AD5674/5679 family, Power-On Reset, Internal Reference Setup and
Ordering Guide](https://www.analog.com/media/en/technical-documentation/data-sheets/AD5674-5674R-5679-5679R.pdf).

**2026-12-02 follow-up:** COL pp99-101 confirm U1A VOUT0..7 = SQ1 slow P0..7,
VOUT8..15 = N0..7; U1B VOUT0..7 = SA bias0..7, VOUT8..15 = SA offset0..7.
COL p10's eight instances retain channel indices. The two physical chip
windows are 0xC0800000 and 0xC0800400; Bicep creates no third chip at 0xC0800800.
`BicepColumnBoard`, `BicepSaBiasOffset` and `BicepSlowSq1Bias` implement this map.
The previously completed RTL startup disables both internal references and
writes zero codes using the user-selected AD5679R-2/external-reference population.
Software initialization no longer invokes Rev1 DAC-zeroing commands on Bicep.

## BCP-09 TES bias needs a new conversion and mode model

COL pp102-110 contain eight AD5542BRZ devices with shared SCLK/DIN/LDAC and eight
selects. Existing RTL already has a compatible 16-bit serial interface. Even/odd
instances have different reference-routing sheets; this is not evidence of
opposite output polarity.

COL p103 U19A feeds noninverting unity buffer U20A: DAC_OUT_P is positive and
DAC_OUT_N is grounded through the shown links. Current `_TesBiasAd5542.py` uses
`vn-vp` and negates DAC voltage on readback. Establish a BICEP sign convention
from the actual circuit rather than retaining this workaround.

COL p67, repeated pp68-74, differs from `TesBiasAmpC00` in more than defaults:

- R1=1.24k and switched parallel R79=412 replace the model's 1k/174 values.
- Five 100-ohm series resistors per leg remain in both relay states. The relay
  changes the current-setting branch; it does not bypass the output filter as
  the existing model assumes for delatch mode.
- U38 with equal 390-ohm resistors supplies an optional inversion path. R253's
  direct path is populated and R254's relay path is DNL in the drawing.
- Ideal current-setting magnitudes at 2.5 V are about 1.008 mA and 4.04 mA before
  compliance limits. The drawing's separate +/-1.2mA and +/-8mA text is not a
  validated range for those shown resistor values.

The exact-class TES selection in `_ColumnFpgaBoard.py` also needs extension.
An explicit BICEP model must handle relay polarity, fitted routing, current
direction and compliance. AD5542 unipolar behavior is documented in
[ADI AD5541/AD5542](https://www.analog.com/media/en/technical-documentation/data-sheets/ad5541_5542.pdf).

COL pp111-112 offer external TES routing through LVDS drivers, but expose only
four chip selects versus eight onboard. Keep external/onboard population and
operating mode explicit.

**2026-12-02 follow-up:** COL p102 connects CS0..7 to TES0..7. Both leaf types
(pp103 and 107, repeated for even/odd instances) have a noninverting buffer on
DAC_OUT_P and ground on DAC_OUT_N; the alternate reference does not invert odd
channels. COL p67's Q1 energizes K1 with SWITCH HIGH. K1A then puts R79=412 ohm
in parallel with R1=1.24k; the five 100-ohm resistors on each output leg remain.
The implemented `BicepTesBias`/`BicepTesBiasAmp` profile assumes R253's drawn
direct path and R254 DNL, with positive current from TES_BIAS_L_P to L_N.
In the ideal linear region, `I = Vdac/(2*Rset)`. With external loop resistance
`Rload`, required amplifier output is `I*(Rset + 1000 + Rload)`; the software
uses an adjustable output ceiling, initially the ideal +5 V rail. This is a
nominal model, not measured swing/compliance. Output bleed loading, amplifier
headroom, tolerances and actual detector load still require bench calibration.
The old `vn-vp` workaround and relay-dependent filter removal are not used.

## BCP-10 Front-end conversion values and thermistors remain conditional

COL pp75-98 show 1k for all R167/R172 output series resistors, while notes call
for SA_FB=3.48k, SQ1_FB=1k and SQ1_BIAS=4.99k. Existing standard software uses
3.48k/7.68k/15.4k; AwaXe differs for only its first two channels. Obtain fitted
values before creating eight-channel BICEP defaults. Shared nominal gain and
filter values are 5.02 and three 49.9-ohm resistors per leg; FEB 24.9-ohm input
loads are DNL, so include carrier loading only as actually populated.

COL p19's SA receive/bias resistor network broadly matches `FEAmplifier4`:
100/40.2 first stage, 100/21 feedback/ground with a 402 offset branch in the
second stage, and 4.99k+10k per SA-bias output leg. Confirm the carrier ADC-driver
stage and total sign/gain before adopting the complete existing conversion.

ROW p73 shows thermistor pullups R48/R49=56.2k to `V3_3VAD`, whereas
`_BoardTemp.py` assumes 5 V/56k for FEB thermistors. The source of `V3_3VAD` is
not evident elsewhere in that PDF's text or reviewed power/connector pages.
Resolve that connectivity and thermistor MPN/Beta before choosing a formula.
Parameterize excitation and divider values by front-end profile; do not change
all existing-board conversions globally. Column thermistor excitation needs its
own trace, not an assumption from the row FEB.

**2026-12-02 column follow-up:** the user selected the schematic-note output
series values: SAFB=3.48k, SQ1FB=1k, SQ1Bias=4.99k per leg. The new profile uses
these values for all eight columns, with gain 5.02 and 149.7 ohm filter resistance
per leg. FPGA p49 has 24.9-ohm carrier loads and 2k FSADJ with a 1.25 V reference
(20 mA full scale); COL p75's extra 24.9-ohm input loads are DNL. Current models
remain nominal: output bleed loading, tolerances and fitted population still
need measurement. COL p19's bias/offset buffers produce +/-V from each single
DAC voltage. Its receive stages match `FEAmplifier4`; FPGA p28 uses 3.65k/1k
feedback/input resistors, preserving differential polarity. `BicepSaAmplifier`
uses that ratio and physical offset legs without changing Rev1's 3.66 default.

COL pp1/2/10/11 preserve column indices through the input connector and channel
hierarchy to the output connector (p7). Carrier p41 mating pins match those
banks. FPGA pp25/28/32/40 preserve SA column n to ADC VIN n; the existing XDC
maps `adcCh[P/N][lane][n]` to `ADC_CH_n_lane_[P/N]` (FPGA p44). SURF assembles
the two serial lanes into sample n, and `ColumnBoard` disables digital negation.
The fast-DAC bank/channel ordering remains the carrier order traced for the row
work (FPGA pp42/45-49). No new column permutation or ADC sign inversion is needed.
This trace is schematic evidence; ADC test-pattern and analog channel identity
measurements on Bicep remain acceptance work.

## Implementation boundaries and validation

Keep BICEP carrier identity, front-end identity and detector mapping separate.
Candidate integration points are:

| Area | Existing modules to extend or wrap |
| --- | --- |
| Target/top/pins | `firmware/targets/`, `ColumnFpgaBoard`, `RowFpgaBoard`, shared XDC |
| Power policy/status | `WarmTdmCore`, `WarmTdmCommon`, `WarmTdmConfig`, `TimingTx` and Python counterparts |
| Monitoring | New TMP451/PAC1954 models, `_BoardTemp.py`, board-specific I2C maps |
| Row mapping | `RowDacDriver`, `_RowDacDriver.py`, BICEP row front-end profile |
| Column control/conversions | `_ColumnFpgaBoard.py`, `_FrontEnds.py`, `_Amplifiers.py`, `_SaBiasOffset.py`, `_TesBiasAd5542.py` |
| Selection and packaging | `_ArgParser.py`, `HardwareGroup`, `GroupConfig`, target/release catalogs |
| Verification | Existing unit tests, GroupTb models, focused pin/mapping/startup tests |

Use thin target configurations and deliberate board-specific wrappers/generics.
Do not fork DSP or change timing/frame formats merely because board wiring
changed. Preserve existing bitfile/register-tree compatibility. No evidence here
requires a new transport protocol or a different number of column DSP channels.

Before hardware acceptance, resolve BCP-01/02/04/08 startup and population issues;
derive and check the complete pin map; validate physical DAC mapping and ADC
lane/sign behavior; verify slow-DAC address/channel selection, temperature/power
scales and TES relay/conversion behavior. Build with Vivado 2024.1 and record
timing/utilization and image identity. Simulations must distinguish safe
power-up/reset behavior from steady-state mapping. Bench evidence must cover
all 32 row outputs and all eight column channels. None of these checks has been
performed by this intake.

## Coverage and reproducibility

All four PDFs were text-extracted and sheet-inventoried. Visual inspection focused
on FPGA pp1/2/8/10-13/41/43/44, OLD pp1/10/23/48/49, ROW
pp9/10/73/77/80/81 and COL pp11/19/67/75/99/100/103/107, with enlarged crops
for pin polarity, address straps, enable paths and analog topology. Repeated
row/column amplifier and regulator pages received text/value delta screens,
not complete independent electrical review. Remaining pages were used for
hierarchy and component tracing. Layout, variant BOM and compiled netlist were
not supplied; those are needed to close fitted-value and exhaustive connectivity
questions.

The additional FPGA-JUN PDF was also text-extracted and sheet-inventoried.
Focused visual comparison covered p10 enable selection, pp11-12 address straps,
pp13/15/18 regulator values/topology and p43 timing-clock wiring; all six positive
regulator instances were text-screened. This establishes the dated differences
above, not an exhaustive pinout comparison or current assembly population.
Its extraction and renders are cached under `/tmp/bicep-c00-20261023`.

Temporary extracted text, renders and intake metadata were written under
`/tmp/bicep-review-20261023` and `/tmp/bicep-baseline-20261023`; these caches are
disposable and are not required to understand this note. Manufacturer links
above are durable sources. Some ADI PDF downloads failed while browser reads
succeeded; the temporary cache is not a complete datasheet archive. No hardware
was accessed and no RTL/software changes or builds were made.
