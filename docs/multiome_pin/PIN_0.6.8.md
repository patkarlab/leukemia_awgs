# SPARSH multiome: the pin moves from 0.6.5 to 0.6.8 (28 December 2026)

The laboratory gives its word for the move. The release was checked from outside: tag `v0.6.8` is annotated and leads to
`d7c0400e0ac95e4a64c794cdad33f6d8b9ed0e2d`; between 0.6.5 and 0.6.8 the requirements, the script that sets up the weights and the
installer of the R classifiers are unchanged, and the manifest of the weights differs in its version line only. The rules of
`../layout_drawing/v3/WORK.md` stay in force: general rules, clinical content in asset tables, no identifiers, no stated blast
share in print, log, message or commit, new panel only, legacy identical, never `main`. Commit and push after each part.

## A. The comparison needs a base first

The pipeline has run 0.6.5 on all reads only. To keep the effect of the input apart from the effect of the version, three results
are needed for each sample:

| | Version | Reads |
|---|---|---|
| a | 0.6.5 | all; exists |
| b | 0.6.5 | outside the targets; to be run |
| c | 0.6.8 | outside the targets; to be run |

1. Before the pin moves, switch `sparsh_multiome_off_target` on and run b into an output folder of its own. Rules for b and c: margin
   10,000 bases, the shared alignment on GRCh37, full depth, `--no_ichorcna`, the predictions of SPARSH (made from all reads) handed over by
   `--sparsh_predictions`, the same stated values as in a. No alignment, caller or run of SPARSH is repeated; if a resumed run
   would do that, stop and say so.

## B. The pin

2. A new clone at the tag, in a folder of its own beside the old one; the old clone and its weights stay until the laboratory has
   accepted the result. Change the commit row, the head comment (the version has a tag now) and the paths. Set up the weights by the
   tool's own script and compare them with the table: the same files are expected. Name each that differs.
3. `addon_column_descriptions.tsv` names the old commit and its line numbers. Read them again at the new commit.
4. The sample sheet of the tool may now hold patient number, specimen, date received and sex. The pipeline hands over none of these.
5. The switch for the reads outside the targets is on by default for this panel from now on.

## C. The report

6. **The figures file does not reach the report yet.** `report_inputs.tsv` takes `{id}.expr_report.*`; the file is called
   `{id}.figures.json`. Without a row of its own the report would go on reading the page and say nothing. Add the row. At this pin the
   pictures come from the file only: if it is missing, the pictures are left out and the report says so. The page is no fallback.
7. **Check `format` = `sparsh_multiome_figures` and `formatVersion` = `1` before anything else is read.** Another value stops the
   builder with a message that names both. The reader does not check them today. Any other JSON file is never taken for it.
8. **Marrow populations come from `marrowPanel` of the figures file.** The tool still writes the older table `{id}.populations.tsv`, from the
   earlier view that its own page no longer shows. Picture and table of our report change to the new panel; the older table is not
   shown. States: `ok`; `too_few_reads` (under 2,000 informative reads: say so, no shares); `not_grch37`; absent. Each line with its 95
   percent interval, the tool's word where it gives one, the number of informative reads. Beside it: "The panel is not a blast count."
9. The panel may bring a picture of its own (`aml_map` or `t_map`) with a rule on the stated share of blasts. The reader applies the
   rule and hands on its outcome only: drawn, open mark with "place uncertain", or "not drawn by the rule of the tool". The stated value
   does not leave the reader.
10. **CD203c, FceRIa, NG2 and CD15 are not shown**, by the laboratory's ruling: not in the marker table, the phenotype drawing, the flow plots
    or the final report. The list stands in an asset table. The plots of `report_flow_plots.tsv` that hold one of them go; better, take
    the plots from `gates` of the figures file, so that there is one source.
11. **Signatures the tool no longer shows are not shown by us.** It still writes them to `cohort_signature_rows.tsv`. The shown ones are those
    in `signature_rows` of the figures file. Two rows leave that way, and two get a new label from the tool. No name in code.
12. `defaultTubeId` is not in the figures file. Which group of flow plots stands first is set by a table from the lineage the tool
    reads in.
13. Nothing on mutations, fusions, rearrangements or copy number is taken from this tool: not `hotspot_reads`, and no reading that rests
    on fusion reads. The note beside the button of the tool's page says that "No fusion read seen" and "No mutant read seen" mean nothing in
    a run without the reads on the targets. "Research use only: this result does not feed the classification." stays beside every
    block.
14. The constructed example gets a figures file of version 1, one of another version, a marrow panel in each state, a retired signature
    and one of the four markers in the tables.

## D. Run and compare

15. Run c. Then two tables, by lesion and without stated values:
    - **version**, b against c: lineage, class, family, tier, probability, every marker, every signature score. All must be the same. Compare
      the full tables by value, not by their print. Name every difference. A difference in lineage, class, family, tier, a marker call or
      a score: stop before part 16 and report.
    - **input**, a against b: the same list. These differences are expected to be possible; report them, do not judge them.
    Add the informative reads of the marrow panel, and time and memory of the step.
16. Build the three reports again under the guard. The 16 known results hold. Look at the marrow panel and the map in each report
    yourself, and compare the drawn values with the file.
17. Upload only as the laboratory permits in its own message. Update the handoff, push, stop.
