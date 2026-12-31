# The second order from the normals

State of 31 December 2026, evening. The order is `docs/normals/WORK_2.md` on `design/report-layout`. Points 1 to 7 are done; copy number against the normals
(`docs/copy_number_normals/WORK_1.md`) follows. **This is regression and measurement only; which calls are true is the laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.**

## 1. What changed

| Point | Commit | What |
|---|---|---|
| 1 | 57df351 | a listed place that is "not an event" counts as absent for the risk card, and no longer as "not read" |
| 2 | 4ac18ae | the mobile element beside MYC is a known place; a whole copy put in elsewhere is told from a rearrangement by its reads |
| 3, 7 | ea4c324 | two more places on PAR1; from how many reads on a normal counts, both numbers where they differ |
| | 49d4374 | `bin/mobile_elements.py` was committed without the right to be executed; a test now asks it of every script a step calls |
| 4, 5 | e1a50a3 | regions that read low in every normal; two lines for a hotspot that is a stretch |
| 6 | none | the 723 rows of the short read blacklist and the provisional limits stay as they are |

**The two places on PAR1 are inversions, not deletions**, by the orientation of their reads: chrX:583,281-1,347,990 (0 of 3 normals with two reads or more, 3 of 3 with one) and
chrX:820,181-1,219,472 (1 of 3; 2 of 3). Both are whole on GRCh38, so "not an event".

**Corrected on the way: ASXL1 G646.** The commonest frameshift of ASXL1, a G more in a run of eight, was not counted at its hotspot: the aligner writes the base at the start of the run,
nine bases before the codon the frameshift is named by. A piece is now counted by the first residue that differs after it. The tables of the callers are made another way and were right.

## 2. The background of the stretches (point 5)

Changed reads of the three normals together, and the smallest share that stands above them:

| Stretch | 1 or 2 bases | above, at 50 / 80 reads | 3 bases or more | above, at 50 / 80 reads |
|---|---|---|---|---|
| ASXL1 G646 | 4 of 136 (3 %) | 12 / 10 % | 0 of 136 | 6 / 4 % |
| JAK2 exon 12 | 53 of 175 (30 %) | 46 / 42 % | 10 of 173 (6 %) | 16 / 14 % |
| NPM1 residues 285 to 292 | 32 of 81 (40 %) | 56 / 54 % | 1 of 62 (2 %) | 12 / 10 % |
| CEBPA residues 278 to 358 | 51 of 119 (43 %) | 60 / 56 % | 20 of 113 (18 %) | 32 / 30 % |
| CALR exon 9 | 84 of 127 (66 %) | 80 / 79 % | 31 of 124 (25 %) | 40 / 38 % |
| FLT3 exons 14 and 15 | 102 of 143 (71 %) | 86 / 82 % | 20 of 135 (15 %) | 28 / 25 % |

The line of 3 bases or more is the one to read for NPM1, FLT3 and CALR. A single small piece inside such a stretch can still stand above the normals by chance: 4, 3 and 2 lines of N1, N2 and N3 do,
each with its whole line "as in the normals".

## 3. Regions that read low (point 4)

29 regions of the panel read as lost in at least one normal; five in all three (CORO1A, PMS2, RECQL4, the DUX4 array on 10q26, the DUX4-like region on 22q). They come from `low_regions.tsv` of the lists
(version 2, `lists_v2` beside the files of the panel) and are found by their place. No region reads as gained in all three.

## 4. Proof

- 170 of 170 tests and four identical replays at every commit.
- The final timed run resumed with e1a50a3: 16 of 16 known results hold; no event, variant or change entered or left a starting view; no tier changed in the three leukaemia samples.
- Above the normals at a hotspot stand NRAS Q61H (acute myeloid) and FLT3 D835E (mixed phenotype), both reported by the callers, and nothing else.
- The reports of N1 to N3 built again, `out/report_normals` of each run (the earlier ones in `out/report_normals_before_work2`): the same starting views; "not an event" now says so of the
  mobile element (N1, N3) and of the PAR1 places.

The state before stands in `out_before_normals2` and `pipeline_before_normals2` of the final run; the run was resumed by `launch_normals2.sh`.

## 5. Deleted

The work folders of the N2 and N3 runs, by the laboratory's word, and nothing else: 205 GB came free. Both published reports were first built again from `out/` alone, byte for byte the same.
`work` and `out_before_audit` of the final run stay.
