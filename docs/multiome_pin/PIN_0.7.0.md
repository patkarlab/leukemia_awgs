# SPARSH multiome: the pin moves from 0.6.8 to 0.7.0 (29 December 2026)

The laboratory gives its word. Checked from outside: tag `v0.7.0` is annotated and leads to
`90ce33c7c99aa7da1802c3a0d974cf02a18d4618`; it contains 0.6.9; since 0.6.8 the requirements are unchanged and the manifest of the
weights has one new file (`lineage_gene_reference_v043_bar060.npz`, 11,086,908 bytes, sha256 `c4df1bb8...`), which lies in the
repository. This file replaces part B of `../layout_drawing/v6/WORK.md`. The rules of `PIN_0.6.8.md` stay in force: what is taken from
the tool and what is not, general rules, no identifiers, no stated blast share, new panel only, legacy identical, never `main`.

## A. The pin

1. A new clone at the tag beside the old one; the 0.6.8 clone and its weights stay until the laboratory has accepted. Commit row, paths,
   head comments, `addon_column_descriptions.tsv` and the sources in `report_signature_words.tsv` read again at the new commit.
2. Input as before: only the reads outside the targets, margin 10,000 bases, GRCh37, full depth, `--no_ichorcna`, the predictions of SPARSH
   through `--sparsh_predictions`.
3. New: `--second_bam` gets the GRCh37 alignment of all reads, the same that SPARSH reads, with `--second_bam_signatures JUNG84`. The list
   of signatures is a parameter of the panel block, so that `CIMP_BORSSEN` can be added later; it is not on now.

## B. Gene expression

4. Up to 0.6.8 the tool compared with a wrong reference file. The z values, the fold changes and the marks in our reports made so far rest
   on it. All readers move to the new columns: `lineage_z` and `lineage_shown`, with `lineage_used`, `lineage_level`, `lineage_mean`,
   `lineage_correlation`; in the figures file the fields of the same names and `status`. `zscore_vs_ref`, `log2fc_vs_ref` and
   `ref_mean_log2_tpm1` are no longer shown, drawn or filtered on: not in the table, the drawing, the filters or the final report.
5. Genes are marked in the acute myeloid lineage only, as the tool marks them (`lineage_shown`). In every other lineage no gene is marked
   and no z value is shown; one line stands instead, in the tool's words: "Gene expression: not assessable in this lineage by this method."
   Which case it is comes from `expression_reference` and `status`, never from a lineage name in code. No mark of our own.
6. Empty means not assessed, never normal. The predicted values themselves may stay in the table, without a judgement beside them.
7. State the reference in the report: lineage, blast level as the tool names it (`level`; not the stated share), number of cases.

## C. Signatures

8. Jung 2015 now rests on all reads. Its row and card say so with the count of regions, in the tab and in print. The sentence that regions
   are missing because of the panel goes for this signature, unless some still are; then it names how many.
9. `category_word` in the figures file is filled only for rows with a word of the tool; it may hold two, as in "low | low" (adult and
   paediatric). Where it is filled, it must equal the word we print; a difference stops the build.
10. **Rows read by their place among the reference cases keep our word (high, average, low) with the note that it is not a tested cutoff.** This is
    the laboratory's decision of 29 December 2026, 18:13, made with the knowledge that the tool gives them no word. The note of the
    release (its point 7) asks for the opposite; the decision of the laboratory stands. The report says for these rows that the word is
    this report's and not the tool's.
11. CD66c leaves with the four markers already left out: marker table, phenotype drawing, flow plots, final report. It is a row of the asset
    table. The gene CEACAM6 may stay among the predicted expression values.

## D. Figures file

12. `formatVersion` is still 1. The new entries are optional for the reader only where the version of the tool is older; at this pin a missing
    `expression_reference` or `lineage_*` field stops the builder with a message.

## E. Run and compare

13. Run the three samples at 0.7.0. No alignment, caller, or run of SPARSH is repeated. Compare with 0.6.8 on the same input, full tables by
    value: lineage, class, family, tier, probability, every marker and call but CD66c, marrow panel, every signature score, word
    and percentile but Jung 2015. All must be the same. Expected to differ: Jung 2015, gene expression, the outside classifiers.
    A difference anywhere else: stop and show it.
14. Jung 2015, expected from round 5: acute myeloid -4.16, 75 of 78 regions, High / High; B-lymphoblastic -6.77 and mixed phenotype -7.23, 78 of 78.
    If one differs, stop and show it.
15. The outside classifiers read the corrected values. List every call of theirs that changes, by lesion.
16. The three reports are built again under the guard. The 16 known results hold. Look at the signature tab, the expression block and the printed
    page of each. In the lymphoblastic and the mixed phenotype report search page, tables and print for a z value or a mark of a gene: none.
17. Time of the step against 0.6.8.
18. Constructed example: a myeloid case with marks, a case of another lineage, a signature read from the second alignment, a double word.
19. Upload only as the laboratory permits in its own message. Handoff, push, stop.
