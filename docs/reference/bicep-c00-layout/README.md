# BICEP C00 carrier layout review

**15 December 2026 · 261-704-03-C00 · A.3 Full Loading · 6 November release**

The [full report](layout_review.md) covers the carrier through its mating
interfaces, including all 16 dual DACs. The recommendation to hold the
release applies to the exported population and to units whose loading has
yet to be verified.

**For boards already powered up**, start with the
[C00 loading corrections](../bicep-fpga-loading.md#modification-1-removals-due-to-the-wrong-bom).
Both critical findings have documented rework. The Full Loading export
omits R189 but still lists R194 and R260. The
[board tracker](https://confluence.slac.stanford.edu/pages/viewpage.action?pageId=747619080)
records which units received the changes. The [power study](../bicep-c00-power/README.md)
describes a separate column-board capture with the DAC outputs disabled.

## Using the review

- Open the [23-page PDF](layout_review.pdf) for printing or offline reading.
  The board map and clickable finding index are on page 2. Page 13 links
  to all 19 review areas.
- Read the [20 findings](layout_open_findings.md) or the
  [19-section assessment](layout_review.md#coverage-and-calculations) on GitHub.
- From a local checkout, open [layout_review.html](layout_review.html) in
  a browser. Select a finding to see its location and layers in the
  [offline viewer](layout_viewer.html). The viewer also accepts searches
  such as `R194`, `U1.J9` and `VREFC`. GitHub displays HTML as source.
- Compare the [population](tables/population.csv) and
  [per-instance checks](layout_compliance.csv). The [evidence tables](tables/)
  include the [release DRC](tables/drc.csv), [ERC](tables/erc.csv),
  [power scenarios](tables/scenarios.csv) and [DAC timing](tables/dac_timing.csv).
- The [manifest](sidecars/layout_manifest.json) records input hashes, the
  repository revision used for supporting evidence, analysis assumptions and
  file hashes relative to this folder. The [source index](sidecars/datasheet_index.json)
  records manufacturer URLs and the exact PDF hashes where available.
  External documents require network access.

## Saving future reviews

Keep dated PCB reviews under `docs/reference/` beside the relevant board
study. Identify the board, revision, variant and release in the entry point.
Keep the report, viewer, supporting tables and provenance together so
relative links work after checkout. Preserve finding IDs across revisions.
Use `runs/` for local processing, private design inputs, vendor downloads,
temporary geometry, environments and distribution ZIPs.

This folder preserves the review results. Re-extracting the layout requires
the original design release. The [impedance calculation](model/impedance.py)
can run independently with NumPy and SciPy. It writes CSV to standard output
for comparison with [the recorded results](tables/impedance.csv).
