# Report, round 5: signatures that say what they mean, and a quiet notice after a rebuild

Work on `develop/v0.3`. The drawing is `signatures_v5.html` in this folder: open it, it works.
Keep every rule of rounds 3 and 4. No gene, sample or case in code; words stand in asset tables.
Nothing here changes a call, a score or a table of the tools.

## A. Signatures among the reference cases

The reader's words: "for the expression scores it does not say positive negative, what is cutoff and
implication (all editable)". Today the block prints a score and a rank and nothing else, although the
tool states the rest and `<id>.figures.json` carries it.

1. **Read it, do not invent it.** `signature_rows.rows[]` holds per signature: `value`, `text`,
   `second_line`, `note`, `reference_line`, `score_note`, `coverage_flag_line`, `unscored_genes`, and
   under `levels[<level>].readings[]` the `word`, `cut_low`, `cut_high`, `cut_words`, `reference`,
   `n_reference`, `percentile`, `label`. `tool_pictures.py` now keeps only `all_rows` of it.
   `sig_detail.signatures[<key>]` holds for every signature the tag and `cut_minus1_sd`,
   `cut_plus1_sd`, `ref_mean`, `ref_sd`.
2. **Which word: every signature the tool assesses gets one, in every lineage.** In this order:
   a. **Not assessed comes first.** A signature that stands in `signature_rows.not_assessed`, or is
      assessed false at the level used, prints "Not assessed" and no word and no cutoff, although
      `sig_detail` holds a tag and two cutoffs for it. The tool's own check found that its predicted
      score does not follow the measured one well enough in that lineage. This holds for most signatures
      of the B, T and mixed lineages, so the tag of `sig_detail` alone must never be printed.
   b. A signature with a word and cutoffs in its reading of `signature_rows` (stem cell scores,
      venetoclax axis, cell states, Jung 2015, methylator phenotype): print these.
   c. A signature with one limit of its own (early T-precursor likeness: `etp_lower_end`,
      `etp_reading_short`, `etp_reading_line`): print that limit and the tool's reading, one line on the
      scale and not two.
   d. Every other assessed signature: the tag of `sig_detail` (high, average, low at one standard
      deviation of the reference cases of the lineage), with the sentence that this describes the place
      among the reference cases and is not a tested cutoff.
   e. A signature the tool shows as an exception, or in the band "caution", carries the tool's sentence
      or the word caution beside its reading.
   Never derive a word or a cutoff of our own, and never turn high and low into positive and negative:
   only the methylator phenotype is positive or negative, as the tool says. The signatures not assessed
   stand together in a closed list below the table, each with its reason. A reader may still type a
   cutoff there; it prints as "Cutoff set by the reader". If all signatures of a lineage are not
   assessed, the block says so in one sentence. The rows come from the file, never from a list in code.
   Test: for every signature of every lineage in the tool's own tables, exactly one of a to d applies.
3. **Which level and age.** The level the tool itself uses for the case (`level`, `default_state`).
   With no age given the tool returns an adult and a paediatric reading: show both, each with its own
   cutoffs. If they differ, say so; do not pick one. With an age, show the one.
4. **One table first, then the drawing.** Columns: in the report, signature, reading, score, cutoffs,
   place among the reference cases, what it means. A click on a line shows its card: scale with both
   cutoffs and the sample, the cutoffs with their basis, meaning, limits, source, then the heatmap as
   today. Both cutoffs are also drawn as lines on the score curve above the heatmap.
5. **What it means.** One short sentence per signature AND word, a second one for the limits, and the
   source, in a new asset table `assets/report_signature_words.tsv` (signature key, word, meaning,
   limits, source, checked against). Take the content only from the tool's `text`, `second_line`,
   `note`, `reference_line` and `sig_detail` reading line. The full text of the tool stays one click
   away. For indeterminate the meaning is that no statement is made. No treatment advice. A key or word
   that the table lacks shows the tool's own text, and the build log names it.
6. **Regions and genes that were not read.** Beige means not read; the legend must say it. Beside every
   signature: how many of its genes or regions were read, of how many, and their names on a click.
   A region without a read counts in the Jung 2015 score with the reference mean. The multiome tool gets
   only reads outside the panel, so regions in panel genes are missing by our own design. State this in
   words where it applies, from the panel file and the region positions, not from a list of genes.
7. **Is the Jung 2015 word still sound without those regions?** Measure it, on the three cases: the
   score, word and number of regions (a) as now and (b) with all reads for this one signature, if the
   stored site calls of an earlier full-input run hold them. Start no new alignment and change no tool.
   Report the numbers without case identifiers. Until the reader decides, print the word with the
   sentence of point 6.
8. **Rank and word use different references for Jung 2015.** The curve shows 1,520 cases with all sites
   read; the cutoffs come from the single-read reference of the age group at the nearest coverage. Say
   this under the curve, and do not call the cutoff lines the standard deviation of that curve.
9. **Legend**, always visible: + raises the score, - lowers it; red more, blue less than the reference
   (for regions: more or less methylated, as drawn); beige not read; frame is this sample.
10. **All of it editable**, in the tab and in the final report, with one store for both: word, both
    cutoffs, meaning, limits, place, title. A changed cutoff works the word out again and prints
    "Cutoff set by the reader", with the tool's cutoffs beside it. A word chosen by hand stands as
    chosen and is marked edited. Undo per field and for all. The tables of the tool are never rewritten.
11. **In the final report**, for each included signature: name, word, score, cutoffs, meaning, limits;
    the heatmap only if its own box is ticked. "Research use only: this result does not feed the
    classification." stays.

## B. The box "The tables have changed since this selection was made"

The reader's browser keeps his earlier selection. After a rebuild every text that differs, even a comma,
becomes a line on the page, in every case. It says nothing about the patient and it is printed.

12. **Compare results, not wording.** A new column in `assets/report_columns.tsv` says of each final
    column whether it is a result (call, genotype, state, phenotype, copy number, tier, fraction, class)
    or wording (meaning, detail, reason, note, source). A change of wording alone shows nothing: the new
    wording is used.
13. **On the screen only, never on the page.** For results: one line above the page, "2 results differ
    from those you selected. The report shows the new ones.", with a list to open (was, is now) and
    Accept. Accept stores the new values, so that it does not come back. The line on the build number
    goes as well; the build stays in the small print.
14. **An included row that is no longer in the table** stands in the same line and must be accepted
    too. Saving or printing with something not accepted asks once and does not block.
15. **An edit by hand** whose original changed keeps both texts and the choice, as now.
16. `render_final_report.py` follows the same rule: differences of results go to its log and exit
    message, not onto the page.

## C. A sentence that does not fit the patient's genotype

17. In the drug-response table an entry with the state "other genotype" still prints, as its meaning,
    the statement made for another genotype. Its meaning must be the sentence "An effect is reported for
    other genotypes, not for this one." The same check for every entry whose statement is made for named
    genotypes: print it only where the patient has one of them. Add a test over all such entries.

## D. Checks

18. Tests with invented signatures: every word; one not assessed although a tag exists; one with a
    single limit; one without cutoffs; one with two ages that disagree;
    one with regions not read; a changed cutoff; an edit carried into the final report and through a
    reload. Tests of section B: wording only, a result, a missing row, accepted once and gone.
19. Print the final report to PDF and look at it: no box, no line about builds.
20. Update the constructed example and push it. Rebuild the three reports from the stored results.
