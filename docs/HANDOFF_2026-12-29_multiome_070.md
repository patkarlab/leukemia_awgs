# Handoff: SPARSH multiome 0.7.0, 29 Dec 2026

It closes `docs/multiome_pin/PIN_0.7.0.md` (branch `design/report-layout`, 7f4d8b1), points 1 to 19, which replaced part B of
round 6. `docs/HANDOFF_2026-12-29_round5.md` holds the state before it, `docs/HANDOFF_2026-12-29_v0.2.0.md` that of the release.
The rules, the user's decisions, the working procedure and the paths are in `docs/HANDOFF_2026-12-27_report_phase.md`,
sections 2 to 5, and stay in force; the known results that must hold are in
`docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls and which readings are true is for the user to
judge. No validation sample sheet was asked for.

## 1. State

| What | Where |
|---|---|
| `main` | 16625d3, closed, not touched |
| `develop/v0.3` | 780fc6f (the pin, points 1 to 3) / 4e3c1f3 (signatures, points 8 to 10) / 05f3751 (expression, CD66c, the strict reader, points 4 to 7, 11, 12) / this note |
| Tool | tag v0.7.0, 90ce33c7c99aa7da1802c3a0d974cf02a18d4618, its clone and weights by checksum in `assets/sparsh_multiome_pin.tsv` |

Each commit: all test files pass (146 at the last), lint 101 files without error, stub run 334 tasks, both stored replays of the legacy
panels identical, scan zero. The clone of 0.6.8 stays until the user has accepted this.

## 2. What the tool is given

The reads outside the targets stay the main input. All reads go in as the second alignment, for the signatures the block of the panel
names (`multiome_second_alignment_signatures`; now the Jung 2015 score alone). Everything else the tool reads comes
from the main input.

## 3. What the report does now

- **Predicted expression.** A gene is marked where the tool marks it (`expr[].abn` of its file of figures) and nowhere else, and
  only where the tool says that it assessed the case (`expression_reference.status`). Reference named: lineage, blast level as the
  tool names it, number of cases. Else one line: "Gene expression: not assessable in this lineage by this method.", and the
  columns of the comparison are in no table, filter or final report. An empty cell reads "not assessed". No lineage is named in code.
- **The three columns of the wrong reference** (`ref_mean_log2_tpm1`, `log2fc_vs_ref`, `zscore_vs_ref`) are never shown. The rules
  `never` and `assessed` of `assets/report_tool_rows.tsv` say so; the manifest names them (`columns_not_shown`).
- **Jung 2015** says "Read from all reads, those on the targets too." with the count, on the tab and in the final report.
- **The word of the tool** (`category_word`) has to be the word the report reads, else the builder stops.
- **High, average, low of a place** stay, at the user's decision, with the sentence that the word is this report's and not a tested cutoff.
- **CD66c** is not shown.
- From 0.7.0 on a file without `expression_reference` or a `lineage_*` field stops the builder. A mark on a gene the tool does not
  say it assessed stops it too.

Two things to know:

1. The heat map of an expression signature shows each of its genes among the reference cases of that signature. That is part of the
   signature and stands on the tool's own page too; it is not the comparison of point 5, and it stays, in every lineage in which the
   signature is assessed.
2. KMT2A-r B-ALL axis in acute myeloid leukaemia: 0.7.0 now draws lines one standard deviation either side. The tool still gives no
   word, so the report still says "No cutoff" (a row of `report_signature_words.tsv`).

## 4. The comparison with 0.6.8, on the same input

Full tables of the three cases, 0.6.8 against 0.7.0 (points 13 to 15). **Nothing differs beyond what the file expects.**

Identical: class, family, lineage, tier and probability; the marrow panel; the methylation sites of the main input; the
markers; every signature but Jung 2015, with word, score and percentile; the predicted expression values.

Different, as expected: Jung 2015; the three old columns against the six new ones; the scores of the outside classifiers and their input;
versions, checksums, times; pictures and pages. The page of the tool has new reference data for the KMT2A-r B-ALL axis; its score and
percentile are the same. The tool also leaves two new files beside its results: the sites of the second alignment and a small folder `second_bam_staging`.

### Jung 2015

| Case | 0.6.8, outside the targets | 0.7.0, all reads | Read by the tool |
|---|---|---|---|
| B-lymphoblastic | -5.85, 58 of 78 regions | **-6.77, 78 of 78** | not assessed in this lineage |
| Acute myeloid | -4.25, 55 of 78 | **-4.16, 75 of 78** | High / High, as before |
| Mixed phenotype | -6.37, 58 of 78 | **-7.23, 78 of 78** | not assessed in this lineage |

These are the scores expected in the file and those measured in round 5.

### The outside classifiers

0.6.8 handed them uncorrected values. **No call changed**; the scores did:

| Case | Classifier | 0.6.8 | 0.7.0 |
|---|---|---|---|
| B-lymphoblastic | ALLCatchR2, ZNF384 | 0.95, high confidence | 0.90, high confidence; second BCR::ABL1-like 0.05 |
| | MD-ALL, ZNF384 | 1.00 | 1.00 |
| Acute myeloid | AMLmapR, AML.MRC.4 | margin 0.573 | margin 0.591 |
| Mixed phenotype | AMLmapR, CEBPA | margin -0.001 | margin 0.035 |
| | ALLCatchR2, lineage unclassified | B 0.35, T 0.65 | B 0.36, T 0.64 |
| | ALLCatchR2, B-ALL KMT2A candidate | 0.55 | 0.55 |
| | ALLCatchR2, T-ALL C8 (BCL11B) | same | same |
| | MD-ALL, ZNF384 by PhenoGraph; SVM unclassified | 1.00; 0.45 | 1.00; 0.45, third vote PAX5alt 0.09 now Hyperdiploid 0.09 |

### Time

1,425 s for the three cases against 1,339 s with 0.6.8. In one case each: 1,372 / 920 / 1,208 s.

## 5. The three reports, built again

From 05f3751, by resuming the timed run under the guard: 205 s, exit 0. Only the pages for IGV, the checks, the
versions, the index and the reports ran. **No alignment, no caller, no classifier and no run of SPARSH**: the results of 0.7.0 are those of
the comparison run, taken from the same work folder, and equal it file for file.

- **16 of 16 known results hold**, line for line as before. Checks: 135 passed, 0 failed in each report; check_report passed in each.
- Tables of the reports that differ from the ones before: the expression columns, the Jung 2015 value, the row of CD66c, score and detail
  of the outside classifiers, and the version, check and file lists. Every other table is the same cell for cell.
- In the pages for IGV only the time stamp inside the packed part differs. No file is gone; the new ones are the two of section 4.
- Each report was opened in a browser, all ten tabs, without an error and without a request to any host, and its final report
  printed to PDF with rows of every part, every signature and every drawing:
  - acute myeloid: 24 genes marked higher, none lower, with the reference named; Jung 2015 with "Read from all reads" and 75 of 78 regions;
    the two signatures read from their place say so in print;
  - B-lymphoblastic and mixed phenotype: the one line, and no z value and no mark of a gene in the page, the tables, the data files or the print;
  - CD66c in no table, drawing or print. The tool's own page (`expr_report.html`), copied as it is, still names it.
- Uploaded once, as permitted: `leukemia_reports_v7.zip`, 695,263,831 bytes, private folder (the owner alone), md5
  4e4fa0a9193e3c1a2d19f4a111da5da6 on both sides. The local copy is deleted. **The leave is used up.**
- The reports before it lie in `report_before_v10/` of the run, the add-on folder of 0.6.8 in `addons_sparsh_multiome_before_v10/`.
  The work folder of the run and the alignments of the normals stay as they are.

## 6. Open

1. **Accepted on 30 Dec 2026.** The clone of 0.6.8 with its weights, the add-on folder before the move and the reports before it were then deleted, as asked.
2. **The mixed phenotype and the CEBPA call of AMLmapR.** Its margin lies near zero in both versions; the call is not a reading of this report.
3. **Age.** With an age in the sample sheet one reading of each signature would stand instead of two.
4. Two new plans stand on `design/report-layout` (3fbdcdf): the speed work (`docs/speed/WORK.md`) and a second trial of Wakhan
   (`docs/copy_number_trials/WAKHAN_TRIAL_2.md`). Neither is begun; both wait for the user's word.
