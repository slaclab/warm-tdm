# BICEP C00 carrier power distribution

**15 December 2026 · 261-704-03-C00 · A.3 column assembly**

At an indicated 1.772 A, the 1.0VD shunt drops **44.3 mV** and the supply
copper from the shunt to the FPGA accounts for another **28.1 mV** in the
model. The remaining **11.6 mV** between the predicted FPGA pad voltage
and XADC is unresolved. The 1.8VD comparison leaves a similar 8.9 mV.
Measure both local supplies and the ground offset before choosing a new
setpoint or shunt. The study ends at the carrier pads, including J6.

- [Nine-page report](C00-power-distribution.pdf) covers plane maps, filter
  details, component data links, load assumptions and measurement points.
- [Offline viewer](C00-viewer.html) contains 187 layer views of 86 nets.
  Open the file locally in a browser. Select a net and layer, click a load
  row to locate a pad or change amperes to scale a fixed current split.
  Unmonitored paths start at 1 A for comparison. Each net starts at zero loss.
- [Probe guide](C00-probe-guide.png) and [17 probe pairs](probes.csv)
  give pin numbers, layer, coordinates and predicted differential readings.
  The expected readings are model results. Bench confirmation remains open
  under [BICEP qualification](https://github.com/slaclab/warm-tdm/issues/111).

## First voltage, current and power readings

The board on rdsrv426 had a column FEB and simple load board attached.
Analog power was on, rail-good read `0x7ff`, the DACs were ready and their
outputs were disabled. Six explicit reads between 15:38:05 and 15:38:15 PST
supply the [rail means and ranges](rail-comparison.csv). XADC averaged
42.94 °C, TMP451 remote 41.78 °C and TMP451 local 33.24 °C. A separate
polling run logged ten snapshots and eleven callbacks on each of 30 links.
Those samples are excluded from the means.

The board reported `BicepK325ColumnInt10G`, Vivado 2024.1, firmware
`ba8b14ef24155c6ca1959b34dffb7602b54bca54`. That commit pins SURF
`3f63469092ed363a2725fb51bd88f759b46f3942`. The client reported Rogue
`v6.17.0-4-g6f68bd670`. The capture predates the LTC4151 label correction
in `7eb96a1f`. The original software labels inherited the Rev1 input
assignment. The table below uses the C00 wiring and 7-bit addresses
from the [schematic and strap review](../bicep-schematic-intake.md#bcp-04-input-power-monitor-addressing-needs-current-population-confirmation).

### Input power balance

The two 12 V inputs supplied **19.386 W** with DAC outputs disabled.
The eight PAC1954 channels accounted for **17.767 W** at their sense
points, leaving **1.619 W** for conversion losses and unmonitored loads.
This is a baseline for the attached column FEB and simple load board.

| Input | LTC4151 | Voltage | Current | Power | Monitored branches | Sum | Difference |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: |
| J8.1 12VA | U19A, 0x6F | 11.829 V | 1.070 A | 12.657 W | 3.5VA, 2.0VA, 5.3VA, inverter input | 11.943 W | 0.714 W |
| J8.2 12VD | U19B, 0x6A | 11.808 V | 0.570 A | 6.729 W | 1.0VD, 1.8VD, 3.3VD, AUX | 5.824 W | 0.905 W |

Each downstream LDO is already included through its supply. R237 measures
the inverter's **12 V input**. Its −5.3 V output current remains unknown.
Counting the output again would inflate the analog sum.

### Rail readings at the shunts

The PAC1954 measures bus voltage at SENSE+ and the drop across the shunt.
Subtracting the drop gives the estimated voltage at SENSE−, before the
remaining copper path to the load. Current and power depend on the assumed
shunt resistance. Each column is a six-sample mean. Totals use unrounded
readings.

| Path | Monitor | Bus (V) | Shunt drop (mV) | Est. SENSE− (V) | Current (A) | Power (W) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1.0VD | U26 | 0.97949 | 44.30 | 0.93519 | 1.772 | 1.734 |
| 1.8VD | U26 | 1.79272 | 17.18 | 1.77554 | 0.687 | 1.232 |
| 3.3VD | U26 | 3.32739 | 20.96 | 3.30644 | 0.838 | 2.789 |
| AUX 3.3 V | U26 | 3.30697 | 0.53 | 3.30644 | 0.021 | 0.070 |
| 3.5VA | U28 | 3.51611 | 12.70 | 3.50341 | 0.508 | 1.786 |
| 2.0VA | U28 | 1.99105 | 11.70 | 1.97935 | 0.468 | 0.931 |
| 5.3VA | U28 | 5.46248 | 19.35 | 5.44313 | 0.774 | 4.227 |
| Inverter input | U28 | 11.73429 | 21.30 | 11.71299 | 0.426 | 4.999 |

At the FPGA, XADC averaged **0.89551 V VCCINT**, **0.89673 V VCCBRAM**
and **1.76514 V VCCAUX**. Both core readings were near 0.896 V while
rail-good indicated all rails were up. The [voltage-drop comparison](#where-voltage-is-lost)
separates the shunt drop from the estimated delivery loss.

### Shunt values and load estimates

The column BOM lists WSK2512R0250DEA at R197A–F and R187 (25 mΩ),
R237 at 50 mΩ and the input pair R116A/B at 20 mΩ. These are the software
assumptions. The schematic p10 table differs on R197A/B/E (10/50/50 mΩ).
At the measured 44.30 mV, interpreting R197A as 10 mΩ would imply 4.43 A.
Even halving the calculated 1.8VD power for a 50 mΩ R197B would then give
about 7.81 W of digital branches against 6.73 W in. That combination is
implausible under this routing. The balance cannot establish each installed
value. Use a known current change with a Kelvin reading or an independent
resistance measurement on an isolated, unpowered part.

A physical replacement is a different calculation. At unchanged 1.772 A,
10 mΩ would lose 17.7 mV and 5 mΩ would lose 8.9 mV. Either changes
the monitor scale and available sense signal. The existing drop scales with
load, so compensating the entire idle loss with a fixed 1.08 V setting
could leave too much voltage at light load. No rework or setpoint change
was made as part of this study.

The indicated 1.8VD current exceeds the C00 design estimate (0.687 versus
0.568 A). The routed `BicepColumnBoard_power_routed.rpt` §1.2 from Vivado
2024.1 estimated VCCINT 2.661 A, VCCBRAM 0.064 A and MGTAVCC 0.354 A.
Their 3.079 A sum also differs from the measured idle 1.0VD load. Vivado
reported low confidence. Its activity assumptions and the design estimates
serve different purposes from an idle measurement.

## Where voltage is lost

The six bucks share the path U29 → L11 → FB8 → R239 → R197. The 0.254 mm
switch trace and the taper to a 0.762 mm edge at FB8 occur inside the
feedback loop. R200 picks up the voltage on the FB8 output net and feeds
U29 pin 9. The slender 0.203 mm sense branch carries divider current.
The pour beside the shunt's Kelvin pad narrows to 1.118 mm. On channel A,
FB8 output to R197 input costs about 7.2 mV in copper, of which about
6.4 mV falls after the feedback pickup. Add the actual R239 link and
joint loss separately. The model assumes the [modification 3 links](../bicep-fpga-loading.md#modification-3-missing-links-due-to-the-wrong-bom)
despite the DNL markings in the assembly export.

| Supply and endpoint | Mean A | Feedback to shunt copper, mV | Shunt, mV | Shunt to endpoint copper, mV | Sum, mV |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.0VD → U1 | 1.772 | 6.4 | 44.3 | 28.1 | 78.7 |
| 1.8VD → U1 | 0.687 | 2.5 | 17.2 | 1.5 | 21.1 |
| 3.3VD → U1 | 0.838 | 3.0 | 21.0 | 2.4 | 26.3 |
| 3.5VA → U33B | 0.508 | 1.8 | 12.7 | 1.3 | 15.8 |
| 2.0VA → U33C | 0.468 | 1.7 | 11.7 | 1.2 | 14.5 |
| 5.3VA → J6 | 0.774 | 2.8 | 19.3 | 3.8 | 25.9 |

Sums use unrounded values. [Per-endpoint budgets](buck-budget.csv) include
an alternative at each design current. The feedback-to-shunt column
overlaps the FB8-to-R239 and R239-to-R197 columns. Start at the PAC
SENSE+ voltage for the comparison below and subtract only losses downstream.

| Supply | PAC bus | Sense drop | Estimated SENSE− | Modeled U1 | XADC | Residual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0VD | 0.97949 V | 44.30 mV | 0.93519 V | 0.90713 V | 0.89551 V | 11.6 mV |
| 1.8VD | 1.79272 V | 17.18 mV | 1.77554 V | 1.77408 V | 1.76514 V | 8.9 mV |

The shared [ground estimate](ground.csv) is 0.41 mΩ between the U26 and
U1 regions with the four ground sheets in ideal parallel. Injecting 1.772 A
there would give 0.73 mV. Actual simultaneous returns, contact and package
losses and monitor errors remain unknown.

### Other routes worth checking

- Layer 14 carries 1.0VD and layer 16 carries 1.2V MGT. Each has a
  158.75 × 7.874 mm straight run. At 0.50 mΩ per square that portion alone
  contributes 10.1 mΩ. The complete MGT path costs 2.9 mV at Vivado's
  180 mA estimate. The [U33A input margin](../bicep-fpga-loading.md#mgt-ldo-output-setting-and-the-reported-14-v-observation)
  is a separate issue.
- The inverter input narrows to 0.635 mm. The −5.3VA route to J6 on layer
  10 includes a 28.6 × 2.794 mm neck. U35 to J6 copper would cost 10.8 mV
  at 0.5 A to J6 alone. The L15 and L16 windings could contribute about
  44 mV at typical DC resistance in that example.
- The FPGA XADC supply and return each run about 23 mm on 0.203 mm traces
  on layer 15. Their combined 227 mΩ costs about 4.8 mV at the estimated
  21 mA, before L7 and L8. The separate SFP feeds lose about 1.2 mV in
  copper at 100 mA per feed, while the specified maximum winding
  resistance would allow 200 mV. See the component sources on report p9.

## Differential checks

Log the matching current at each measurement. Use the same load state for
comparisons and avoid bridging neighboring pads. The diagram shows top-side
locations for the core checks.

![C00 core supply and ground probe locations](C00-probe-guide.png)

1. Measure FB8A.2 to R197A.1 and R239A.1 to R239A.2 separately. Subtract
   the link reading to compare with 7.2 mV of copper. Each extra milliohm
   in the link and joints costs 1.77 mV at this load.
2. Compare R197A.2 to R197A.4 with the 44.3 mV PAC sense reading.
3. Compare TP9A to C77.1 with 27.2 mV and TP9B to C90.1 with 1.1 mV.
   The test pads span slightly less of the route than the full pad-to-U1
   budget. The earlier plane-only estimate of 26.9 mV used via clusters.
4. Measure across C77 and C90 for the local supplies. Compare C77.2 and
   C90.2 separately against C185.1 near U26 to isolate ground offsets.
   Differences still present at the local capacitors need separate
   investigation from differences seen only by the FPGA.

## Layout intake and reproduction

The first ZIP, `Gerber for BICEP_FPGA_BOARD_C00.PcbDoc.zip`, supplied
paste, profile and drills. It did not identify routed copper. The complete
release was `BICEP FPGA_BOARD_C00-Releasing after assigning the Schematics for all variants in Assembly OutJobs-(src,fab,asm).zip`.
SHA-256 is
`f1242c65784b26a2201c745f8d90675c351e2cb562caeb41474fc0e22093ba2a`.

Use the 2026-11-06 fabrication tree `ODB/odb`, step `pcb`, and the
**COLUMN STANDARD LOADING** BOM among the four A.3 variants. The matrix
identifies nine positive signal layers and nine negative planes. Layers
2/4/6/8 are ground, 10/12/14/16 carry split supplies and 17 is the thermal
ring. Coordinates are in mm viewed from above. Match EDA net and layer IDs
to component pins, ordered features and plated holes. On negative layers,
subtract plane boundaries and antipads and seed the resulting islands from
connected holes. The [model](model/copper.py) is specific to this export.

The solver uses nominal 35 µm outer and plane copper, 17.5 µm inner signal
copper and 25.4 µm via walls at 25 °C. It approximates rounded rectangles,
joins same-net terminal pins and treats the central 54% of each pad's
width and height as a contact. The [net table](nets.csv) compares two
mesh sizes. The 1.0VD result changes by less than 1%. Varying the contact
fraction from 36% to 76% gives 6.1–6.6 mV from the channel A feedback tap
to R197A. **VREFC is provisional** because four drill centers fall within
a plane split clearance and only partially contact the modeled island.

The [terminal table](terminals.csv) records current shares, endpoint drops
per total ampere and single-load alternatives. The 1.0VD split is 85% U1
and 15% FB6. The 1.8VD split is 70/26/3/1% for U1/U33A/L7/L9. Input rails
use approximate power shares. Other multi-load paths use equal shares per
listed device. These assumptions do not establish transient or thermal
margin. The viewer uses quantized images. Use the CSVs for numerical work.

To regenerate the five calculated tables, run from the repository root
with Python 3.11+, NumPy, SciPy and Matplotlib. Use a fresh output directory.
The original release and raw measurement logs stay outside version control.
The scripts use the recorded means and check the release hash before solving.

```sh
export C00_ZIP="/path/to/original-release.zip"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
model="$PWD/docs/reference/bicep-c00-power/model"
mkdir -p runs
cd "$(mktemp -d "$PWD/runs/c00-replay.XXXXXX")"
python "$model/copper.py" base
python "$model/copper.py" fine
python "$model/ground.py"
python "$model/sensitivity.py"
python "$model/tables.py"
```

Compare `nets.csv`, `terminals.csv`, `ground.csv`, `buck-budget.csv` and
`probes.csv` with this directory. The sensitivity run also writes
`sensitivity.json`. The PDF and standalone viewer preserve the dated
presentation separately from the numerical replay.
