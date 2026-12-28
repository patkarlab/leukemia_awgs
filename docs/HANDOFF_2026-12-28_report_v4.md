# Handoff of the fourth round of the report, 28 Dec 2026

It closes `docs/layout_drawing/v4/WORK.md` (branch `design/report-layout`, e189127), parts A to H, and the
trial of Wakhan (`docs/copy_number_trials/WAKHAN_RESULT.md`). `docs/HANDOFF_2026-12-28_report_v3.md` holds the
state before it. The rules, the user's decisions, the working procedure and the paths are in
`docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5, and stay in force; the known results that must hold
are in `docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls are true is for the user to judge. No
validation sample sheet was asked for.

## 1. State

Branch `overhaul/v0.2`. The code of the three reports is 5848bf3. `main` is untouched at d819ba6.

At 5848bf3: 139 of 139 test files pass, lint 101 files without error, stub run 334 tasks, both stored
replays of the legacy panels identical (4 files).

| Commit | Part | What |
|---|---|---|
| 7724938 | A | every part, row, drawing and line of the final report can be left out |
| bb192eb | B | every text can be written over where it stands |
| 650a616 | C | the small print explains the abbreviations of this page |
| d2beddf | D | the circle around the final diagnosis, three forms |
| 8f5f73a | E | the size of every drawing |
| 9f6aea9 | F | the pharmacogenomic part: four columns, two groups, plain words |
| dd79c2f | G | words for the kinds of change, short lengths, the changes named |
| 5848bf3 | H | the sign of a value stays; tests of a report built again |
| cea5067 | | the result of the Wakhan trial |

## 2. How the final report behaves

- **Leaving out.** What the reader removes leaves the final report only. A removed row also leaves the summary;
  on its tab it stays included. Removed parts are listed on the screen and can be brought back.
- **Writing over.** An edit is saved with the text it replaced. In a report built again it stands where that
  text is the same; where it changed, the edit waits and the reader chooses. An edit of a line of the summary
  waits also when its rows change. Failed checks, the last line of the foot and the warning box cannot be written
  over; tablets are switched, not written.
- **The circle.** Three forms: none, small, large. From the fifth rearrangement on the lines are broken.
  Duplications inside a gene are drawn as small arcs too. The large circle is off at the start even when the circle of its
  tab is on; one click brings it back. A diagnosis of more than about 200 characters can run out of the circle.
  Without a circle the diagnosis stands in the middle of the page, without the names and the caption.
- **Sizes.** A drawing is drawn again at each size, so its words keep their size; labels that would touch are moved
  or left out. The circle of page 1 has no size handle.
- **Words.** Kinds of change are words on the tabs too. The summary names the genes; from the sixth name the rest is
  counted. The class "near-diploid" is not said in the summary, other classes are.
- Filters, versions and sources stand on the tab Files. The box of the build is on the screen only.
- A saved selection from before these parts still loads. The page and the command line print the same tree.

| What | Table |
|---|---|
| Cells and columns of every part | `report_final_cells.tsv` |
| Parts, and the drawings below them | `report_final_sections.tsv`, `report_final.tsv` |
| What is drawn in the circle around the diagnosis | `report_final_arcs.tsv` |
| Abbreviations of the small print | `report_abbreviations.tsv` |
| Short sentences on drugs (column `short`) | `pgx_implications.tsv` |
| Words for the results of a drug entry | `pgx_entry_words.tsv`, `pgx_entry_rules.tsv` |

The column `short` was added by a patch script, because the row tool adds rows and not columns.

## 3. An error that was in the reports already delivered

**In the final report the minus of a value at the start of a cell was dropped.** The loss of a whole chromosome
stood as "7", not "-7", in the table "Changes of copy number" and in the summary. This was so since d1eecb6 (the one-page
layout), so also in the zips delivered since then, up to v4. The drawings, the karyotype line and the tabs
had it right. Repaired at 5848bf3, with a test. The reports of v5 are right.

## 4. The sentences on drugs that changed

Changed on the tab and in the final report:

| Entry | Before | Now | Source |
|---|---|---|---|
| GGH | rs3758149: methotrexate polyglutamate breakdown; read together with FPGS. | rs3758149 A/A or A/G: increased response to methotrexate has been reported in acute lymphoblastic leukaemia. | ClinPGx 1451551817, level 3 |
| FPGS | rs1544105: methotrexate polyglutamate formation; read together with GGH. | rs1544105 T/T: increased response to methotrexate has been reported in acute lymphoblastic leukaemia. | ClinPGx 1451547422, level 3 |
| SH3YL1 | rs4241316: same locus as ACP1, read together with it. | rs4241316 C/C or C/T: increased risk of osteonecrosis on glucocorticoids has been reported in children with acute lymphoblastic leukaemia. Same locus as ACP1. | PMC3062406; doi 10.1002/cpt.70371 |

Short form in the final report only; the tab keeps the sentence on the left:

| Entry | On the tab | In the final report |
|---|---|---|
| TPMT, NUDT15, normal metaboliser | No change of the starting dose of mercaptopurine or thioguanine because of this gene. | Standard starting dose. |
| CYP2C19, normal | No change for voriconazole because of this gene. | Standard dose. |
| CYP2C19, intermediate | The standard dose of voriconazole: no change because of this gene. | Standard dose. |
| MTHFR | Studies of this variant and methotrexate toxicity disagree. No change of treatment is supported. | Studies of methotrexate toxicity disagree. No change of treatment is supported. |
| CD33, C/T or T/T | CC: gemtuzumab ozogamicin lowered relapse in one trial of the Children's Oncology Group (AAML0531). CT or TT: no benefit was seen there. UK trials in younger adults did not confirm this. | C/T or T/T: no benefit was seen in one trial (AAML0531). UK trials did not confirm this. |
| CD33, C/C | the same | C/C: lower relapse was seen in one trial (AAML0531). UK trials did not confirm this. |
| CYP3A5 | Research tier. No effect of *3 on vincristine neuropathy in the pooled studies. | No effect on vincristine neuropathy in the pooled studies. |
| ABCG2 | rs2231142 (Q141K): reduced efflux. No significant link with methotrexate toxicity in ClinPGx (level 4); reported with anthracycline cardiotoxicity. | No significant link with methotrexate toxicity. Reported with anthracycline cardiotoxicity. |
| CEP72 | Research tier. rs924607 TT and vincristine neuropathy did not hold in four later cohorts. | The link with vincristine neuropathy did not hold in four later cohorts. |
| RARG | rs2229774 (S427L): reported with anthracycline cardiotoxicity; pooled result uncertain. | Reported with anthracycline cardiotoxicity. The pooled result is uncertain. |
| CBR3 | rs1056892 (V244M): reported with anthracycline cardiotoxicity; not significant when pooled. | Reported with anthracycline cardiotoxicity. Not significant when pooled. |
| BCL2L11 | rs724710 and rs2241843: reported with osteonecrosis in earlier treatment protocols and with fractures in later ones, in children with acute lymphoblastic leukaemia on glucocorticoids. | Reported with osteonecrosis in earlier treatment protocols and with fractures in later ones. |

Every other entry says in the final report, by its result: "Reported with (effect of its source)
(population)."; "No allele with a reported effect was found."; "Only an allele most people carry: no finding.";
"An effect is reported for other genotypes, not for this one."; "No allele with a changed function was found.";
"Read, but no source states which allele has an effect."; "Not everything was read: no statement is possible
from this test."; and for a drug that is dosed by the gene "Use an established test before the drug is given."

**NUDT15 (item 19).** rs746071566 was read in all three samples: reference, 0/0, genotype quality 50, depth 82 / 50
/ 60, and handed to the engine. The reads over the repeat show no insertion or deletion of 6 bases (44 of 52, 53 of
61 and 72 of 84 of them have no change of length at all). The warning is therefore gone. The engine's own raw table still says
that *6 and *9 await a positive control; that statement on validation is unchanged.

## 5. The three reports

Built again at 5848bf3 under the guard: 217 s, exit 0. Ran: drug entries, pages for IGV, reports, checks, code
symbols, versions. No alignment, caller, classifier or multiome run. Beside the drug entries and the IGV pages,
where only the time stamp inside the packed part changed, every published file is the same byte for byte
(alignments not compared). 16 of 16 known results hold, line for line as before. Checks: 135 passed, 0 failed
in each. The reports before it lie in `report_before_v6/` of the run.

The one permitted upload is made: `leukemia_reports_new_layout_v5.zip`, private folder, checksum equal, local
copies deleted.

**Small open point.** Where "Prepared by" and "Reviewed by" are empty, the last line stands one pixel higher on
the page of the browser than from the command line. The text is the same.

## 6. Wakhan

By lesion, from `docs/copy_number_trials/WAKHAN_RESULT.md`:

- **B-lymphoblastic:** the loss in 4q and the step on Xq are found only with small bins, and at a wrong scale.
- **Acute myeloid:** the loss of the whole chromosome 7 is seen, at a depth that fits the purity of the pipeline.
- **Mixed phenotype:** no change of an autosome, as in the pipeline.

It adds nothing on these samples that the pipeline does not have. Nothing is wired in.

## 7. Slips

- One command of this round printed the scratch labels in the output of the session, and one of the round before
  a stated blast level. They are in no file and no commit.

## 8. What comes next

`docs/multiome_pin/PIN_0.6.8.md` (branch `design/report-layout`): the pin of SPARSH multiome moves to 0.6.8.
