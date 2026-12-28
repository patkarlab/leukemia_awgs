# Trial of Wakhan 0.5.0 on the three samples: the result (28 December 2026)

The trial of `WAKHAN_TRIAL.md` (commit a6ebec7). It stood beside the pipeline: nothing is wired in, no table and no report changed.
Wakhan is tag 0.5.0, commit 38ca70e3df821837e97b6489101f2fccc86eb503, unedited, in an environment of its own. At most 48 processors.
Samples are named by lesion, in the order B-lymphoblastic, acute myeloid, mixed phenotype. This is a comparison of two tools on three
samples. It does not say which of the two is right.

## In short

- **The loss of the whole chromosome 7 in the acute myeloid sample is seen.** With bins of 50, 100 and 500 kb the background gives one
  copy of 7p and 7q against two of every other autosome, at 0.56 of their depth.
- **Mixed phenotype:** no change of an autosome with bins of 100 and 500 kb, as in the pipeline.
- **B-lymphoblastic:** the loss in 4q and the higher depth of distal Xq are found only with bins of 50 and 100 kb. The scale is wrong in
  all four runs: the commonest state of the genome is 3, 3, 7 or 6 copies.
- **The parts that the pipeline lacks could not be had.** Without phasing the tool states no purity, no ploidy and no ranked solutions.
  With phasing, on the panel windows, it loses one parent's copy although its own depths show both.
- **Emptied windows are read as lost with small bins.** With 50 kb, 17 Mb that hold only panel windows are called at zero copies, among
  them the windows of ETV6, RUNX1 and PTEN in every sample and that of IKZF1 in one. This would be a false homozygous loss.
- **It adds nothing that the pipeline does not have on these samples.**

## 1. Measurements (item 2)

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| phase sets on GRCh38, median | 39.9 kb | 48.2 kb | 41.1 kb |
| N50 | 215 kb | 224 kb | 209 kb |
| longest | 1.36 Mb | 1.50 Mb | 1.20 Mb |
| share of the panel in blocks of 100 kb or more | 0.601 | 0.615 | 0.599 |
| share of the panel in blocks of 300 kb or more | 0.270 | 0.295 | 0.249 |
| reads outside the panel, median aligned length | 501 | 500 | 497 |
| share of them below 1,000 aligned bases | 0.996 | 0.996 | 0.996 |
| mean depth outside the panel | 8.46x | 4.18x | 6.96x |

The panel is 176.3 Mb in 455 windows; with the margin of 10,000 bases 185.3 Mb are left out of the background. More than one tenth of the
panel lies in blocks of 100 kb or more, so arm B was run.

## 2. Arm A, chromosomes from the background

`--without-phasing --min-aligned-length 200`, change point detection, purity from 0.1. The trial asked for bins of 500 kb and 1 Mb. The
tool cuts a chromosome in steps of 25 bins, so with these two sizes it never cut inside an arm (41 segments, one for each arm). Two runs
with 50 and 100 kb were added for that reason. "Arms that differ" counts the arms of 41 in which more than 5 % of the bins stand at
another distance from the commonest state than the pipeline's copies of the arm; bins with more than 10 % removed are left out.

| | bin | commonest state (should be 2) | arms that differ | what differs |
|---|---|---|---|---|
| B-lymphoblastic | 50 kb | 3 | 17 | 19p whole, 22q in part, ends of many arms one lower |
| | 100 kb | 3 | 12 | 19p whole, 16p and ends of arms one lower |
| | 500 kb | 7 | 7 | 16p, 17q, 19p, 19q, 22q one lower, X |
| | 1 Mb | 6 | 9 | 4q, 6q, 13q one higher; 16p, 17q, 19p, 22q one lower, X |
| acute myeloid | 50 kb | 2 | 3 | zero copies in parts of 15q, 16p, 17q |
| | 100 kb | 2 | 1 | zero copies in a part of 15q |
| | 500 kb | 2 | 0 | none |
| | 1 Mb | 6 | 9 | 4q one higher; 16p, 17q, 19p, 22q one lower; 7 and X by 2 or 3 |
| mixed phenotype | 50 kb | 2 | 3 | zero copies in parts of 15q, 16p, 17q |
| | 100 kb | 2 | 1 | zero copies in a part of 15q |
| | 500 kb | 2 | 0 | none |
| | 1 Mb | 6 | 8 | 4q, 13q one higher; 16p, 17q, 19p, 22q one lower, X |

Where the scale is wrong, a small difference of depth by GC content (19p at 0.85 to 0.87, 22q at 0.89 to 0.91 of the median) is enough for
a step of one copy. Depth is not corrected for it.

**Emptied bins.** The depth of a bin falls with the share of it that was removed. Corrected for that share it is 0.94 to 0.99 of the other
bins. With 500 kb and 1 Mb no emptied window was called a loss. With 100 kb one was in each sample (chr6:28.80-33.80), with 50 kb eight
were in each sample, 17.05 Mb: the windows that hold PRDM16, the HLA region, CDK6 with SAMD9 and SAMD9L, EZH2, PTEN, ETV6 with CDKN1B, and
RUNX1; and the T-cell receptor beta locus, in the mixed phenotype sample IKZF1 in its place. They are left out of the comparison, the tool was not edited.

They also spoil the scale. Without them the depth of one copy, as the tool finds it, puts the genome at 2.8, 2.3 and 1.5 copies with 500 kb
and at 2.0, 2.3 and 2.0 with 1 Mb.

## 3. Against the pipeline

The pipeline's other hypotheses are readings at 1, 3 or 4 sets of chromosomes, or the same changes at half the purity.

| | pipeline, selected hypothesis | arm A | evidence for the pipeline | evidence for Wakhan |
|---|---|---|---|---|
| **B-lymphoblastic** (1 of 7) | 46,XY; one copy of 4q 163 to 189 Mb, two of Xq 88 to 154 Mb; ploidy 1.99, purity 0.76 | 50 and 100 kb: 4q 162.2 to 190.2 Mb one below the genome; X changes at 88.0 Mb. 500 kb and 1 Mb: neither is cut. Level 3, 7 or 6 | depth and alleles at panel sites | depth alone: 0.64 of the genome in 4q; Xp and proximal Xq 0.51, distal Xq 0.91 |
| the same, hypothesis 3 | 92 chromosomes, ploidy 3.98, purity 0.62, penalty 7.3 | not told apart from hypothesis 1 by the depth of the background | exact doubling, chosen by convention | no solution at ploidy 4 was offered |
| the same, hypotheses 4, 5, 6 | 69 chromosomes, purity 0.08 to 0.11, penalty 571 to 664 | the state 3 with small bins has their level | much worse fit in depth and alleles | only the scale of the tool; no allele was read |
| **acute myeloid** (1 of 7) | 45,XY,-7; ploidy 1.94, purity 0.89 | 50, 100 and 500 kb: 7 at one copy, X at one, the rest at two. 1 Mb: 7 at 3 or 4 of 6 | depth and alleles | depth of 7 is 0.56 of the genome, which fits a purity of about 0.87 |
| the same, hypothesis 2 | 44,XY,-7,-7 at purity 0.45, penalty 433 | not supported: 7 is at one copy, not at zero | | |
| **mixed phenotype** (1 of 4) | 46,XY, no altered segment, purity not estimable | 100 and 500 kb: every autosome at two, X at one | no change to read a purity from | the same: no purity |

**Rank of the solution that agrees best:** none can be given. Without phasing the tool writes one profile without purity, ploidy, score or
rank, and `--purity-range` has no effect. By size of bin, 500 kb agrees best in the acute myeloid and the mixed phenotype sample and 100 kb
in the B-lymphoblastic sample, there only after its state 3 is read as 2.

## 4. Arm B, copies of each parent in the panel windows

Only reads that touch the 112 windows of 300 kb or more, phased, change point detection, minimum block 300 kb and once 100 kb.

- With all chromosomes, and with chromosome 7 alone in bins of 50 kb, no run gave a solution. The cut of the segments needs about 10 Mb of
  covered bins on a chromosome, and most chromosomes have less in the panel. **4q of the B-lymphoblastic sample can therefore not be
  assessed.**
- Ten chromosomes, with 76 of the windows, in bins of 1 Mb gave one solution, rank 1, in each sample. The minimum block of 100 kb gave the same. Each run stopped
  after it was written, because no file of breakpoints was given.

| | solution, rank 1 of 1 | windows, pipeline to Wakhan (major to minor) | depth of the two parents in the tool's own table |
|---|---|---|---|
| B-lymphoblastic | ploidy 0.97, purity 0.99, score 0.2 | 75 windows: 1:1 to 1:0 | 40.8 and 41.1 |
| acute myeloid | ploidy 1.84, purity 0.95, score 0.2 | 63 windows: 1:1 to 2:0; the 12 windows on 7: 1:0 to 1:0 | 23.1 and 23.0; on 7 15.2 and 9.5 |
| mixed phenotype | ploidy 0.97, purity 0.98, score 0.2 | 75 windows: 1:1 to 1:0 | 34.0 and 34.0 |

The tool calls one parent's copy lost in every window of every sample. Its own depth of the two parents in the same windows is equal, and
so are the alleles the pipeline reads. The value 0 for the second parent appears first in the segments. The likely reason is that
about nine tenths of the bins of these chromosomes are empty in this input; it was not traced further in the code. The genes in these windows are therefore not compared one by one. For
the twelve windows on chromosome 7 of the acute myeloid sample, IKZF1, CDK6, SAMD9, EZH2, KMT2C and CUX1 among them, both tools say
one copy. As the same tool calls a lost copy everywhere, this is not evidence of its own.

## 5. Control: the defaults on the whole alignment of the acute myeloid sample

One solution, ploidy 0.96, purity 0.96, score 0.47, with a warning that it is outside the range. Nearly every window is 1:0, chromosome 7
does not differ from the others, X is at 0. The enriched windows set the scale and the short reads between them are thrown away. This is what
the two arms were meant to avoid.

## 6. Time and memory

| run | B-lymphoblastic | acute myeloid | mixed phenotype | memory |
|---|---|---|---|---|
| arm A, 500 kb | 12:57 | 6:26 | 10:29 | 45.6, 22.5, 35.8 GB |
| arm A, 1 Mb | 12:40 | 6:29 | 10:34 | the same |
| arm A, 100 kb | 12:03 | 6:09 | 10:20 | the same |
| arm A, 50 kb | 12:02 | 6:42 | 10:08 | the same |
| arm B, all chromosomes | 2:22 | 1:51 | 2:11 | 2.2, 1.3, 1.9 GB |
| arm B, ten chromosomes | 1:52 | 1:14 | 1:38 | the same |
| control | | 6:48 | | 19.5 GB |

Minutes and seconds, on 48 processors.

## 7. Does it add anything

Not on these samples. What it finds from the background, the loss of chromosome 7, the loss in 4q and the step on Xq, the pipeline has, with
the alleles, a purity and other hypotheses beside it. What would be new, the copies of each parent, did not work on panel windows.

If a trial goes on: the normals of the pan-heme panel through arm A with bins of 100 and 500 kb, as the trial says. Each change called there
is a false call. The steps at 19p, 22q, 16p and 17q above are what to look for first. The windows emptied by the removal have to be masked
before any loss is read. Nothing more is planned until the laboratory asks for it.

Testing here is regression only. Which calls are true is the laboratory's to judge.
