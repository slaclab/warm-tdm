# BICEP C00 column carrier · Full Loading

**Hold assembly release and power-up of unverified units.** The released population places two zero-ohm links across the auxiliary rail. It also ties 12VD to P2.1, labeled EXT_P3.5VD. Isolate external mates and establish the actual strap state before relying on any startup result.

261-704-03-C00 · A.3 FULL LOADING · 6 November 2026 release · initial review on 15 December 2026

[Open the offline board viewer](layout_viewer.html) · [Open items](layout_open_findings.md) · [Population](tables/population.csv) · [Rule comparisons](layout_compliance.csv) · [Input hashes](sidecars/layout_manifest.json)

The [rework notes](../bicep-fpga-loading.md#modification-1-removals-due-to-the-wrong-bom) already address the two critical population risks. They call for R189, R194 and R260 to be absent. The findings here apply to the released Full Loading files. See the [board tracker](https://confluence.slac.stanford.edu/pages/viewpage.action?pageId=747619080) for individual assemblies.

## Decision and priorities

| Gate | Evidence to close it |
|---|---|
| Before power or mating | Record installed R191/R194 and R260/R262, de-energized continuity, cable pinout and serial-specific rework. See LAY-001/002. |
| Before fabrication or assembly acceptance | Obtain actual L12 VREFC drill capture, via fill and cap records, U21 mask and stencil approval and split land inspection. See LAY-010/011/020/018. |
| Before connecting loads | Resolve startup logic and DNL staging, R200C, U33A VIN and the core rail loss budget. Measure each isolated output and then the load-local supply. See LAY-003–007. |
| Before acquisition qualification | Resolve PD contention and FSADJ values for all four banks. Establish margin on ADC, timing, serial links, power and temperature under the Full population. See LAY-008/009/012–017/019. |

**Scope.** The selected assembly is the carrier with all 16 dual DACs. Review ends at its mating interfaces. Column Standard is used only for population comparison. Neither the historical rework nor the earlier column power capture establishes what is on a particular Full unit. The full design review covers all 19 areas with explicit gaps. The two critical and ten high findings justify the hold even with a clean release DRC.

**Evidence.** Observations are nominal design data unless attributed to the prior study. Calculations and the 2D impedance solve are estimates. No hardware was modified, powered or tested. The source archive, CAD, and repository references are unchanged. Manufacturer guidance retrieved for this review may postdate the design. No schematic review database was merged.

**Reading the results.** Coordinates are mm from the ODB step pcb origin, viewed from the top with +Y up. Flip mirrors X for the rear while retaining physical coordinates. L1 is top and L18 bottom. Overlays 19–24 are plated and nonplated drills, top and bottom paste, then top and bottom mask. A link opens a representative location. Use the tables for the remaining instances. The viewer illustrates geometry and leaves connectivity decisions to the tables and CAM. Search by pin, reference or net.

## Findings by severity

### [LAY-001 · R191 and R194 short the auxiliary supply](layout_viewer.html#LAY-001)

**Critical** · High for literal population · Full Loading · top view at (-220.1, 37.8) mm · layers and overlays 1, 14, 2

R191 R194 U28 · `NetR191_2` `AUX_3.3V` `GND`

Full SD p10, ML item 70, both placement formats and two stencil flashes per part agree. R191.1 is AUX_3.3V, R191.2 runs 1.270 mm directly to R194.1 on L1 and branches to U28.16. R194.2 is GND. Both parts are 0 Ω. The two distinct bare nets pass ordinary connectivity checks. Fitting both links places the U27/R187 supply into a short. Modification 1 (BCL-01) calls for omitting R189 at U26 and R194 at U28. Modification 2 repeats R194. Full Loading omits R189 but still lists R194. Serial-specific completion is tracked separately.

Quarantine unverified assemblies. Compare serial-specific loading and continuity at R191.1 and R194.2 with power removed. Release a mutually exclusive strap selection, retaining the intended U28 configuration. Confirm absence of a low-resistance bridge and correct auxiliary voltage and monitor identity before proceeding.

### [LAY-002 · The external connector can present 12VD on the 3.5 V position](layout_viewer.html#LAY-002)

**Critical** · High geometry, impact unmeasured · Full Loading · top view at (-203.835, 10.795) mm · layers and overlays 1, 12

R260 P2 R262 R261 · `12VD` `EXT_P3.5VD` `OLD_12VA`

R260.1 is on 12VD. The fitted 0 Ω R260 (ML 87, SD p10) joins pad 2 to P2.1 at (−158.360,94.405), labeled EXT_P3.5VD. A live 12 V input could therefore oppose a 3.5 V supply or overdrive an attached load by about 8.5 V. A net name alone does not establish cable intent. Separately R262 grounds J6.B49–G49 (OLD_12VA), R261 is absent. The October column FEB p2 calls that position 12VA at J1/E2. No active FEB source is established.

Leave external supplies and legacy mates disconnected pending pin-by-pin harness review. Verify R260 isolation per BCL-01/02 and the intended R262 return with continuity tests. Mark the mating drawing and key incompatible harnesses. Check P2.1 open-circuit voltage under the approved loading before attachment.

### [LAY-003 · Startup dividers cannot deliver the required enable levels](layout_viewer.html#LAY-003)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-278.8, 54.5) mm · layers and overlays 1, 13

U30A U30B R203A R207A R196A R207B R228B R229B · `NetR203A_2` `NetR203B_2` `P1.0VD_GOOD` `DIG_PWR_EN`

ML 67/68/93/96/147 and SD pp10,13–22. Assuming AUX recovered to 3.3 V, R259 fitted and R258 absent, even a released TEMP_TRIP_L gives U30A.1 only 3.3 × 2.2/(4.02 + 0.1 + 2.2) = 1.149 V. Released open-drain PG through R196A and R203B gives U30B.1 0.590 V. Two branches on R196B give U30C.1 and U33A.3 about 0.326 V each. D/E PG through R228B/C also gives U33B/C.3 about 0.590 V. These nominal no-extra-drive cases miss NC7S08 VIH 2.31 V and TPS7A96 rising threshold 1.20–1.25 V at its stated test point. Original AND gates also block digital bucks on SYNC low. FPGA loading can worsen the chain.

Resolve enable and synchronization as a single ECO. Compare R258/259, U30A–C XOR, R182/499 Ω pulldown, R203/207, R208 rewires and R227–229A against BCL-05–07. BCL-09 calls for removal of R229B/C with R228B/C retained. Verify this change separately. Removing a trip connection changes protection behavior. Scope all enables, PG, SYNC and outputs under cold start, brownout and shutdown, with FPGA unconfigured then configured. Confirm guaranteed thresholds before relying on the LOW/OSC firmware policy.

[NC7S08 10 · p3](https://www.onsemi.com/pdf/datasheet/nc7s08-d.pdf) [TPS7A96 A · §6.3 p5, p7, pp47–48 Fig 8-33](https://www.ti.com/lit/ds/symlink/tps7a96.pdf)

### [LAY-004 · DNL links interrupt all six bucks and the negative supply](layout_viewer.html#LAY-004)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-236.6, 57.6) mm · layers and overlays 1, 14

R239A R197A R251 R250 TP9A · `NetC191A_1` `NetR197A_1` `P1.0VD`

ML 116 marks R239A–F, R250 and R251 DNL. All eight remain in placement as R08050000_DNL and have stencil apertures. Omitting R239 disconnects the filtered outputs from R197 and the loads. Omitting R251 disconnects the local negative path. Installing every placement line would also join the external input through R250. SD pp13–18,23. The intended commissioning sequence can explain open links.

Create separate initial and commissioned manifests. Verify unloaded polarity and voltage at each link before any approved link installation. Reconcile BCL-03 for the seven internal links. Keep R250 independent. Verify continuity and local load voltage again after the approved configuration change.

### [LAY-005 · The C divider programs about 1.79 V for P3.3VD](layout_viewer.html#LAY-005)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-269.2, 40.2) mm · layers and overlays 1

R200C R202C U29C C204C · `NetC204C_1` `NetC191C_1`

Full SD p15 and ML 101/106 identify R200C = 6.20 kΩ and R202C = 4.99 kΩ. The routed feedback junction is U29C.9. TI §8.2.2.2.6 gives 0.8 × (1 + 6.2/4.99) = 1.794 V, 1.506 V below the rail name. The order code and placement corroborate the value. Closing R239C would feed HR banks and peripherals at the wrong voltage.

Verify the actual divider while isolated and measure the filter side of R239C before loading. BCL-04 documents parallel 31.6 kΩ parts (15.8 kΩ, about 3.333 V nominal). Resolve tolerance and load limits in the released BOM and validate both ends at minimum and maximum load.

[TPS62913 B · §8.2.2.2.6 and pp30–32 Fig 10-2](https://www.ti.com/lit/ds/symlink/tps62913.pdf)

### [LAY-006 · U33A is fed below the TPS7A96 operating minimum](layout_viewer.html#LAY-006)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-219.71, 49.53) mm · layers and overlays 1, 16

U33A C221A C222A R227A · `P1.8VD` `P1.2V_MGT` `NetC222A_2`

U33A.1/.2 and C221A.2 connect to P1.8VD. Nominal 1.8 V is 100 mV below TI §6.3 minimum 1.9 V even before distribution loss. R232A = 8.06 kΩ sets about 1.209 V out. Changing the enable or output resistor does not qualify VIN. Operation can appear normal while MGT regulation and rejection remain unspecified. See BCL-08.

Use a qualified feed or regulator and recalculate headroom, noise, heat and sequencing. Check VIN at C221A with its own return, OUT across C222A, startup excursions and MGT BER through line, temperature and dynamic load corners. Obtain vendor disposition for any exception.

[TPS7A96 A · §6.3 p5, p7, pp47–48 Fig 8-33](https://www.ti.com/lit/ds/symlink/tps7a96.pdf)

### [LAY-007 · The core rail has very little tolerance for downstream loss](layout_viewer.html#LAY-007)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-231.9, 61.98) mm · layers and overlays 1, 14

R197A R239A TP9A U1 FB6 · `P1.0VD` `P1.0VD_SENSE_P` `P1.0VD_SENSE_N` `NetR197A_1`

R200A picks up after FB8A but before R239A, R197A and L14. ML 97 specifies 25 mΩ. With links commissioned, the reused copper model gives 44.43 mV/A from tap to U1 including the shunt at the assumed 85/15 split. An ideal 1.000 V tap has only 30 mV to the 0.970 V lower core bound, exhausted at about 0.675 A before additional losses. At 1.88 A the nominal divider and model predict about 0.915 V. The separate historical capture supports concern, without establishing Full Loading current.

Measure R200A.2, both Kelvin nodes, TP9A, C77 and local grounds simultaneously across activity and temperature. Require the applicable FPGA operating band including transients. Review lower shunt resistance with monitor sensitivity, copper geometry or remote regulation with loop and open-sense analysis. A fixed voltage increase risks light-load overvoltage.

[UG907 2026.1 · Power Supply Settings](https://docs.amd.com/r/2026.1-English/ug907-vivado-power-analysis-optimization/Power-Supply-Settings)

### [LAY-008 · Eight amplifier controls are strapped to the powered rail](layout_viewer.html#LAY-008)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-107.4, 39.9) mm · layers and overlays 1, 14

U8A R54A R55A R154A R155A RP8 RP9 · `AMP_PD_IN_B0A` `AMP_PD_IN_B1A` `TMP_PD_B0` `P3.3VAD`

SD pp27–30, ML 70/121 and amp_controls.csv. R54/R55A–D tie both PD inputs per amplifier to P3.3VAD at 0 Ω. R154/R155A–D also connect them to U1 through 100 Ω RP8/RP9. WarmTdmConfig.vhd drives all eight ampPdB lines from startupStatus.enabled independently of analogPower. With analog on and outputs disabled, a driven low can contest the rail. Ideal 3.3 V/100 Ω gives 33 mA and 109 mW per element, up to 264 mA total before output resistance. PD may remain high.

Resolve fixed-enable versus FPGA control for all channels, including fail-safe bias and power-off leakage. Inspect link population first. Check differential voltage across each pack element through startup, reset, disabled and active states against driver and array ratings, then confirm PD at each U8. Do not assume the idle current in another build came from this mechanism.

### [LAY-009 · FSADJ capacitors are 1,000 times smaller than ADI specifies](layout_viewer.html#LAY-009)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-145.4, 72.2) mm · layers and overlays 1, 2

U3M C70M C71M R70M R72M R71M R73M · `FSADJ1M` `FSADJ2M` `NetC70M_1` `NetC71M_1`

All 16 U3A–P and both independent branches per IC were traced. AD9767 Rev G p22 Figs 59–60 specify 22 nF with 256 Ω to ground on each adjustment node. SD pp49–64, placement, ML 14/77 and fsadj.csv show 22 pF with 255 Ω instead. The branch RC corner moves from about 28 kHz to 28 MHz. This calculation describes only the external RC branch. Reference noise and settling require qualification.

Check actual reel values and any approved deviation. Evaluate the specified network on one device first with unchanged 2 kΩ full-scale setting. Compare step settling, current, spectrum and stability over code and update rate. Propagate the verified choice to all 32 branches, including the AUX bank.

[AD9767 G · p22 Figs 59–60](https://www.analog.com/media/en/technical-documentation/data-sheets/AD9763_9765_9767.pdf)

### [LAY-010 · Four VREFC drill centers fall inside the L12 split clearance](layout_viewer.html#LAY-010)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-147.45, 53.21) mm · layers and overlays 1, 12, 19

R66I R66J R66K R66L U14C · `VREFC` `REFIOI`

R66I–L use drills 3194, 3543, 3877 and 4145 at Y 53.213 mm. Gerber Plane 6 D21 at Y 53.086 mm cuts 0.381 mm. The VREFC edge at 53.2765 mm misses each center by 63.5 µm. A nominal 101.6 µm radius reaches copper by only 38.1 µm, with no complete surrounding land on L12. Only the two U14C source holes have centers in the island. The model shows partial contact. Actual continuity is unknown. Registration or CAM changes could disconnect DACs I–L.

Obtain actual drill, plating, etch and registration allowances and CAM data. Request microsection evidence and four-wire continuity from U14C.6 to each R66.1 over thermal cycling. Move the vias or extend the island for full capture and rerun adjacent WRT3B and P3.3VD clearance checks. Compare reference noise and gain across banks.

[LTC6655 J · p12](https://www.analog.com/media/en/technical-documentation/data-sheets/LTC6655-6655LN.pdf)

### [LAY-011 · Via-in-pad processing needs fabrication evidence](layout_viewer.html#LAY-011)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-40, 35.6) mm · layers and overlays 1, 19, 21, 23

U1 U9 J6 · `P1.0VD`

Centered small holes coincide with 537/676 U1 balls, 128/144 U9 balls and all 400 J6 signal/contact lands, within 20 µm. For example U1.J9 has 0.500 mm component copper, 0.4572 mm via land and 0.2032 mm nominal bore. Mask and paste open there. With ordinary open barrels solder could wick and create intermittent joints. No fill defect was measured.

Require agreed filled, planarized and capped via process or demonstrated equivalent, coupon cross sections, registration and planarity limits, stencil approval and assembly X-ray. Reconcile fabrication notes and inspection results to the exact lot before accepting hidden joints.

### [LAY-020 · U21 mask webs fall below the board rule](layout_viewer.html#LAY-020)

**High** · High geometry, impact unmeasured · Full Loading · top view at (-24.003, 38.227) mm · layers and overlays 1, 19, 21, 23

U21 · `INIT_B` `P3.3VD` `GND`

Four modeled top webs around U21.3 measure 5.99–6.00 µm, about 19.4 µm below the 1 mil minimum in Rules6. TLV803E DPW0005A example pp47–48 uses a 0.25 mm exposed square, 0.24 mm stencil square and 0.10 mm via. The 0.78 × 0.48 mm corner pitch agrees. Overlapping graphics enlarge the actual central openings. Fabrication mask D134 and Full stencil D88 are dark four-sided flashes on the same center. Their diagonals of 0.02514 and 0.01949 inch imply 0.452 and 0.350 mm sides. The 0.2032 mm via also needs process review. A weak dam or excessive paste could bridge reset or supply to ground.

Review the composite CAM image, package suffix and stencil with the assembler. Suppress duplicate expansions or qualify a new land pattern with the fabricator. Recheck all four gaps against the CAD and process limits, solder volume, via treatment and mounted INIT_B isolation before accepting the reset circuit.

[TLV803E J · DPW0005A PDF pp47–48](https://www.ti.com/lit/ds/symlink/tlv803e.pdf)

### [LAY-012 · U9 clock and input vias are close to switching outputs](layout_viewer.html#LAY-012)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-77.4, 32.6) mm · layers and overlays 1, 3, 7, 9, 19

U9 C50 C51 · `CLK_N` `CLK_P` `VIN_7_N` `ADC_DIG_B.CH_3_1_N` `ADC_DIG_A.CH_0_0_P` `VIN_0_P`

AD9681 Rev D p38 recommends top-layer encode routing and 5 mm via separation. CLK_N at (−77.400,29.255) is 1.600 mm from both VIN_7_N and ADC_DIG_B.CH_3_1_N. Across both clock sections 8/8 clock vias are within 5 mm of an output via and 6/8 within 5 mm of an input via. 12/32 VIN vias have an output neighbor inside 5 mm. BGA pitch constrains options. Coupling can add coherent clock or lane spurs.

Compare quiet inputs, one driven channel, all toggling and test-pattern operation at fixed gain. Record FFT, interchannel isolation and sampling margin. Model the breakout and clock transitions before moving vias. Preserve the short launch and intact returns where fanout limits spacing.

[AD9681 D · pp21–22,38–39](https://www.analog.com/media/en/technical-documentation/data-sheets/AD9681.pdf)

### [LAY-013 · Both sides of the ADC corridor have different return conditions](layout_viewer.html#LAY-013)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-70.485, 31.65) mm · layers and overlays 8, 9, 10

U9 · `ADC_CLK_P` `ADC_CLK_N` `ADC_DIG_A.FCLK_P` `ADC_DIG_B.FCLK_P` `ADC_DIG_A.CH_3_0_P` `ADC_DIG_B.CH_3_0_P`

L9 ADC_CLK, both FCLK and both CH_3_0 pairs cross the L10 P1.8VAD/P3.3VA gap at X −70.485 mm, Y 26.67–36.47. Plane 5 Gerber D21 confirms 0.381 mm width. L8 GND remains intact across those intersections. A separate VREF crossing occurs at (−80.975,39.370). The discontinuity can unbalance returns. Return current can still flow on L8.

Inspect field and mode conversion through the split and adjacent antipads. Compare an uninterrupted reference route with added length or via cost. Measure both DDR edges, lane training windows, clock noise and ADC spectrum across supplies.

[AD9681 D · pp21–22,38–39](https://www.analog.com/media/en/technical-documentation/data-sheets/AD9681.pdf)

### [LAY-014 · Ground copper remains under all 16 amplifier summing nets](layout_viewer.html#LAY-014)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-113, 40) mm · layers and overlays 1, 2, 4

U8A R47A R49A R45A R51A · `AIN_1_TMPA_N` `AIN_0_TMPA_P` `AIN_0_TMPA_N` `AIN_1_TMPA_P`

ADA4932-2 Rev F pp8,26 Fig 66. The dual-package inputs are pins 1,6,7,24. Their top networks run about 6.2 mm in total per node directly over L2 and L4 ground, including the gain and feedback junctions. The first dielectric is 76.2 µm. The recommended local plane relief is absent. Added input capacitance can increase peaking or settling error.

Extract pad and resistor capacitance for both legs. Compare a local, symmetric relief with unchanged exposed-pad heat spreading and nearby returns. Sweep gain, noise and settling into the real filter and ADC load for all eight channels.

[ADA4932 F · pp8,26 Fig 66](https://www.analog.com/media/en/technical-documentation/data-sheets/ADA4932-1_4932-2.pdf)

### [LAY-015 · Buck output returns require a plane transition](layout_viewer.html#LAY-015)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-262, 61.5) mm · layers and overlays 1, 2, 19

U29A C201A C203A C190A C192A L11A FB8A · `VOUT_INTA` `NetL11A_1`

TI TPS62913 §10.1 calls for a direct via-free first output capacitor return to PGND. Across A–F the L1 ground islands of C190 and C192–195 are separate from pin 4. C192 ground is 7.054 mm center-to-center from PGND. The 470 pF C190 does not replace the 22 µF bank. Each SW conductor has 5.876 mm of 0.254 mm lines and about 4.48 mm² including lands. This can enlarge switching return loops.

Compare wide local ground stitching in copper versus the existing plane return. Measure ripple and load-step ringing directly at C192, PGND and post-bead capacitors. Verify L11 winding start at SW and fields around FB8 before moving the filter.

[TPS62913 B · §8.2.2.2.6 and pp30–32 Fig 10-2](https://www.ti.com/lit/ds/symlink/tps62913.pdf)

### [LAY-016 · Inner differential geometry has little low-side impedance margin](layout_viewer.html#LAY-016)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-62, 33) mm · layers and overlays 5, 4, 6

U9 · `ADC_DIG_A.CH_0_0_P` `ADC_DIG_A.CH_0_0_N`

D100 CAD nominal 92.33 Ω is only 2.33 Ω above its 90 Ω floor. The independent odd-mode calculation gives about 90.6 Ω with rectangular foil. A deliberately combined wide, thick, tight, high-Dk sensitivity case reaches 80.9 Ω. Actual supplier tolerances and coupon data are unknown.

Require actual stack, impedance adjustments and differential coupons for inner and outer classes within 90–110 Ω. Re-solve with trapezoids, mask and nearby copper and check the fastest SFP/GT launches by TDR and BER before changing gap or width.

### [LAY-017 · Synchronization runs alongside high-impedance status lines](layout_viewer.html#LAY-017)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-174, 104.5) mm · layers and overlays 13, 12, 14

U11 · `PWR_SYNC_B` `P3.3VD_GOOD` `P1.8VD_GOOD`

L13 PWR_SYNC_B runs beside P3.3VD_GOOD for 75.057 mm at 0.1778 mm edge gap, about 1.75 times the dielectric height. Another parallel section approaches 74.4 mm. Open-drain pullups and plane transitions increase susceptibility. Static operation lacks this repetitive aggressor.

After resolving the enable network, compare PG at both endpoints with static and synchronized switching and correlate errors to edges. Evaluate source damping, spacing or alternate layers subject to rise-time and startup requirements.

### [LAY-018 · Split output lands rely on the capacitor termination](layout_viewer.html#LAY-018)

**Medium** · High geometry, impact unmeasured · Full Loading · top view at (-219.71, 53.34) mm · layers and overlays 1, 21, 23

C222A U33A C208 · `NetC222A_2` `P1.2V_MGT`

U33A–C pin 8 routes about 12.56 mm to C222 pad 2. Pad 1 is OUT. Copper separation is 0.2413 mm and mask web 0.1397 mm. Both lands must wet one 0805 termination. C208 similarly connects U31.10 to OUT through the component end, with pad 4 on ISLAND. Bare-board electrical separation is expected. TI §6.3 limits total output-loop ESL to 2 nH. SNS length cannot determine this value.

Confirm terminal geometry, stencil alignment, mounted OUT-to-SNS continuity and split-joint inspection on all four capacitors. Verify effective capacitance, ESR, AC loop inductance and load steps separately. Avoid bridging unrelated lands.

[TPS7A96 A · §6.3 p5, p7, pp47–48 Fig 8-33](https://www.ti.com/lit/ds/symlink/tps7a96.pdf) [LT3094 B · pp18,26–27](https://www.analog.com/media/en/technical-documentation/data-sheets/lt3094.pdf)

### [LAY-019 · TMP451 diode traces are narrower than recommended](layout_viewer.html#LAY-019)

**Low** · High geometry, impact unmeasured · Full Loading · top view at (-42, 24) mm · layers and overlays 7, 6, 8

U7 U1 · `FPGA_DX_P` `FPGA_DX_N`

TI TMP451 §10, Figs 45–46 recommends 5 mil traces and shielding. The two paths are 39.001 and 39.729 mm planar. They use 3.8 mil internally and 4 mil on top. L7 between two ground planes helps shielding. Added series resistance and pickup can shift the reading.

Check the remote diode against a stable thermal reference with buses quiet and active. Review matched routing and widening against the noise and accuracy budgets.

[TMP451 A · pp32–33 Figs 45–46](https://www.ti.com/lit/ds/symlink/tmp451.pdf)

## Scoped passes

### [LAY-P-001 · Bare pin groups agree at nominal geometry](layout_viewer.html#LAY-P-001)

**Scoped pass** · High for this screen · Full Loading · top view at (-35.505, 40.06) mm · layers and overlays 1, 14, 19

U1 · `P1.0VD`

5,867 pin records matched CADNET by center and label, including 190 $NONE$ records. All 1,219 named pin nets grouped without a mixed label in the nominal intersection model.

Excludes population, CAM changes, etch margins and the reliability of partial contacts.

### [LAY-P-002 · All six buck input paths and PSNS drops](layout_viewer.html#LAY-P-002)

**Scoped pass** · High · Full Loading · top view at (-267, 62) mm · layers and overlays 1, 2, 19

U29A C201A C203A · `12VD`

Both sides of C201–203 reach VIN and PGND in top copper. Each pin 7 has a dedicated approximately 0.483 mm line route to a GND via.

Connectivity only. Effective capacitance and switching noise remain open.

[TPS62913 B · §8.2.2.2.6 and pp30–32 Fig 10-2](https://www.ti.com/lit/ds/symlink/tps62913.pdf)

### [LAY-P-003 · Full Loading routes all four DAC banks to J6](layout_viewer.html#LAY-P-003)

**Scoped pass** · High · Full Loading · top view at (-145, 76) mm · layers and overlays 1, 9, 18

U3M R66M U14D · `DAC_AUX_P0` `DAC_AUX_N0` `REFIOM`

64 output legs reach J6 with a 24.9 Ω land option fitted on each. All 16 REFIO nodes have their R66 connection.

External loading, noise, channel sign and calibration require measurements.

## Coverage and calculations

### 1. Release integrity · partial

The 6 November 2026 A.3 fabrication outputs and Full Loading assembly outputs share drawing 261-704-03-C00. SRC iteration 3 supplies the project, board, stack and rules. SD, SA and ML below mean the Full schematic, assembly drawing and parts list. Page references count from PDF page 1. The [manifest](sidecars/layout_manifest.json) records archive members and external evidence. The separate October column FEB drawing gives connector context only.

[Population](tables/population.csv) reconciles 1,388 board objects with 1,331 placement rows (1,152 top, 179 bottom) and 1,308 BOM references. Of those, 1,307 have placement and HS1 is BOM only. The other 24 placement objects have no ML row. All 57 board objects without placement have some paste-center correspondence. The flash check matches Full Gerber D03 centers within 5 µm, misses off-center and region apertures, and cannot establish installation. All eight item 116 rows say DNL even in placement. The Full CSV contains literal inch marks, so parsing preserves the trailing description. Both placement formats were checked at the critical straps.

Relative to Column Standard there are 96 added and 40 removed placements plus 11 changed comments. Full adds the AUX bank U3M–P with U14D and fits R119 between U1.E21 and APWR_EN. Values for R200A–D/F, L11D/F and R230/232A/C are variant dependent. The Full p15 value of 6.2 kΩ at R200C supersedes the older 7.5 kΩ drawing for this decision. BCL-01 through BCL-09 document changes on other hardware. R232A/C match the updated values here. R194, R260, the R258/R259 choice, gate type, enable branches, R200C and DNL links need separate reconciliation. Identify the installed state before applying any historical modification. See LAY-001–006.

[Pin matching](tables/cadnet.csv), [net groups](tables/net_groups.csv) and [conflicts](tables/conflicts.csv) support LAY-P-001. CADNET and ODB are correlated exports. The geometry model intersects labeled pads, traces, filled areas and inferred plane islands with drill disks. A touching boundary counts, the bore is not subtracted and some corners are approximated. A marginal contact can pass. Separate continuity through fitted parts was checked on the implicated circuits. No complete independent schematic netlist diff was available.

[Rules](tables/rules.csv) lists all 140 extracted enabled records with priorities and scopes including shorts disallowed, unrouted nets and 1 mil mask webs. Checker options disable external netlist comparison and DRC file creation and cap reports at 5,000. The separate [release DRC](tables/drc.csv) at 14:20:10 on 6 November lists 23 check rows and zero warnings or violations, including a zero count for the 1 mil web rule. Seven TP1 hole-pair scopes allow zero clearance versus 6 mil generally. Differential constraints allow 3.8 mil versus 4 mil general width. No waiver history or independent compiled priority audit was verified. Resolve the conflict between the composite U21 mask and the clean CAD report by rechecking the actual outputs before fabrication. [ERC](tables/erc.csv) at 14:20:20 lists ten out-of-date component warnings (J1, RP7, TP2–6, TP10, U30, X1) and four harness warnings affecting ADC_CFG, ADC_DIG twice and TIMING_SELECTIO/XBAR_SEL. Reconcile library revisions and compiled bus maps before re-export.

The [Full IPC comparison](tables/ipc_check.csv) matched 5,862/5,867 names and centers after alias expansion. The five N/C differences are U36.6 and .14 (VOD, VOA) plus R236A–C pad 1 (EXTA–C). Each is a single pad with zero lines and zero vias. R236A–C are absent from placement. Treat these as naming differences for fixture preparation.

### 2. Stackup · nominal design established

[Physical stack](tables/stack.csv) gives 37 strata from the top mask surface. Total is 2.2042 mm including two 10.16 µm masks. Outer and plane copper are 35.0 µm, inner signal copper 17.5 µm. Outer spacing is 76.2 µm, other dielectrics 101.6 µm, FR4 Tg150 with CAD Dk 3.5 and Df 0.020. The spacing is symmetric but the foil roles differ at L2 and L17 and across the interior. L2/4/6/8 are predominantly GND, L10/12/14/16 split power, L17 THERMAL_RING. Use the [44 islands](tables/islands.csv) to resolve local references. Request pressed core/prepreg builds, glass style, etched widths, plating, mask properties, frequency data and lot coupons for LAY-016.

### 3. Placement · partial

From J8 at the upper left, the two protected inputs feed the left power region. U29A–F stack on 9.525 mm centers at X −266.7. U35 is above them. References and four rows of DACs occupy the center, above J6. U8A–D feed U9 at (−76.2, 33.655), between the analog chain and U1 at (−40.005, 35.56). The right edge carries the serial interfaces. [Amplifier controls](tables/amp_controls.csv), [DAC outputs](tables/dac_outputs.csv) and [bypass candidates](tables/bypass.csv) cover all copies. The added DAC bank lengthens some outputs to 95.05 mm versus the overall minimum of 36.72 mm. Check polarity against the actual FEB. See LAY-008–012.

Placement sides agree. Investigate 34 top origin differences above 5 µm including shield boxes, connectors and split capacitors using their library centroids. U1 ODB 90° corresponds to placement 270°. Rear C75P is 0° versus 180° with pin 1 at (−193.218, 75.946) and pin 2 at (−194.132, 75.946). Those conventions alone do not demonstrate misplacement. SA and ODB are design views. Assembly photographs, polarity inspection and pick-machine programming remain open.

### 4. Controlled impedance · calculated screen

[Odd-mode solver](model/impedance.py) and [results](tables/impedance.csv) use a 2D electrostatic half-section with a virtual ground at the centerline and rectangular foil. Solve normalized capacitance in dielectric and air, then use twice 376.73 Ω divided by the geometric mean. Outer mask uses the nominal 0.4 mil coating and Dk 3.5. Compare to D100, 100 Ω ±10%.

| Section | width / gap mil | CAD Ω | 6 → 12 cells/mil Ω | sensitivity Ω |
|---|---|---:|---:|---:|
| Inner | 3.8 / 5 | 92.33 | 90.25 → 90.61 | 80.86–100.55 |
| Outer | 4 / 5 | 101.42 | 99.54 → 99.87 | 89.96–109.96 |

The sensitivity varies width by ±0.2 mil, gap oppositely by 0.2 mil, copper by ±10%, spacing oppositely by 10% and Dk by ±0.2 together. These are reviewer choices. [Route widths by layer](tables/routes.csv) and [gap lengths](tables/pairs.csv) show actual geometry. Launches, neckdowns, nearby pours, weave, roughness and dispersive loss require a supplier model. See LAY-016.

### 5. Differential pairs · partial

All 143 name-matched P/N pairs have equal hole counts. This set includes sense and analog nets outside D100. The coupling screen counts parallel overlaps above 5 µm at ≤0.15 mm edge gap, divided by positive-leg line length. SFP0 RX is 95% coupled, ADC A CH0 lane 0 about 92%, ADC_CLK 91% and the short CLK section 34%. The latter has only 1.279 mm at 0.127 mm spacing. The CAD 500 mil uncoupled limit needs actual pair membership and contiguous span checks. [FPGA pins](tables/fpga.csv) agree on 294/294 mapped labels after alias normalization. The timing RX clock AA4/AB4 reversal has documented logic compensation. Confirm loaded image, switch selection, connector perspective and end-to-end polarity with known patterns. See LAY-012/013/016.

### 6. Timing and matching · calculated screen

[45 spans](tables/paths.csv) include both reference clocks, ADC encode and 20 digital pairs, SFP0/1 and J7 via U15A–D with U16 on timing receive. Use 6.24 ps/mm for inner lines and used barrels, 5.6 ps/mm outer as a conservative screening value versus the solver's 5.16. Segment sums may include branches. ADC mean lane delay minus bank DCLK ranges from −22.24 to +64.01 ps. Maximum ADC digital intra-pair skew is 10.19 ps. BicepAdc.xdc uses a 2 ns clock and 0.35 ns input jitter setting. A 64 ps offset consumes 6.4% of a 1 ns DDR unit interval before other terms. SFP0 RX P/N differ by 6.93 ps. J7→B and J7→A average about 768 and 670 ps, respectively, before switch and cable effects.

[304 DAC paths](tables/dac_timing.csv) follow 19 pins per U3 through resistor arrays. The line graph joins endpoints within 12 µm, terminals within 60 µm and holes within 6 µm. Six two-pin sums substitute for incomplete line graphs. [224 data routes](tables/dac_skew.csv) differ from WRT by −220 ps at U3N.6 to +307 ps at U3D.2 and from CLK by −205 to +324 ps. Confirm data-valid windows for each programmed mode using package delays, loading, FPGA min/max timing, launch phase, receiver setup/hold, jitter and actual delay tap calibration. No closed timing or eye margin is claimed.

### 7. Return paths · partial

[Reference intersections](tables/references.csv) sweep routed line widths over neighboring negative planes, recording each cut and centerline loss. Antipads and overlapping cuts occur naturally. Do not sum them as independent discontinuities. L3/5/7 mostly see two grounds while L9 sees GND and split power. Other internal signal layers often see two split supplies. L18 faces the thermal ring. LAY-013 identifies the specific L9 crossings with an intact opposite ground. Verify return transfer through nearby decoupling at every power-reference change with extracted currents. Edge fields and connector returns remain open.

### 8. Crosstalk · partial

[Parallel runs](tables/parallel.csv) screen straight same-layer segments over 0.1 mm, normally below 0.5 mm gap. The extended search for ADC/input neighbors reaches 2 mm. Reciprocal pairs can repeat. Prioritize switching outputs and clock near VIN, then SYNC against PG (LAY-012/017). VIN6+ parallels VIN4+ on L3 at 1.458 mm for 1.602 mm against ADI's 2 mm recommendation. DIG_PWR_EN and APWR_EN overlap 109.9 mm on L11 at 0.305 mm gap, most relevant on startup edges. Quantitative NEXT/FEXT, broadside coupling through plane gaps, asynchronous activity and edge spectra need driver and stack models.

### 9. Vias and launches · partial

[5,126 barrels](tables/barrels.csv), [plane contacts](tables/plane_contacts.csv) and [5,035 estimated used spans](tables/transitions.csv) separate incidental surface lands from routed contacts. A pin centered within 20 µm counts as an endpoint. The GND neighbor metric requires L2/4/6/8 contacts. SFP0 RX transitions to L9 leave about 1.143 mm below, with nearby ground about 0.92–1.00 mm away. This is an electrical-length estimate using copper midplanes. Verify actual drill depth, antipads, connector models and any backdrill at the fab. The [four marginal contacts](tables/partial_contact.csv) require special attention under LAY-010. See also LAY-011/020.

### 10. DC power integrity · conditional model

J8.1/2 → F1A/B and D1A/B clamp nodes → U17A/B → R116A/B → R123A/B → 12VA/12VD. U19A/B sense the separate 20 mΩ inputs. R237 measures inverter input, R187 monitors AUX and R197A–F measure post-filter outputs. [Ten Kelvin pairs](tables/sense.csv) list pad 2 positive and pad 4 negative. Pour-only segments can have zero line length. Verify scales from isolated resistance or a known current step. The Full ML uses 25 mΩ R197 throughout. Treat any conflicting SD summary or driver assumption separately.

The [scenario table](tables/scenarios.csv) reuses the repository's C00 sheet model at fixed load shares, ideal commissioned links and nominal feedback. It scales the tap-to-endpoint copper by 1 + 0.00393 ΔT and holds the shunt fixed. Each row is a sensitivity study. The literal DNL build cannot deliver these loads. Full Loading currents remain unknown. Heat columns are stage-equivalent estimates at total current. Never add endpoint rows sharing a source.

| Stage and load | assumed A | tap V | endpoint V | endpoint with Cu +50 °C | R197 mW |
|---|---:|---:|---:|---:|---:|
| A U1 | 1.880 | 0.999 | 0.915 | 0.908 | 88.4 |
| B U1 | 0.568 | 1.794 | 1.777 | 1.776 | 8.1 |
| C U1 | 1.000 | 1.794 | 1.763 | 1.761 | 25.0 |
| D U33B | 1.490 | 3.509 | 3.463 | 3.461 | 55.5 |
| E U33C | 0.513 | 2.002 | 1.986 | 1.986 | 6.6 |
| F J6 | 1.500 | 5.289 | 5.239 | 5.236 | 56.3 |

On A, 158.75 / 7.874 squares × 0.50 mΩ/square gives 10.08 mΩ for one L14 stretch. The earlier 85% U1 / 15% FB6 model gives 15.834 versus 15.841 mΩ coarse for the loaded distribution section. The U29A switch region is less converged at 8.11 versus 9.19 mΩ. With the actual divider the nominal 0.970 V threshold is reached near 0.648 A. Removing only the shunt still leaves about 36.5 mV of copper loss at 1.88 A. See LAY-005/007. U33B/C nominal outputs of 3.315 and 1.800 V leave only about 148 and 186 mV headroom in these scenarios. Check dropout across actual current and temperature. U33A separately violates the VIN minimum.

The 15 December column study used rdsrv426 with outputs disabled. It reports 1.77191 A and 0.68731 A for A/B. Starting at U26 SENSE+ on A gives 0.97949 − 0.04430 − 0.02806 = 0.90713 V at U1 versus XADC 0.89551 V. The 11.6 mV residual remains unresolved, as does 8.9 mV on B. Ideal U26–U1 parallel GND is 0.409 mΩ, only 0.73 mV for 1.772 A in isolation. Simultaneous returns, solder, package, sensor offsets and timing are unmeasured here. No independent Full Loading mesh, current-density solution, individual barrel current or measured Full load sweep was available.

### 11. AC power integrity · geometry only

[371 pin-to-capacitor candidates](tables/bypass.csv) include both supply and signal pins sharing a net with a grounded capacitor. Distances are planar pad centers. L1 continuity flags and nearest via distances help identify indirect returns. For U1 the largest nearest offsets for 20 P1.0VD, 26 P1.8VD and 36 P3.3VD balls are about 7.11 mm at K8, 8.10 mm at AB18 and 14.85 mm at T16. M12 VCCADC to C42 is 21.21 mm. Include C43 to GNDADC about 21.53 mm away and both L7/L8 in a dedicated analog model. C42 is only 470 pF. U9 VREF and U33 split lands need separate treatment.

At the assumed A load, DC already exhausts the negative budget. After correction, use remaining local voltage margin divided by the actual step current as an impedance target. Measure at the package-side capacitor through the load spectrum. Include mounting and spreading inductance, shared vias, effective capacitance versus DC bias and temperature, ESR, feedback and package models. No resonant-frequency, stability or absolute noise pass follows from these distances. See LAY-007/015/018.

### 12. Switching regulators · six repeated stages and one inverter

Compare the [TI layout example](https://www.ti.com/lit/ds/symlink/tps62913.pdf#page=30) with [U29A](layout_viewer.html#LAY-015) and [54 measured capacitor paths](tables/bucks.csv). On-state current goes from C201 through VIN and SW to L11, the output bank and return. Off-state current freewheels via the low-side device. Their difference concentrates the fast loop at VIN/PGND. C201 is 10 µF nominal, 3.027 mm from VIN and 2.983 mm from PGND, both paths available on L1. The closest C203 is only 2.2 nF. Each PSNS has about 0.483 mm of dedicated routing. L11A/B/C/E are 2.2 µH and D/F 4.7 µH. Each pad 1 connects to SW. Confirm winding start against the actual reel.

VO pin 3 shares the pre-bead C190/C192–195 node. The grounded sides require a plane return. FB8 centers are 15.18 mm from the SW copper boundary, visually outside the illustrated near-switch region. TI's sketch supplies no dimensional keepout. Verify bead impedance at load. R200 senses after the bead, ahead of link and shunt. Treat ripple rejection and DC regulation separately. LAY-003–007/015 and LAY-P-002 apply.

For [U35](layout_viewer.html#U35), compare [Fig 5](https://www.analog.com/media/en/technical-documentation/data-sheets/ltm8003.pdf#page=22) with the actual inverter. VIN_FILT at C6 lies 3.251 mm from C236. Module local return is VOUT_RAW and system GND is the high side of the negative output. Model both input and output loops with those distinct references and both filter windings. The prior study estimates 10.8 mV copper and about 44 mV winding loss for 0.5 A to J6 alone. R237 is a 50 mΩ input shunt. Negative output current cannot be inferred directly from its reading.

### 13. Analog integrity · partial

Eight differential VIN pairs use two transitions per leg and 10.31–31.82 mm of planar features. VIN2 differs by 1.48 mm between legs. [Feedback geometry](tables/amplifier.csv) shows essentially continuous plane overlap at all 16 summing nodes. Check the four amplifier packages with the actual RC filters and connector source impedance. LAY-008/012/014 cover static controls, interchannel exposure and summing capacitance.

U9.C6 VREF has 13.677 mm of lines including 11.162 mm on L9 and two vias. C54/C55 are 1 µF and 0.1 µF, the nearer 7.386 mm away. R145 ties SENSE high, R65 is absent and R144 selects U20 through the R143 bias network. At 1.8 V input and 1 V reference, (1.8 − 1)/2700 − 1/7500 leaves roughly 163 µA with the AD9681 typical equivalent load. Check the ADR510 current floor and tolerance against the ADC external reference ceiling at all corners, including transient settling and noise.

Each U14 pin 6 is 1.646 mm from its 10 µF C110. Check effective capacitance and distribution to all R66 taps, particularly VREFC. [FSADJ](tables/fsadj.csv) covers 32 branches. Compare spurs, settling and full-scale gain between banks with matched loads, working through LAY-009/010. No detector noise allocation or Full acquisition data was supplied.

### 14. EMI and grounding · partial

GND has 2,161 drill centers on each principal sheet. L17 THERMAL_RING has 649 and extends around the perimeter on other layers. Check the three shield boxes, mounting hardware, J1 cage and cable shells with an enclosure bond map. The THJP1225AST1 thermal paths do not imply a DC ground bond. J8 D1 protection sits on the fused nodes before U17. Verify actual surge return, clamp voltage and cable inductance. U36 crosses shifted local supplies. Treat it as a functional interface until system insulation requirements and clearances are supplied. Measure common-mode cable currents and scan the L11, FB8, J7 and SFP regions for harmonics with timing and converter synchronization varied. LAY-002/013/015/017 identify coupling mechanisms. Emissions and immunity remain unmeasured.

### 15. Thermal · geometry and loss estimates

[72 IC and oscillator sites](tables/thermal.csv) count ground and negative-rail holes inside a 1.3 mm center radius. U8A–D have five GND holes each, U33A–C six, U15A–D and U16 four, U26/28 five. U31 exposed pad 13 is on N5.3VA with five nearby holes. Keep that connection in the heat-spreading model. The radius is a screen and excludes more distant spreading paths.

At 1.88 A, R197A alone dissipates 88 mW and 15 mΩ at L11A would add 53 mW before ripple and core losses. The potential eight-way PD contention adds up to 0.87 W in the idealized pack calculation. Compare historical XADC 42.94 °C and TMP451 remote/local 41.78/33.24 °C only under matching conditions. The added AUX DACs, airflow, shields, HS1 interface pressure, ambient, actual concurrent losses and junction limits require a thermal test with all outputs active after electrical closure. Log shunts, U29/L11, U35, U33 and FPGA against ambient. See LAY-008/011/019.

### 16. Manufacturing and assembly · hold

Drill inventory agrees with the NC summary at 5,126 plated and 18 nonplated. The 4,090 nominal 8 mil holes imply about 10.75:1 using the 2.184 mm stack excluding mask. A 0.4572 mm land on a 0.2032 mm bore leaves 127 µm nominal radial copper before process allowances. The representative GND boundary is 0.254 mm inside the profile on straight sections. Verify actual edge registration, finished sizes, fill, capping, annuli and hidden joints. LAY-010/011 apply.

[Top](tables/webs_23.csv) and [bottom](tables/webs_24.csv) web tables screen separate opening unions within 0.15 mm on-board. They exclude merged openings as distinct webs. Four top hits fall below 25.4 µm, all at [U21](layout_viewer.html#LAY-020). Compare [TI land pattern](https://www.ti.com/lit/ds/symlink/tlv803e.pdf#page=47) and [stencil](https://www.ti.com/lit/ds/symlink/tlv803e.pdf#page=48) at the same pin-1 orientation. The next modeled gap is 46.77 µm. No bottom candidate survived the profile filter. Confirm minimum dams, aperture area ratios, stencil thickness and registration with production CAM. The 10 omitted paste/mask arcs include fiducial detail.

Compare [TI U33 example](https://www.ti.com/lit/ds/symlink/tps7a96.pdf#page=47) to [split lands](layout_viewer.html#LAY-018) and [all three measurements](tables/ldos.csv). Nominal 10 µF capacitors have 1.831/2.397 mm input/output offsets and available L1 return paths. Check C222 effective output capacitance, 1–20 mΩ ESR and 2 nH loop criterion independently of the sense branch. C208 needs a separate bridge inspection. Check stencil balance at all DNL positions and package-specific handling, fiducials, finish, rework access and X-ray criteria before release.

### 17. Mechanical · 2D only

Profile spans (−297.942, −3.810) to (+3.810, 116.840) mm, 301.752 × 120.650 mm. J8.1 is at (−206.585, 95.690). J6.A1 at (−115.621, 2.032) and A2 one 1.27 mm pitch toward negative X establish mating orientation. Check all 400 contacts on the FEB mating view. Key P2 separately under LAY-002. Verify hole and slot tolerances, edge keepouts, insertion, standoff and screw contact to the thermal ring, shields, sink height, optics extraction and cable bend clearance with populated STEP and enclosure drawings. There is no independent 3D fit or tolerance signoff.

### 18. Testability · partial

[25 test locations](tables/access.csv) include TP7 GND, TP10A before the bead and TP9A after the shunt. The Full assembly test CSV lacks populated rows and the REP raises export limitations. Build a fixture list from verified accessible surfaces. The nearest ground bore at TP9A is 4.95 mm away and may be capped or covered. Confirm probing room with shields installed. [17 differential probe pairs](tables/probes.csv) retain the historical model currents and predicted source-minus-load readings. Scale only with the same current shares.

1. With power removed and external mates isolated, document serial, link map and rework. Check AUX isolation, P2.1 to 12VD, J6 pin 49, VREFC taps and split joints. Inspect U21 and obtain the lot records.
2. After electrical disposition, verify isolated converter polarities and setpoints, then compare gate inputs, SYNC, enables and PG during cold start and brownout. Capture INIT_B and configuration readiness. Confirm monitor addresses and scale before interpreting telemetry.
3. On a qualified commissioned assembly compare tap, separate shunt pads, TP9A and C77 under the same activity. The historic case predicts +27.2 mV from TP9A to C77. Measure source and load grounds separately. Compare local rail voltage at idle, acquisition and synchronized full output with the applicable limits, including fast excursions.
4. Check PD drops before enabling amplifier drive. Then verify ADC pattern margin, DAC settling, cable polarity and BER, followed by noise and thermal runs. Retain serial, firmware, configuration, load, ambient, instrument bandwidth and calibration with results. None of these tests was executed here.

### 19. Manufacturer layout compliance · partial

[Comparison matrix](layout_compliance.csv) contains 1,389 inventory records and 199 specific checks. Filter out INTAKE to see 52 scoped matches, 101 deviations and 46 indeterminate comparisons. Repeated components and subordinate criteria count separately. One issue can generate many rows. Authority distinguishes board rules, manufacturer limits, examples and reviewer screens. Every BOM and board object has an inventory row, including passive parts grouped for footprint and population checks. No qualification is implied for parts with only an inventory row.

Seven local document sets received visual figure checks. The [source index](sidecars/datasheet_index.json) distinguishes 11 PDFs reviewed locally from online text, access failures and unresolved identities. A complete comparison against every package, EVM, erratum and application note remains open. This includes oscillator, connector, magnetics, protection, flash, monitor, passive derating and actual lot documentation. Verify exact AMD grade limits against DS182 before acceptance. See the linked sources below for the specific decisions made here.

## Evidence guide

Repository sources relative to the Warm TDM root, keyed by SHA-256 in the manifest, are `docs/reference/bicep-fpga-loading.md` (BCL-01–09), `bicep-schematic-intake.md` (BCP-01/04), `bicep-fpga-pins.csv` and `bicep-c00-power/` in the same folder. The [power study](../bicep-c00-power/README.md) supplies the previous mesh, probe pairs, static current shares and historical comparison. Firmware checks use `WarmTdmConfig.vhd` and `BicepAdc.xdc`. The October FEB pin reference is `BICEP_COL_FEB.pdf` p2. No raw release is bundled.

- [TPS62913 · B · §8.2.2.2.6 and pp30–32 Fig 10-2](https://www.ti.com/lit/ds/symlink/tps62913.pdf)
- [TPS7A96 · A · §6.3 p5, p7, pp47–48 Fig 8-33](https://www.ti.com/lit/ds/symlink/tps7a96.pdf)
- [TPS25947 · C · pp62–64 Fig 8-23](https://www.ti.com/lit/ds/symlink/tps25947.pdf)
- [CDCLVC1104 · B · p14 Fig 14](https://www.ti.com/lit/ds/symlink/cdclvc1104.pdf)
- [TMP451 · A · pp32–33 Figs 45–46](https://www.ti.com/lit/ds/symlink/tmp451.pdf)
- [LTM8003 · E · p22 Fig 5](https://www.analog.com/media/en/technical-documentation/data-sheets/ltm8003.pdf)
- [AD9767 · G · p22 Figs 59–60](https://www.analog.com/media/en/technical-documentation/data-sheets/AD9763_9765_9767.pdf) · online text
- [AD9681 · D · pp21–22,38–39](https://www.analog.com/media/en/technical-documentation/data-sheets/AD9681.pdf) · online text
- [ADA4932 · F · pp8,26 Fig 66](https://www.analog.com/media/en/technical-documentation/data-sheets/ADA4932-1_4932-2.pdf) · online text
- [LTC6655 · J · p12](https://www.analog.com/media/en/technical-documentation/data-sheets/LTC6655-6655LN.pdf) · online text
- [LT3094 · B · pp18,26–27](https://www.analog.com/media/en/technical-documentation/data-sheets/lt3094.pdf) · online text
- [LTC4151 · F · p13 Fig 10](https://www.analog.com/media/en/technical-documentation/data-sheets/4151ff.pdf) · online text
- [SY58023 · 2007-08 · p2](https://ww1.microchip.com/downloads/en/DeviceDoc/sy58023u.pdf)
- [NB4N527S · 6 · p2](https://www.onsemi.com/pdf/datasheet/nb4n527s-d.pdf)
- [NC7S08 · 10 · p3](https://www.onsemi.com/pdf/datasheet/nc7s08-d.pdf)
- [UG907 · 2026.1 · Power Supply Settings](https://docs.amd.com/r/2026.1-English/ug907-vivado-power-analysis-optimization/Power-Supply-Settings) · online text
- [SN74LVC2G34 · K · identity unresolved](https://www.ti.com/lit/ds/symlink/sn74lvc2g34.pdf)
- [TLV803E · J · DPW0005A PDF pp47–48](https://www.ti.com/lit/ds/symlink/tlv803e.pdf)

[Review files and scope](README.md) · [Machine-readable findings](sidecars/layout_findings.json)
