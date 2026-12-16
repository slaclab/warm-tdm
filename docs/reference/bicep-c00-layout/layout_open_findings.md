# Full Loading · unresolved items

[Decision and evidence](layout_review.md) · 20 items were open against the A.3 release on 15 December 2026. Selecting an ID opens the board view.

For existing boards, check the [documented rework](../bicep-fpga-loading.md#modification-1-removals-due-to-the-wrong-bom) for R189, R194 and R260.

| ID | Severity | Issue | First references |
|---|---|---|---|
| [LAY-001](layout_viewer.html#LAY-001) | Critical | R191 and R194 short the auxiliary supply | R191, R194, U28 |
| [LAY-002](layout_viewer.html#LAY-002) | Critical | The external connector can present 12VD on the 3.5 V position | R260, P2, R262 |
| [LAY-003](layout_viewer.html#LAY-003) | High | Startup dividers cannot deliver the required enable levels | U30A, U30B, R203A |
| [LAY-004](layout_viewer.html#LAY-004) | High | DNL links interrupt all six bucks and the negative supply | R239A, R197A, R251 |
| [LAY-005](layout_viewer.html#LAY-005) | High | The C divider programs about 1.79 V for P3.3VD | R200C, R202C, U29C |
| [LAY-006](layout_viewer.html#LAY-006) | High | U33A is fed below the TPS7A96 operating minimum | U33A, C221A, C222A |
| [LAY-007](layout_viewer.html#LAY-007) | High | The core rail has very little tolerance for downstream loss | R197A, R239A, TP9A |
| [LAY-008](layout_viewer.html#LAY-008) | High | Eight amplifier controls are strapped to the powered rail | U8A, R54A, R55A |
| [LAY-009](layout_viewer.html#LAY-009) | High | FSADJ capacitors are 1,000 times smaller than ADI specifies | U3M, C70M, C71M |
| [LAY-010](layout_viewer.html#LAY-010) | High | Four VREFC drill centers fall inside the L12 split clearance | R66I, R66J, R66K |
| [LAY-011](layout_viewer.html#LAY-011) | High | Via-in-pad processing needs fabrication evidence | U1, U9, J6 |
| [LAY-020](layout_viewer.html#LAY-020) | High | U21 mask webs fall below the board rule | U21 |
| [LAY-012](layout_viewer.html#LAY-012) | Medium | U9 clock and input vias are close to switching outputs | U9, C50, C51 |
| [LAY-013](layout_viewer.html#LAY-013) | Medium | Both sides of the ADC corridor have different return conditions | U9 |
| [LAY-014](layout_viewer.html#LAY-014) | Medium | Ground copper remains under all 16 amplifier summing nets | U8A, R47A, R49A |
| [LAY-015](layout_viewer.html#LAY-015) | Medium | Buck output returns require a plane transition | U29A, C201A, C203A |
| [LAY-016](layout_viewer.html#LAY-016) | Medium | Inner differential geometry has little low-side impedance margin | U9 |
| [LAY-017](layout_viewer.html#LAY-017) | Medium | Synchronization runs alongside high-impedance status lines | U11 |
| [LAY-018](layout_viewer.html#LAY-018) | Medium | Split output lands rely on the capacitor termination | C222A, U33A, C208 |
| [LAY-019](layout_viewer.html#LAY-019) | Low | TMP451 diode traces are narrower than recommended | U7, U1 |
