# Handoff of the fourth round of the report and of the new pin of SPARSH multiome, 28 and 29 Dec 2026

It closes `docs/layout_drawing/v4/WORK.md` (branch `design/report-layout`, e189127), parts A to H, and the
trial of Wakhan (`docs/copy_number_trials/WAKHAN_RESULT.md`), and `docs/multiome_pin/PIN_0.6.8.md` (section 8). `docs/HANDOFF_2026-12-28_report_v3.md` holds the
state before it. The rules, the user's decisions, the working procedure and the paths are in
`docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5, and stay in force; the known results that must hold
are in `docs/HANDOFF_2026-12-27_report_phase_end.md`, section 2.

Samples are never named. The order is always **B-lymphoblastic / acute myeloid / mixed phenotype**.

Limit of everything reported here: **regression only**. Which calls are true is for the user to judge. No
validation sample sheet was asked for.

## 1. State

Branch `overhaul/v0.2`. The code of the three reports is 50b8d14. `main` is untouched at d819ba6.

At 50b8d14: 139 of 139 test files pass, lint 101 files without error, stub run 334 tasks, both stored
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
| 5f5e3fb | pin, B | SPARSH multiome moves from 0.6.5 to v0.6.8 |
| 50b8d14 | pin, C | the pictures of the methylation tool from its file of figures alone |

## 2. How the final report behaves

- **Leaving out.** What the reader removes leaves the final report only. A removed row also leaves the summary;
  on its tab it stays included. Removed parts are listed on the screen and can be brought back.
- **Writing over.** An edit is saved with the text it replaced. In a report built again it stands where that
  text is the same; where it changed, the edit waits and the reader chooses. An edit of a line of the summary
  waits also when its rows change. Failed checks, the last line of the foot and the warning box cannot be written
  over; tablets are switched, not written.
- **The circle.** Three forms: none, small, large. From the fifth rearrangement on the lines are broken.
  Duplications inside a gene are drawn as small arcs too. The large circle is off at the start even when the circle of its
  tab is on; one click brings it back. No arc meets the box of the
  words, however many arcs there are. A diagnosis that is too long for the circle (about 200 characters) stands under it.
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
/ 60, and handed to the engine. The reads over the repeat show no insertion or deletion of 6 bases (72 of 84, 44 of 52
and 53 of 61 of them have no change of length at all). The warning is therefore gone. The engine's own raw table still says
that *6 and *9 await a positive control; that statement on validation is unchanged.

## 5. The three reports of v5

Built again at 5848bf3 under the guard: 217 s, exit 0. Ran: drug entries, pages for IGV, reports, checks, code
symbols, versions. No alignment, caller, classifier or multiome run. Beside the drug entries and the IGV pages,
where only the time stamp inside the packed part changed, every published file is the same byte for byte
(alignments not compared). 16 of 16 known results hold, line for line as before. Checks: 135 passed, 0 failed
in each. The reports before it lie in `report_before_v6/` of the run.

The one permitted upload is made: `leukemia_reports_new_layout_v5.zip`, private folder, checksum equal, local
copies deleted.

The last line of the final report stood one pixel higher on the page than from the command line where
"Prepared by" and "Reviewed by" were empty. Repaired at 50b8d14.

## 6. Wakhan

By lesion, from `docs/copy_number_trials/WAKHAN_RESULT.md`:

- **B-lymphoblastic:** the loss in 4q and the step on Xq are found only with small bins, and at a wrong scale.
- **Acute myeloid:** the loss of the whole chromosome 7 is seen, at a depth that fits the purity of the pipeline.
- **Mixed phenotype:** no change of an autosome, as in the pipeline.

It adds nothing on these samples that the pipeline does not have. Nothing is wired in.

## 7. Slips and a repair

- One command of the fourth round and one after it printed scratch labels in the output of the session, and one of
  the round before a stated blast level. They are in no file and no commit of these rounds.
- Stated blast percentages stood beside the lesion in the handoffs of 21, 22 and 23 December, in
  `docs/SPARSH_INTERFACE_REQUESTS.md` and in 21 old patch scripts that quote a handoff. At the user's word they are
  taken out of the present files (`tools/patches/apply_stated_values_out_of_notes.py`, 29 Dec 2026). The history still
  holds them, because it is never rewritten. Purities and fractions that were measured stay.

## 8. SPARSH multiome 0.6.8

**The pin.** v0.6.8 (d7c0400e) stands beside the old clone. The 131 files of the weights are the same as at
0.6.5. The user accepted the results on 29 December 2026, and the clone and the weights of 0.6.5 are deleted; the
results of the runs a and b stay. The clone needs the history up to v0.5.9, because the test of the ported copy
number functions reads its source there.

**Three runs on the same three samples.** a: 0.6.5, all reads (the timed run). b: 0.6.5, only the reads outside the
targets, margin 10,000 bases. c: 0.6.8, the same reads as b. The alignment on GRCh37, the depth, the predictions of SPARSH
and the stated values are the same in all. No alignment, caller or run of SPARSH was repeated. They lie in
`/goast/leukemia_awgs_runs/2026-12_multiome_pin/`; a is kept in `addons_sparsh_multiome_before_v7/` of the timed run.

**Version, b against c: no difference.** Compared by value, cell by cell, in every table and not only in those below.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| Lineage read in | same | same | same |
| Class, family, lineage, tier | same | same | same |
| Probability | same | same | same |
| 55 markers: value and call | same | same | same |
| 32 signatures: score, percentile, word | same | same | same |
| Predicted expression of every gene | same | same | same |
| Outside classifiers | same | same | same |

What differs: the version and the option line in the status table, the seconds of the steps, the field for the date received,
and four files that 0.6.8 adds (the file of figures and three of the marrow panel).

**Input, a against b: reads on the targets left out.** Reported, not judged.

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| Class | BALL-ZNF384-r, same | none, same | ALAL-BCL11B, same |
| Family, lineage, tier | same | same | same |
| Probability | 0.9984, now 0.9985 | 0.9624, now 0.9705 | 0.9988, now 0.9989 |
| CpGs covered | 0.9998, now 0.8937 | 0.9919, now 0.8854 | 0.9997, now 0.8934 |
| Greatest change of a marker, log2(TPM+1) | 0.34 | 0.20 | 0.20 |
| Marker calls changed | none | CD41: above the line, now borderline | MPO: above the line, now borderline |
| Greatest change of a signature score (each of the 32 moves a little) | 0.92 | 0.25 | 1.86 |
| Percentiles of signatures changed | 1 of 32, by 0.5 | 11 of 32, by 7.0 at most (scAML_LMPP) | none |
| Percentiles against the diluted reference changed | 1 of 32, by 0.6 | 7 of 32, by 2.0 at most (scAML_LMPP) | none |
| Words of signatures changed | none | none | none |
| Outside classifiers: call and score | same | same | same |

**The marrow panel** (new in 0.6.8) was read from 13,486 / 7,202 / 10,784 informative reads.

**Cost of the step**, for one sample with 16 processors:

| Run | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| a, 0.6.5, all reads | 19.9 min, 7.2 GiB | 15.4 min, 7.1 GiB | 20.2 min, 7.2 GiB |
| b, 0.6.5, reads outside the targets | 14.2 min, 7.2 GiB | 11.6 min, 7.1 GiB | 14.2 min, 7.2 GiB |
| c, 0.6.8, the same reads | 22.0 min, 12.9 GiB | 15.4 min, 9.9 GiB | 19.7 min, 10.8 GiB |
| Choosing the reads, before b and c | 6.9 min | 2.8 min | 4.8 min |

**What the report shows of it now.**

- The pictures come from the file of figures (format `sparsh_multiome_figures`, version 1) and from nothing else.
  Without it they are left out and the report says so. Another format or version stops the builder.
- The marrow panel is a drawing and a table: each line with its 95 per cent interval, the tool's word and the
  number of informative reads. "The panel is not a blast count." stands beside it. Too few reads, another genome build and a
  missing panel are said in words, without a share.
- The map of the panel follows the tool's rule on the stated share of blasts. Only the outcome leaves the
  reader, never the value. In the three samples no such map is drawn, and each report says why.
- CD203c, FceRIa, NG2 and CD15 are shown nowhere. The table of the tool still holds NG2, which the report leaves out;
  the other three stand in no table and no figure of these runs. Two signatures its page no longer shows are left out; 30 stay, under its labels.
- Nothing on mutations, fusions, rearrangements or copy number comes from this tool. Beside the button of its page stands
  that "No fusion read seen" and "No mutant read seen" mean nothing in a run without the reads on the targets.

| What | Table |
|---|---|
| Markers and signatures that are shown | `report_tool_rows.tsv` |
| Lines of the marrow panel | `report_tool_marrow.tsv` |
| First group of flow plots, by lineage | `report_tool_lineages.tsv` |
| The two maps of the panel and their rule | `report_tool_maps.tsv` |

**To know.** The page of the tool shows the day of the run as "Date received", because the pipeline hands over no
date (request 22 in `docs/SPARSH_INTERFACE_REQUESTS.md`).

**The three reports of v6.** Built again at 50b8d14 under the guard: 207 s, exit 0. Ran: pages for IGV, reports, checks, code symbols,
versions, the index of the run. The multiome results came from run c. 16 of 16 known results hold. Checks: 135 passed, 0 failed in each. Outside
the reports, the IGV pages and the records of the run, only the files of the multiome add-on changed (alignments not compared). The
marrow panel, the markers and the flow plots drawn in each report equal the file of figures. The reports before lie in
`report_before_v7/` of the run.

The one permitted upload is made: `leukemia_reports_new_layout_v6.zip`, private folder, checksum equal, local copies deleted.

## 9. What comes next

Nothing is under way, and nothing is open for the user from this round.
