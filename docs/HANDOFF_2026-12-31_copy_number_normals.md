# Copy number against the normals

State of 31 December 2026, night. The order is `docs/copy_number_normals/WORK_1.md` on `design/report-layout`. Points 1 to 13 are done and the work stopped there, as ordered. **This is
regression and measurement only; which calls are true is the laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3. **Every limit below was measured with three normals and is provisional.**

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.**

## 1. What there is now

| Commit | What |
|---|---|
| 3d7e0f9 | the scripts `bin/cnv_*.py`, `bin/derive_cnv_*.py`, the rules `assets/cnv_normal_rules.tsv`, the measurement `tools/measure_cnv_changes.py`, `tests/test_copy_number_normals.py` |
| 2af0450 | the step `COPY_NUMBER_NORMALS`, its parameters, the two tables and the column "Against the normals" in the report |
| bdec52a | the folded line of the arms counts no arm whose depth was not assessed |

- It runs for samples of `HEME_v1_2` only (`cnv_normals_panel`). `AL_v2` keeps its method, and nothing of it is computed again.
- The files made from the normals lie beside the panel, in `normals/copy_number_v1`: the bins, the exons, one count for each normal, the limits, the list of the twenty measured genes. The repository holds the path and the checksum.
- The verdict stands beside the present one. The starting view of the reports did not change.
- **A new normal:** align it, count it (`bin/cnv_count.py`, one minute), add its row to `normals_cnv.tsv`, make the limits again (`bin/derive_cnv_limits.py`), write `copy_number_v2` with its `MD5SUMS.txt`, and name both in `nextflow.config`.

## 2. How it reads

| Point | Choice | Measured |
|---|---|---|
| 1 | 10 kb left out at each end of a region | inside of that the depth is 98 to 99 % of full (49x to 53x) |
| 1 | the background begins 25 kb outside a region | at 10 kb it is a fifth too high, at 15 kb 4 to 6 %, from 20 kb on nothing |
| 2 | a deletion inside a read has no depth | the counting step of the pipeline |
| 4 | CNVkit, pooled normals, no correction for probe edges; X and Y against the same sex | with one man and two women, each read against the other two, X and Y are "not assessed" in all three |
| 5 | ExomeDepth on our counts of molecules | overdispersion 0.0004 to 0.0007; Bayes factor from 14.3 on |
| 6 | the two copies: the molecules of each copy, told apart by phased variants | a site without phase is not read |
| 7 | a junction at both edges, three molecules or more | |
| 8 | votes: depth, copies, junction | tier 1 two votes; tier 2 one strong vote; tier 3 one weak vote; review: the copies speak against a weak depth |

**What had to change from the scheme of nf-core-tspipe for nanopore data.** Depth is counted in bases and molecules, not in reads by their overlap: a read of 5 kb passes over a deleted exon and would count there. CNVkit and ExomeDepth
are one vote, since they count the same molecules. The allele fraction is read on whole molecules, not on single sites. A junction is a vote of its own. The gate that asks for a high correlation of the exon counts with the normals was left out:
here all exons have nearly the same depth, the correlation is 0.34 to 0.37 in good samples, and the gate would refuse every one.

**Where a change of both copies alike is seen** the two copies are equal although the depth is low or high. This is written as "both copies" and does not speak against the depth, unless the depth is weak.

## 3. False changes in the normals (point 10)

Each normal against the two others, with limits made from the two others.

| Starting view | N1 | N2 | N3 |
|---|---|---|---|
| before, segments | 116 | 83 | 110 |
| of these: whole gene / 4 exons or more / 2 or 3 exons / 1 exon / no exon by the fixed list | 1 / 27 / 24 / 28 / 36 | 3 / 7 / 13 / 29 / 31 | 4 / 24 / 25 / 29 / 28 |
| after | 2 | 1 | 1 |
| after, whole gene / 2 or 3 exons / 1 exon | 1 / 1 / 0 | 0 / 0 / 1 | 1 / 0 / 0 |

After, by votes: N1 DUSP22, whole gene lost, depth and copies (tier 1; probably a true inherited loss), and GTF2I exons 29 to 30, depth alone; N2 DUX4 exon 2, depth alone; N3 CYP2D6 and CYP2D7 gained, depth alone (such a gain is a common
inherited one). Outside the starting view stand 5, 7 and 8 rows of tier 3 and 5, 5 and 7 rows for review. 51 genes are not assessed, those of X and Y.

## 4. Changes made by hand (point 11)

Twenty genes, three normals: 60 trials in each line. Found means in the starting view. "Without" is the same change with the junction kept back from both methods.

| Change | Cells | new, with the junction | new, without | present, with | present, without |
|---|---|---|---|---|---|
| loss, one exon | 100 % | 60 | 3 | 3 | 3 |
| loss, one exon | 50 % | 41 | 0 | 2 | 2 |
| loss, one exon | 30 % | 12 | 0 | 2 | 2 |
| loss, three exons | 100 % | 60 | 41 | 42 | 42 |
| loss, three exons | 50 % | 53 | 3 | 13 | 12 |
| loss, three exons | 30 % | 21 | 0 | 5 | 3 |
| loss, whole gene | 100 % | 60 | 59 | 46 | 43 |
| loss, whole gene | 50 % | 58 | 34 | 22 | 22 |
| loss, whole gene | 30 % | 36 | 9 | 7 | 6 |
| loss, whole gene, both copies | 100 % | 60 | 60 | 45 | 0 |
| loss, whole gene, both copies | 50 % | 60 | 57 | 48 | 43 |
| loss, whole gene, both copies | 30 % | 58 | 26 | 36 | 32 |
| gain, one exon | 100 % | 60 | 0 | 1 | 1 |
| gain, one exon | 50 % | 45 | 0 | 1 | 1 |
| gain, one exon | 30 % | 16 | 0 | 0 | 0 |
| gain, three exons | 100 % | 60 | 7 | 19 | 19 |
| gain, three exons | 50 % | 44 | 2 | 7 | 7 |
| gain, three exons | 30 % | 16 | 1 | 2 | 2 |
| gain, whole gene | 100 % | 60 | 47 | 34 | 31 |
| gain, whole gene | 50 % | 54 | 20 | 16 | 12 |
| gain, whole gene | 30 % | 28 | 10 | 4 | 3 |
| gain, whole gene, both copies | 100 % | 60 | 57 | 45 | 43 |
| gain, whole gene, both copies | 50 % | 60 | 37 | 36 | 33 |
| gain, whole gene, both copies | 30 % | 57 | 18 | 16 | 13 |

**The column "with the junction" is the best case.** It takes for granted that the callers see every made junction that three molecules or more cross. The true figure lies between the two columns.

By reading, the votes out of 60 (without the junction):

| Change | Cells | CNVkit | ExomeDepth | the two copies | the junction |
|---|---|---|---|---|---|
| loss, one exon | 100 % | 7 | 0 | 39 | 60 |
| loss, one exon | 50 % | 1 | 0 | 7 | 60 |
| loss, one exon | 30 % | 0 | 0 | 1 | 51 |
| loss, three exons | 100 % | 47 | 0 | 29 | 60 |
| loss, three exons | 50 % | 7 | 0 | 13 | 60 |
| loss, three exons | 30 % | 3 | 0 | 4 | 54 |
| loss, whole gene | 100 % | 60 | 37 | 0 | 60 |
| loss, whole gene | 50 % | 41 | 1 | 36 | 60 |
| loss, whole gene | 30 % | 15 | 0 | 21 | 55 |
| loss, whole gene, both copies | 100 % | 60 | abstains | 0 | 60 |
| loss, whole gene, both copies | 50 % | 60 | 44 | 0 | 60 |
| loss, whole gene, both copies | 30 % | 48 | 4 | 0 | 60 |
| gain, one exon | 100 % | 6 | 0 | 7 | 60 |
| gain, one exon | 50 % | 0 | 0 | 2 | 60 |
| gain, one exon | 30 % | 0 | 0 | 0 | 56 |
| gain, three exons | 100 % | 20 | 0 | 19 | 60 |
| gain, three exons | 50 % | 6 | 0 | 6 | 60 |
| gain, three exons | 30 % | 0 | 0 | 3 | 52 |
| gain, whole gene | 100 % | 52 | 18 | 44 | 60 |
| gain, whole gene | 50 % | 30 | 3 | 30 | 60 |
| gain, whole gene | 30 % | 17 | 1 | 15 | 55 |
| gain, whole gene, both copies | 100 % | 60 | 42 | 0 | 60 |
| gain, whole gene, both copies | 50 % | 53 | 19 | 0 | 60 |
| gain, whole gene, both copies | 30 % | 36 | 7 | 0 | 60 |

ExomeDepth abstains in the line of twenty genes without a read, because twenty empty genes in one sample spoil its own measure of scatter; a true sample has one or two. For the same reason it may abstain in a leukaemia with
many changed chromosomes. The verdict does not need it.

**Chromosome arms** (38 arms of each normal, 114 trials in each line): a loss, a gain and a neutral loss of heterozygosity are all found and rightly named in 50 and 30 % of the cells; in 20 % all are seen and 109 to 114 rightly named;
in 10 % 111 to 114 are seen; in 5 % 5 losses, 7 gains and 76 neutral losses of 114 are seen. No arm of a normal reads as changed. In a woman the copies of X are read as well, without a depth.

## 5. What helps, and what the new method loses

- **The junction** is the one reading that finds a single exon: without it 3 of 60 are found in every cell and none below that. Even with it, 41 of 60 are found in half of the cells and 12 of 60 in 30 %, because fewer than eight molecules alone are a weak vote.
- **CNVkit** against the pooled normals carries the depth: three exons in every cell (47 of 60), a whole gene in every cell (60) and in half of the cells (41).
- **The two copies** find a lost or gained whole gene in half of the cells about as often as depth does (36 against 41, 30 against 30) and in 30 % of the cells a little more often for a loss (21 against 15); beside a weak depth they make a tier 1 of it.
  They read chromosome arms down to a tenth of the cells. They are blind to a change of both copies and to a loss in every cell, where no heterozygous site is left.
- **ExomeDepth** added nothing: in none of 1,440 trials did it vote where CNVkit did not. It costs ten seconds.
- **The price of 1 or 2 false changes instead of 83 to 116.** Without a junction the present method finds more of some changes, most clearly: three exons lost in half of the cells (12 against 3) or in 30 % (3 against 0), three exons gained (19 against 7 in every cell, 7
  against 2 in half), and both copies of a gene lost in 30 % (32 against 26). It shows them among about a hundred false ones. The new method shows most of them outside its starting view or not at all.
- **The present method leaves a gene that is lost in both copies in every cell outside its starting view**, unless a junction lies at both edges: a segment with a bin without cover is held back (rule `default_view_min_covered_share`). It stands in the
  table (45 of 60). Nothing was changed; the laboratory may want to look at this rule.

## 6. Proof

- 171 of 171 tests and four identical replays at every commit; the step was run by Nextflow on the kept alignments of N1 to N3 and gave the same nine tables as the commands run by hand. It takes about three minutes a sample.
- Found by a trial with X and Y read: ExomeDepth took the smaller pool of X (the normals of one sex) for a gain of X. Corrected before the commit; the numbers above are not touched, since X was not read in them. In a man X is
  expected once, the copies abstain there, and the limit is wider.
- The final timed run resumed with 2af0450 in 94 seconds: only the pages of the genome browser, the reports and the records of the run were made again, and no step of the new method ran. **The 16 known results on `AL_v2` hold**, no row entered or left a
  starting view, and no table of a caller or of the copy number changed. The state before stands in `out_before_cn` and `pipeline_before_cn` of the run (reflink copies); the run was resumed by `launch_cn.sh`.
- The reports of N1 to N3 were built again and lie in `out/report_normals` of each run (the earlier ones in `out/report_normals_before_cn`), with the same rows in the starting views. The new tables lie in `out/t2t/copy_number_normals`.
- In a report of `AL_v2` the two new tables say that their step did not run and why, and the column is not there.

## 7. Disk for the next 18 normals (point 13)

| For one normal | GB | to keep? |
|---|---|---|
| sequencer's BAM files | 75 to 82 | until the copy on Google Drive is proven, then by the laboratory's word |
| alignment on T2T | 32 to 35 | yes: counts on new bins, junctions, methylation |
| alignment on GRCh38, whole | 53 to 58 | only if PURPLE or PureCN come: they need it |
| the same, cut to the panel regions | 17 | yes; strands and hotspots read the same from it |
| results | 1 | yes |
| counts for the copy number | 0.002 | yes |
| work folder, own files | 80 to 150 | no; it goes after the results are proven |

| For 18 normals | GB |
|---|---|
| everything but the work folders | about 3,000 |
| the same with the cut alignment on GRCh38 | about 2,320 |
| the two alignments and the results, without the sequencer's files | about 1,620 |
| the same with the cut alignment | about 920 |
| at the peak, for one normal under way | about 300 to 330 |

`/goast` has about 1,020 GB free, and 300 GB have to stay free. **So 18 normals do not fit as things stand**, not even in the smallest form (920 against 720 GB). They fit if they come in turns, if the sequencer's files leave `/goast` after their copy is proven, and if some 200 GB more
come free, which the six samples now going to Google Drive (461 GB) would give, by the laboratory's word.

## 8. Open, for the laboratory

1. Does the starting view of a sample on `HEME_v1_2` change to the new verdict, and when: now, or after more normals?
2. Are tiers 1 and 2 the right rows to see first, or tier 1 alone?
3. The limits: one false piece of each size and direction in a normal was allowed. Keep it, with more normals?
4. Does ExomeDepth stay?
5. The rule that holds back a segment with a bin without cover, in the present method, for a loss of both copies.
6. The next normals keep the cut alignment on GRCh38 (point 15 of `docs/archive_of_reads/WORK.md`). PURPLE and PureCN need the whole one: if they are to come, that is better decided before those normals are aligned.
7. The order of the next normals and what may leave `/goast`. Men first would help: with one man X and Y cannot be read in men.

## 9. Not done, as ordered

GATK, PURPLE, PureCN, SAVANA and the second Wakhan trial. The three leukaemia samples were read on another panel and are no proof for this method.
