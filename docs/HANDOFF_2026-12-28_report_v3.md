# Handoff of the third round of the report, 28 Dec 2026

It closes `docs/layout_drawing/v3/WORK.md` (branch `design/report-layout`, 9266c2d), parts A to G and F2,
items 1 to 32. `docs/HANDOFF_2026-12-28_report_v2.md` holds the state before it. The rules, the user's
decisions, the working procedure and the paths are in `docs/HANDOFF_2026-12-27_report_phase.md`, sections 2
to 5, and stay in force; the known results that must hold are in
`docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls are true is for the user to judge. No
validation sample sheet was asked for.

## 1. State

Branch `overhaul/v0.2`. The code of the three reports is b1a982e. `main` is untouched at d819ba6.

At b1a982e: 133 of 133 test files pass, lint 101 files without error, stub run 334 tasks, both stored
replays of the legacy panels identical (4 files), panel gates 0 open findings (23 accepted exceptions), code
symbols 6 hits against a ceiling of 6.

| Commit | Part | What |
|---|---|---|
| 3c357b0 | A | copies of a gene follow the chosen hypothesis; what a drug result may say |
| f89914e | B | one bar of filters for the tabs Genes and Variants, virtual panels, tablets of the services |
| 7d895ea | C | the tablets under a small variant of the final report |
| 7f29aa1 | D | one depth axis for chromosome, gene and exons |
| 29c9a4b | E | the pictures of the methylation tool, drawn by the report |
| a7a869c | F | the reader sets the order of the final report |
| b1a982e | F2 | the reader chooses which sources are printed |

## 2. Where things are set

| What | Table |
|---|---|
| Virtual panels | `panel_virtual_panels.tsv` |
| Bar of filters | `report_filter_bar.tsv` |
| Tablets: their sources, and the starting set of the final report (column `final`) | `report_tablets.tsv` |
| Tablets: how a value reads, its colour, its side (column `says`), its limits | `report_tablet_rules.tsv` |
| Parts of the final report, and below which part a drawing starts (column `drawings`) | `report_final_sections.tsv` |
| Pictures of the methylation tool | `report_tool_pictures.tsv`, `report_flow_plots.tsv` |
| Depth axis, colours, limits of drawings | `report_drawing_rules.tsv` |

**The final report.** The page in the browser (`report_sheet.js`) and the command line (`final_sheet.py`) are
twins; `tests/test_report_sheet.py` holds them equal node for node, with an order and with chosen tablets
too. A saved selection holds `order` and `tablets` only where the reader chose; without them it loads with
the standard order and the starting set.

- The genome strip stays inside the copy number section until the reader moves it out.
- The genes named under the karyotype are no rows and cannot be moved singly.
- "Starting set" and "All" set the switches of a part. A choice made for one variant stays.
- A tablet switched on that has no record is not printed; the small print names it under "no record".

**The pictures of the methylation tool** are read from the tool's page at 0.6.5 through one reader
(`tool_pictures.py`), under the key names of the figures file of 0.6.8. When the pin moves, the reader finds
`*.json` or `*.json.gz` before the page. No key was missing at 0.6.5. The flow plots draw the values the tool
gives and no simulated cells. What the tool says of blasts is not read.

**Limits of REVEL** are 0.644 and 0.290 (Pejaver 2022, PMID 36413997). The drawing had 0.7 and 0.4 without a
source.

## 3. The three reports

Built again at b1a982e under the guard: 211 s, exit 0. Ran: entries, pages for IGV, reports, checks, code
symbols, versions, page of the run. No alignment, caller, classifier or multiome run. Beside the entries and
those pages every published file is the same byte for byte (alignments not compared). 16 of 16 known results
hold, line for line as before. Checks: 135 passed, 0 failed in each. The reports before it lie in
`report_before_v5/` of the run.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| Small variants PASS, all / starting view | 126 / 22 | 153 / 28 | 136 / 36 |
| Driver genes, 2 callers, 5 reads, synonymous hidden | **3** | **7** | **8** |
| Pharmacogenomics before: finding / common allele / no variant / not assessed | 6 / 5 / 13 / 18 | 4 / 5 / 15 / 18 | 5 / 5 / 15 / 17 |
| Now: finding / other genotype / common allele / no variant / not assessed | 4 / 2 / 5 / 13 / 18 | 3 / 2 / 4 / 15 / 18 | 4 / 3 / 3 / 15 / 17 |
| Signatures of the methylation tool that apply to the lineage | 1 | 12 | none, the page says so |

**What A1 changed (copies of a gene).** In the mixed phenotype sample 24 to 33 genes, by hypothesis, read as
neutral although their chromosome is lost; they now read as lost. In the other two no gene contradicted its
chromosome; in the acute myeloid sample a hypothesis without a purity now says "not assessed".

**What A4 changed (drug results).** An entry is a finding only where the genotype is the one the sentence is
made for. No longer a finding: ATIC and FPGS (B-lymphoblastic), FPGS (acute myeloid), ATIC (mixed phenotype).
No longer a common allele but "other genotype": BCL2L11 (acute myeloid, mixed phenotype), ABCC4 (mixed
phenotype).

The one permitted upload is made: `leukemia_reports_new_layout_v4.zip`, private folder, checksum equal, local
copies deleted. No other patient file leaves the server.

## 4. Open for the user

1. Four phenotypes have no sentence in the table of the drug entries and say so: G6PD Deficient with CNSHA,
   G6PD Variable, CYP2C19 Likely Intermediate Metabolizer, CYP2C19 Likely Poor Metabolizer.
2. The side of a value (column `says`) is a proposal: a hotspot and a high prediction score count as "for", a
   low prediction score and a frequency of 1 % or more as "against", SpliceAI as neither. It decides only when
   the screen warns of a source that is left out.
3. When the pin of the multiome tool moves: switch on the step of the reads outside the targets
   (`docs/HANDOFF_2026-12-28_report_v2.md`, section 9).

## 5. Slips

- One look at raw records of the multiome page showed a stated blast level in the output of the session. It is
  in no file and no commit. The reader now drops those fields.
- One command printed the scratch labels in the output of the session. They are in no file and no commit.

## 6. What comes next

The trial of Wakhan, `docs/copy_number_trials/WAKHAN_TRIAL.md` (branch `design/report-layout`, a6ebec7),
beside the pipeline. Its result goes to `docs/copy_number_trials/WAKHAN_RESULT.md`.
