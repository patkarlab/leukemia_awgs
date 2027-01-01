# Second trial of Wakhan 0.5.0: phase by a reference panel, on the evened T2T background (1 January 2027)

The trial of `WAKHAN_TRIAL_2.md` (branch `design/report-layout`). It stood beside the pipeline: nothing is wired in, no table and no report changed.
Wakhan is tag 0.5.0, commit 38ca70e, unedited. Samples are named by lesion, normals as N1 to N3. This compares two tools on six samples. It does not
say which of the two is right. The variant files, the evened alignments and the pictures of single sites stay on the server.

## In short

- **Gate 1 is met.** Heterozygous sites filled in from 3,202 people agree with the reads at 99.4 %; one switch of the parents in about 600 to 700 kb.
- **Gate 2 is met but for one chromosome:** chromosome 7 of the acute myeloid sample keeps 43 % of the heterozygous sites. Its loss shows as missing sites, and the
  chromosome was left out, as the order says. So 7p and 7q could not be judged by Wakhan.
- **Gate 3 is met in part.** With the setting chosen on the normals, N1 to N3 and the mixed phenotype sample have one copy from each parent on 100 % of the autosomes, and so
  has the acute myeloid sample on the 21 chromosomes that were read. **The loss in 4q of the B-lymphoblastic sample is missed**, and that sample is read at four copies.
  With bins of 100 kb, a setting that is worse on the normals, the 4q loss is found with edges close to the pipeline's.
- **The steps by content of G and C at 19p, 22q, 16p and 17q are gone from the calls.** They are still in the depth.
- **It adds no change to what the pipeline has.** The method that fills in the sites shows one thing that no table of the pipeline marks: about 9 Mb of 4q without a second
  allele in the acute myeloid sample; a healthy normal has such a stretch too, in 1q (section 5).

## 1. What was done

| Step | What |
|---|---|
| Panel of people | 1000 Genomes on T2T-CHM13 v2.0, phased, 3,202 people (601 from South Asia), 13.2 GB, checksum right; single-base sites at 1 % or more; recombination maps of T2T |
| Evening | the reads over the enriched windows thinned to the depth of the background, by molecule; of the input 9.5 to 13.9 % are kept there. Depth afterwards 4.3 (acute myeloid), 8.7 (B-lymphoblastic), 7.1 (mixed phenotype), 6.8, 7.2 and 6.6 (N1 to N3) |
| Sites | QUILT2 2.0.4, 579 pieces of 5 Mb, 560 done, 18 with too few sites (centromeres and short arms), **one failed: chr13 9.75 to 15.25 Mb, 203 sites on a short arm, left out** |
| Blocks | the sites cut into phase sets of 500 kb and of 1 Mb |
| Wakhan | `all`, T2T, chromosomes 1 to 22, least aligned length 200, change point detection, purity 0.1 to 1, bins 100 and 500 kb |

**One setting had to differ from the order.** With bins of 500 kb the tool stopped with an error (`mean requires at least one data point`, `src/cna/loh.py`), because a stretch of 1 Mb, its
smallest stretch of lost heterozygosity, holds fewer than three bins. All runs with 500 kb have `--hets-loh-seg-size 2000000`; those with 100 kb keep the default. Runs without a file of breakpoints
end with an error after the solution is written; the runs with breakpoints end cleanly.

## 2. Gate 1: are the filled-in sites and their phase right?

Truth are the reads in the enriched windows, at full depth, with their phase by WhatsHap.

| | N1 | N2 | N3 | acute myeloid, unchanged | B-lymphoblastic, unchanged | mixed phenotype |
|---|---|---|---|---|---|---|
| heterozygous sites that agree, in the enriched windows | 99.43 % | 99.46 % | 99.36 % | 99.28 % | 99.46 % | 99.39 % |
| switches in 100 pairs of neighbours | 0.170 | 0.159 | 0.179 | 0.177 | 0.145 | 0.187 |
| kb for each switch | 616 | 687 | 608 | 624 | 735 | 582 |

Outside the windows there is no deep truth. There the thinned reads themselves were looked at in six unchanged stretches: at sites called heterozygous both alleles are seen, and a site shows one allele only in 1 to 5 %, where 1 to 4 % are expected by chance.

On chromosome 7 of the acute myeloid sample only 5.7 % of the sites called heterozygous are so in the reads.

## 3. Gate 2: are the heterozygous sites there?

Sites per Mb against the mean of the normals: every chromosome of every sample 92 to 107 %, **save chromosome 7 of the acute myeloid sample, 43 %** (252 against 586). The lost part of 4q in the
B-lymphoblastic sample keeps 71 to 126 % in its parts of 5 Mb and was read on.

## 4. Gate 3: the result

**The setting was chosen on the normals alone.** Bins of 500 kb: no part of any normal differs. Bins of 100 kb: 10 Mb of N2 (1p, 6p with HLA, 10p) and 11 Mb of N3 (1q) are called as one to four
copies of one parent and none of the other. There the sites themselves are on the tool's side in part: the stretch of N3 has 4 heterozygous sites per Mb where the others have about 550, those of N2 a tenth to a half. These are
stretches that a healthy person inherits alike from both parents. The copies given to them (1 + 0 at 1p, 2 + 0 at 6p, 3 + 0 at 10p, 4 + 0 at 1q) do not follow the depth, which is that of two copies, and in a report they would be false changes. Between blocks of 500 kb and 1 Mb nothing is to choose; 500 kb was taken, since the parents lie closer
together (0.37 against 0.41 % apart). The share is that of the arms without centromeres and without the short arms of 13, 14, 15, 21 and 22.

| | one copy from each parent: 500 kb bins, blocks 500 kb (**chosen**) | 500 kb, 1 Mb | 100 kb, 500 kb | 100 kb, 1 Mb | changes above 5 Mb, chosen setting |
|---|---|---|---|---|---|
| N1 | **100 %** | 100 % | 100 % | 100 % | none |
| N2 | **100 %** | 100 % | 99.6 % | 99.6 % | none |
| N3 | **100 %** | 100 % | 99.6 % | 99.6 % | none |
| mixed phenotype | **100 %** | 100 % | 100 % | 100 % | none |
| acute myeloid, without 7 | **100 %** | 100 % | 99.5 % | 0 %: all at 2 + 2 | none |
| B-lymphoblastic | **0 %: all at 2 + 2** | 100 % | 98.9 % | 98.9 % | the 4q loss is missed |

**Purity and ploidy**

| | Wakhan, chosen | 500 kb, 1 Mb | 100 kb, 500 kb | 100 kb, 1 Mb | pipeline |
|---|---|---|---|---|---|
| N1 to N3, mixed phenotype | 0.97; 2.0 | the same | 0.97; 2.0 | the same | not estimable, no change to read it from |
| acute myeloid, without 7 | 0.95; 2.0 | 0.95; 2.0 | 0.95; 2.01 | 0.64; 4.04 | 0.89; 1.94 |
| B-lymphoblastic | 0.83; 4.0 (second solution 0.38; 2.0) | 0.98; 2.0 | 0.66; 1.99 | 0.61; 1.99 | 0.76; 1.99 |

Wakhan gives 0.97 for three healthy people too. Where nothing is lost or gained its purity rests on nothing, and so does the 0.95 of the acute myeloid sample without chromosome 7. Only
the 0.66 and 0.61 rest on a change.

**The loss in 4q.** The pipeline has it from 163 to 189 Mb on GRCh38, in bins of 1 Mb.

| | start, T2T | on GRCh38 | copies |
|---|---|---|---|
| 100 kb, both blocks | 165.2 Mb | 161.9 Mb | 1 + 0, to the last bin |
| chosen, with the breakpoints of Severus | 168.6 Mb | 165.3 Mb | the piece is cut out, but read as 1 + 1 (beside 2 + 2), or as 0 + 0 in the second solution |
| chosen, and 500 kb with 1 Mb | not found | | |

Why it is missed: with bins of 500 kb the two parents do differ there, 1.8 against 3.7 reads deep, but the tool does not line its blocks up. The same parent is the deeper one in 28 of 48 bins only, so along the arm
the difference averages out (2.9 against 2.6), and the lower sum is not cut. With 100 kb the deeper parent is the same in 69 and 82 % of the bins (blocks of 1 Mb and 500 kb).

**With the breakpoints of Severus** (chosen setting, the three leukaemia samples): the mixed phenotype and the acute myeloid sample are unchanged; for the B-lymphoblastic see the table above.

**Content of G and C.** Depth of the arm against the median arm, N1 to N3 and the leukaemia samples: 19p 0.84 to 0.90, 22q 0.90 to 0.94, 17q 0.92 to 0.96, 16p 0.96 to 0.97. No run called a step at any of the four. As the parents are
read apart, a lower depth of both no longer makes a lost copy.

**Where does the phase mean something?** Only where the parents differ.

| | arms on which the order of the parents means something |
|---|---|
| N1, N2, N3, mixed phenotype | none: the parents have equal copies, and the order of the blocks is by chance |
| acute myeloid | none that was read; chromosome 7 is left out |
| B-lymphoblastic | 4q from about 165 Mb (T2T), with bins of 100 kb |

## 5. Does it add anything the pipeline does not have?

**Wakhan: no.** Where it is right about the normals it misses the one change it could have found. With small bins it finds that change, which the pipeline has with depth, alleles and a purity, and gives inherited stretches of two of three healthy people a wrong number of copies.
The copies of each parent, which were the aim, agree with the pipeline's wherever nothing is changed, and that is all they say.

**The filled-in sites: one observation.** In the acute myeloid sample 4q 117 to 126 Mb (T2T; 113.5 to 122.7 Mb on GRCh38) has 6 heterozygous sites per Mb where the other five have 546 to 645. The depth is that of two copies. The pipeline's own reading of pairs of
reads says the same, 7 of 525 sites differ where about 10 % would, but the stretch is shorter than those the pipeline marks, so no table names it. It can be a loss of one parent's copy with the other doubled, or a stretch the person was born with, like the 11 Mb in 1q of the healthy N3. Without a
sample in remission this cannot be told apart for certain. TET2 lies outside, at 105 Mb. Wakhan calls it four copies of one parent with 100 kb bins, which the depth does not support, and nothing with 500 kb.

## 6. Time, memory, disk

| Step | Time | Memory |
|---|---|---|
| evening | 2 to 4 minutes a sample | 5 GB |
| filling in the sites | 3.8 hours for all six with 44 processes | 2.3 GB a process |
| Wakhan, each run with 12 threads, four at a time | 19 to 28 minutes | 18.5 GB (acute myeloid) to 37 GB (B-lymphoblastic) |

Free disk before the download 981 GB, after the last run 775 GB, never below. The set of people and what was cut from it takes 33 GB, the evened alignments 164 GB, the 27 runs 33 GB. At most 48 processors. Nothing was deleted.

## 7. Every arm of every sample

"1 + 1" is one copy from each parent. The order of the two is by chance where they are equal. Blocks are 500 kb in both. Copies, minor share and reading of the pipeline are those of its selected hypothesis.

### N1

| arm | Wakhan, copies of the two parents, bins 500 kb | the same, bins 100 kb | depth of the two parents (500 kb) | pipeline: copies, parents | minor share at panel sites | reading of the alleles |
|---|---|---|---|---|---|---|
| 1p | 1 + 1 | 1 + 1 | 3.23, 3.29 | 2, 1:1 | 0.480 | balanced |
| 1q | 1 + 1 | 1 + 1 | 3.37, 3.35 | 2, 1:1 | 0.480 | balanced |
| 2p | 1 + 1 | 1 + 1 | 3.36, 3.35 | 2, 1:1 | 0.470 | balanced |
| 2q | 1 + 1 | 1 + 1 | 3.38, 3.40 | 2, 1:1 | 0.485 | balanced |
| 3p | 1 + 1 | 1 + 1 | 3.36, 3.38 | 2, 1:1 | 0.490 | balanced |
| 3q | 1 + 1 | 1 + 1 | 3.41, 3.43 | 2, 1:1 | 0.485 | balanced |
| 4p | 1 + 1 | 1 + 1 | 3.37, 3.40 | 2, 1:1 | 0.465 | balanced |
| 4q | 1 + 1 | 1 + 1 | 3.51, 3.51 | 2, 1:1 | 0.485 | balanced |
| 5p | 1 + 1 | 1 + 1 | 3.42, 3.43 | 2, 1:1 | 0.460 | balanced |
| 5q | 1 + 1 | 1 + 1 | 3.42, 3.41 | 2, 1:1 | 0.490 | balanced |
| 6p | 1 + 1 | 1 + 1 | 3.30, 3.32 | 2, 1:1 | 0.465 | balanced |
| 6q | 1 + 1 | 1 + 1 | 3.45, 3.45 | 2, 1:1 | 0.470 | balanced |
| 7p | 1 + 1 | 1 + 1 | 3.42, 3.33 | 2, 1:1 | 0.475 | balanced |
| 7q | 1 + 1 | 1 + 1 | 3.39, 3.41 | 2, 1:1 | 0.500 | balanced |
| 8p | 1 + 1 | 1 + 1 | 3.34, 3.25 | 2, 1:1 | 0.500 | balanced |
| 8q | 1 + 1 | 1 + 1 | 3.42, 3.43 | 2, 1:1 | 0.500 | balanced |
| 9p | 1 + 1 | 1 + 1 | 3.44, 3.48 | 2, 1:1 | 0.500 | balanced |
| 9q | 1 + 1 | 1 + 1 | 3.25, 3.26 | 2, 1:1 | 0.485 | balanced |
| 10p | 1 + 1 | 1 + 1 | 3.32, 3.32 | 2, 1:1 | 0.490 | balanced |
| 10q | 1 + 1 | 1 + 1 | 3.32, 3.30 | 2, 1:1 | 0.500 | balanced |
| 11p | 1 + 1 | 1 + 1 | 3.35, 3.38 | 2, 1:1 | 0.500 | balanced |
| 11q | 1 + 1 | 1 + 1 | 3.30, 3.33 | 2, 1:1 | 0.500 | balanced |
| 12p | 1 + 1 | 1 + 1 | 3.35, 3.46 | 2, 1:1 | 0.485 | balanced |
| 12q | 1 + 1 | 1 + 1 | 3.33, 3.36 | 2, 1:1 | 0.485 | balanced |
| 13q | 1 + 1 | 1 + 1 | 3.48, 3.43 | 2, 1:1 | 0.480 | balanced |
| 14q | 1 + 1 | 1 + 1 | 3.37, 3.38 | 2, 1:1 | 0.495 | balanced |
| 15q | 1 + 1 | 1 + 1 | 3.24, 3.29 | 2, 1:1 | 0.495 | balanced |
| 16p | 1 + 1 | 1 + 1 | 3.16, 3.24 | 2, 1:1 | 0.475 | balanced |
| 16q | 1 + 1 | 1 + 1 | 3.32, 3.27 | 2, 1:1 | 0.485 | balanced |
| 17p | 1 + 1 | 1 + 1 | 3.08, 3.09 | 2, 1:1 | 0.500 | balanced |
| 17q | 1 + 1 | 1 + 1 | 3.14, 3.16 | 2, 1:1 | 0.500 | balanced |
| 18p | 1 + 1 | 1 + 1 | 3.36, 3.38 | 2, 1:1 | 0.485 | balanced |
| 18q | 1 + 1 | 1 + 1 | 3.40, 3.39 | 2, 1:1 | 0.475 | balanced |
| 19p | 1 + 1 | 1 + 1 | 2.81, 2.82 | 2, 1:1 | 0.500 | balanced |
| 19q | 1 + 1 | 1 + 1 | 3.02, 2.99 | 2, 1:1 | 0.485 | balanced |
| 20p | 1 + 1 | 1 + 1 | 3.25, 3.32 | 2, 1:1 | 0.500 | balanced |
| 20q | 1 + 1 | 1 + 1 | 3.17, 3.12 | 2, 1:1 | 0.500 | balanced |
| 21q | 1 + 1 | 1 + 1 | 3.36, 3.46 | 2, 1:1 | 0.475 | balanced |
| 22q | 1 + 1 | 1 + 1 | 2.99, 2.98 | 2, 1:1 | 0.475 | balanced |

### N2

| arm | Wakhan, copies of the two parents, bins 500 kb | the same, bins 100 kb | depth of the two parents (500 kb) | pipeline: copies, parents | minor share at panel sites | reading of the alleles |
|---|---|---|---|---|---|---|
| 1p | 1 + 1 | 1 + 1 (98 %), 1 + 0 (2 %) | 3.52, 3.53 | 2, 1:1 | 0.475 | balanced |
| 1q | 1 + 1 | 1 + 1 | 3.59, 3.57 | 2, 1:1 | 0.490 | balanced |
| 2p | 1 + 1 | 1 + 1 | 3.55, 3.57 | 2, 1:1 | 0.480 | balanced |
| 2q | 1 + 1 | 1 + 1 | 3.57, 3.58 | 2, 1:1 | 0.500 | balanced |
| 3p | 1 + 1 | 1 + 1 | 3.59, 3.57 | 2, 1:1 | 0.495 | balanced |
| 3q | 1 + 1 | 1 + 1 | 3.62, 3.63 | 2, 1:1 | 0.480 | balanced |
| 4p | 1 + 1 | 1 + 1 | 3.59, 3.59 | 2, 1:1 | 0.490 | balanced |
| 4q | 1 + 1 | 1 + 1 | 3.70, 3.69 | 2, 1:1 | 0.475 | balanced |
| 5p | 1 + 1 | 1 + 1 | 3.65, 3.62 | 2, 1:1 | 0.470 | balanced |
| 5q | 1 + 1 | 1 + 1 | 3.60, 3.61 | 2, 1:1 | 0.490 | balanced |
| 6p | 1 + 1 | 1 + 1 (91 %), 2 + 0 (9 %) | 3.58, 3.51 | 2, 1:1 | 0.500 | balanced |
| 6q | 1 + 1 | 1 + 1 | 3.61, 3.63 | 2, 1:1 | 0.500 | balanced |
| 7p | 1 + 1 | 1 + 1 | 3.60, 3.59 | 2, 1:1 | 0.485 | balanced |
| 7q | 1 + 1 | 1 + 1 | 3.57, 3.59 | 2, 1:1 | 0.480 | balanced |
| 8p | 1 + 1 | 1 + 1 | 3.55, 3.53 | 2, 1:1 | 0.460 | balanced |
| 8q | 1 + 1 | 1 + 1 | 3.63, 3.64 | 2, 1:1 | 0.490 | balanced |
| 9p | 1 + 1 | 1 + 1 | 3.60, 3.65 | 2, 1:1 | 0.485 | balanced |
| 9q | 1 + 1 | 1 + 1 | 3.49, 3.53 | 2, 1:1 | 0.495 | balanced |
| 10p | 1 + 1 | 1 + 1 (92 %), 3 + 0 (8 %) | 3.56, 3.54 | 2, 1:1 | below 0.050 | one parent (acquired or constitutional) |
| 10q | 1 + 1 | 1 + 1 | 3.52, 3.51 | 2, 1:1 | 0.500 | balanced |
| 11p | 1 + 1 | 1 + 1 | 3.59, 3.67 | 2, 1:1 | 0.500 | balanced |
| 11q | 1 + 1 | 1 + 1 | 3.54, 3.58 | 2, 1:1 | 0.500 | balanced |
| 12p | 1 + 1 | 1 + 1 | 3.65, 3.61 | 2, 1:1 | 0.480 | balanced |
| 12q | 1 + 1 | 1 + 1 | 3.58, 3.53 | 2, 1:1 | 0.500 | balanced |
| 13q | 1 + 1 | 1 + 1 | 3.64, 3.67 | 2, 1:1 | 0.500 | balanced |
| 14q | 1 + 1 | 1 + 1 | 3.59, 3.55 | 2, 1:1 | 0.485 | balanced |
| 15q | 1 + 1 | 1 + 1 | 3.50, 3.49 | 2, 1:1 | 0.475 | balanced |
| 16p | 1 + 1 | 1 + 1 | 3.41, 3.44 | 2, 1:1 | 0.500 | balanced |
| 16q | 1 + 1 | 1 + 1 | 3.50, 3.50 | 2, 1:1 | 0.485 | balanced |
| 17p | 1 + 1 | 1 + 1 | 3.33, 3.43 | 2, 1:1 | 0.500 | balanced |
| 17q | 1 + 1 | 1 + 1 | 3.36, 3.37 | 2, 1:1 | 0.490 | balanced |
| 18p | 1 + 1 | 1 + 1 | 3.56, 3.61 | 2, 1:1 | 0.500 | balanced |
| 18q | 1 + 1 | 1 + 1 | 3.59, 3.60 | 2, 1:1 | 0.470 | balanced |
| 19p | 1 + 1 | 1 + 1 | 3.09, 3.07 | 2, 1:1 | 0.485 | balanced |
| 19q | 1 + 1 | 1 + 1 | 3.37, 3.27 | 2, 1:1 | 0.480 | balanced |
| 20p | 1 + 1 | 1 + 1 | 3.53, 3.54 | 2, 1:1 | 0.480 | balanced |
| 20q | 1 + 1 | 1 + 1 | 3.45, 3.41 | 2, 1:1 | 0.500 | balanced |
| 21q | 1 + 1 | 1 + 1 | 3.57, 3.54 | 2, 1:1 | 0.500 | balanced |
| 22q | 1 + 1 | 1 + 1 | 3.26, 3.34 | 2, 1:1 | 0.480 | balanced |

### N3

| arm | Wakhan, copies of the two parents, bins 500 kb | the same, bins 100 kb | depth of the two parents (500 kb) | pipeline: copies, parents | minor share at panel sites | reading of the alleles |
|---|---|---|---|---|---|---|
| 1p | 1 + 1 | 1 + 1 | 3.20, 3.21 | 2, 1:1 | 0.475 | balanced |
| 1q | 1 + 1 | 1 + 1 (89 %), 4 + 0 (11 %) | 3.21, 3.29 | 2, 1:1 | 0.500 | balanced |
| 2p | 1 + 1 | 1 + 1 | 3.26, 3.25 | 2, 1:1 | 0.500 | balanced |
| 2q | 1 + 1 | 1 + 1 | 3.28, 3.28 | 2, 1:1 | 0.500 | balanced |
| 3p | 1 + 1 | 1 + 1 | 3.29, 3.23 | 2, 1:1 | 0.495 | balanced |
| 3q | 1 + 1 | 1 + 1 | 3.29, 3.28 | 2, 1:1 | 0.480 | balanced |
| 4p | 1 + 1 | 1 + 1 | 3.30, 3.26 | 2, 1:1 | 0.475 | balanced |
| 4q | 1 + 1 | 1 + 1 | 3.35, 3.35 | 2, 1:1 | 0.500 | balanced |
| 5p | 1 + 1 | 1 + 1 | 3.29, 3.31 | 2, 1:1 | 0.455 | balanced |
| 5q | 1 + 1 | 1 + 1 | 3.28, 3.28 | 2, 1:1 | 0.485 | balanced |
| 6p | 1 + 1 | 1 + 1 | 3.18, 3.19 | 2, 1:1 | 0.500 | balanced |
| 6q | 1 + 1 | 1 + 1 | 3.32, 3.34 | 2, 1:1 | 0.475 | balanced |
| 7p | 1 + 1 | 1 + 1 | 3.27, 3.23 | 2, 1:1 | 0.485 | balanced |
| 7q | 1 + 1 | 1 + 1 | 3.28, 3.27 | 2, 1:1 | 0.485 | balanced |
| 8p | 1 + 1 | 1 + 1 | 3.20, 3.29 | 2, 1:1 | 0.480 | balanced |
| 8q | 1 + 1 | 1 + 1 | 3.30, 3.30 | 2, 1:1 | 0.485 | balanced |
| 9p | 1 + 1 | 1 + 1 | 3.32, 3.37 | 2, 1:1 | 0.500 | balanced |
| 9q | 1 + 1 | 1 + 1 | 3.18, 3.14 | 2, 1:1 | 0.500 | balanced |
| 10p | 1 + 1 | 1 + 1 | 3.23, 3.20 | 2, 1:1 | 0.470 | balanced |
| 10q | 1 + 1 | 1 + 1 | 3.20, 3.20 | 2, 1:1 | 0.500 | balanced |
| 11p | 1 + 1 | 1 + 1 | 3.29, 3.29 | 2, 1:1 | 0.485 | balanced |
| 11q | 1 + 1 | 1 + 1 | 3.26, 3.21 | 2, 1:1 | 0.480 | balanced |
| 12p | 1 + 1 | 1 + 1 | 3.28, 3.28 | 2, 1:1 | 0.500 | balanced |
| 12q | 1 + 1 | 1 + 1 | 3.27, 3.23 | 2, 1:1 | 0.485 | balanced |
| 13q | 1 + 1 | 1 + 1 | 3.33, 3.31 | 2, 1:1 | 0.500 | balanced |
| 14q | 1 + 1 | 1 + 1 | 3.25, 3.26 | 2, 1:1 | 0.485 | balanced |
| 15q | 1 + 1 | 1 + 1 | 3.17, 3.18 | 2, 1:1 | 0.475 | balanced |
| 16p | 1 + 1 | 1 + 1 | 3.03, 3.11 | 2, 1:1 | 0.500 | balanced |
| 16q | 1 + 1 | 1 + 1 | 3.15, 3.17 | 2, 1:1 | 0.485 | balanced |
| 17p | 1 + 1 | 1 + 1 | 3.07, 3.05 | 2, 1:1 | 0.465 | balanced |
| 17q | 1 + 1 | 1 + 1 | 3.00, 3.01 | 2, 1:1 | 0.485 | balanced |
| 18p | 1 + 1 | 1 + 1 | 3.23, 3.21 | 2, 1:1 | 0.500 | balanced |
| 18q | 1 + 1 | 1 + 1 | 3.29, 3.32 | 2, 1:1 | 0.500 | balanced |
| 19p | 1 + 1 | 1 + 1 | 2.76, 2.80 | 2, 1:1 | 0.480 | balanced |
| 19q | 1 + 1 | 1 + 1 | 3.01, 2.98 | 2, 1:1 | 0.475 | balanced |
| 20p | 1 + 1 | 1 + 1 | 3.23, 3.19 | 2, 1:1 | 0.485 | balanced |
| 20q | 1 + 1 | 1 + 1 | 3.06, 3.01 | 2, 1:1 | 0.490 | balanced |
| 21q | 1 + 1 | 1 + 1 | 3.25, 3.26 | 2, 1:1 | 0.500 | balanced |
| 22q | 1 + 1 | 1 + 1 | 2.93, 2.86 | 2, 1:1 | 0.500 | balanced |

### Mixed phenotype

| arm | Wakhan, copies of the two parents, bins 500 kb | the same, bins 100 kb | depth of the two parents (500 kb) | pipeline: copies, parents | minor share at panel sites | reading of the alleles |
|---|---|---|---|---|---|---|
| 1p | 1 + 1 | 1 + 1 | 3.47, 3.45 | 2, 1:1 | 0.480 | balanced |
| 1q | 1 + 1 | 1 + 1 | 3.49, 3.48 | 2, 1:1 | 0.475 | balanced |
| 2p | 1 + 1 | 1 + 1 | 3.56, 3.54 | 2, 1:1 | 0.485 | balanced |
| 2q | 1 + 1 | 1 + 1 | 3.52, 3.53 | 2, 1:1 | 0.500 | balanced |
| 3p | 1 + 1 | 1 + 1 | 3.53, 3.51 | 2, 1:1 | 0.495 | balanced |
| 3q | 1 + 1 | 1 + 1 | 3.53, 3.54 | 2, 1:1 | 0.485 | balanced |
| 4p | 1 + 1 | 1 + 1 | 3.54, 3.52 | 2, 1:1 | 0.480 | balanced |
| 4q | 1 + 1 | 1 + 1 | 3.63, 3.63 | 2, 1:1 | 0.500 | balanced |
| 5p | 1 + 1 | 1 + 1 | 3.65, 3.57 | 2, 1:1 | 0.465 | balanced |
| 5q | 1 + 1 | 1 + 1 | 3.56, 3.57 | 2, 1:1 | 0.500 | balanced |
| 6p | 1 + 1 | 1 + 1 | 3.45, 3.44 | 2, 1:1 | 0.480 | balanced |
| 6q | 1 + 1 | 1 + 1 | 3.63, 3.57 | 2, 1:1 | 0.485 | balanced |
| 7p | 1 + 1 | 1 + 1 | 3.54, 3.52 | 2, 1:1 | 0.475 | balanced |
| 7q | 1 + 1 | 1 + 1 | 3.55, 3.55 | 2, 1:1 | 0.485 | balanced |
| 8p | 1 + 1 | 1 + 1 | 3.46, 3.53 | 2, 1:1 | 0.495 | balanced |
| 8q | 1 + 1 | 1 + 1 | 3.56, 3.56 | 2, 1:1 | 0.500 | balanced |
| 9p | 1 + 1 | 1 + 1 | 3.60, 3.60 | 2, 1:1 | 0.500 | balanced |
| 9q | 1 + 1 | 1 + 1 | 3.44, 3.48 | 2, 1:1 | 0.495 | balanced |
| 10p | 1 + 1 | 1 + 1 | 3.48, 3.49 | 2, 1:1 | 0.465 | balanced |
| 10q | 1 + 1 | 1 + 1 | 3.47, 3.49 | 2, 1:1 | 0.475 | balanced |
| 11p | 1 + 1 | 1 + 1 | 3.58, 3.55 | 2, 1:1 | 0.500 | balanced |
| 11q | 1 + 1 | 1 + 1 | 3.52, 3.50 | 2, 1:1 | 0.485 | balanced |
| 12p | 1 + 1 | 1 + 1 | 3.46, 3.52 | 2, 1:1 | 0.500 | balanced |
| 12q | 1 + 1 | 1 + 1 | 3.54, 3.50 | 2, 1:1 | 0.480 | balanced |
| 13q | 1 + 1 | 1 + 1 | 3.63, 3.59 | 2, 1:1 | 0.475 | balanced |
| 14q | 1 + 1 | 1 + 1 | 3.52, 3.53 | 2, 1:1 | 0.480 | balanced |
| 15q | 1 + 1 | 1 + 1 | 3.41, 3.44 | 2, 1:1 | 0.470 | balanced |
| 16p | 1 + 1 | 1 + 1 | 3.36, 3.36 | 2, 1:1 | 0.500 | balanced |
| 16q | 1 + 1 | 1 + 1 | 3.42, 3.45 | 2, 1:1 | 0.455 | balanced |
| 17p | 1 + 1 | 1 + 1 | 3.27, 3.37 | 2, 1:1 | 0.480 | balanced |
| 17q | 1 + 1 | 1 + 1 | 3.37, 3.38 | 2, 1:1 | 0.460 | balanced |
| 18p | 1 + 1 | 1 + 1 | 3.58, 3.52 | 2, 1:1 | 0.455 | balanced |
| 18q | 1 + 1 | 1 + 1 | 3.56, 3.58 | 2, 1:1 | 0.500 | balanced |
| 19p | 1 + 1 | 1 + 1 | 3.16, 3.20 | 2, 1:1 | 0.500 | balanced |
| 19q | 1 + 1 | 1 + 1 | 3.35, 3.33 | 2, 1:1 | 0.465 | balanced |
| 20p | 1 + 1 | 1 + 1 | 3.49, 3.49 | 2, 1:1 | 0.480 | balanced |
| 20q | 1 + 1 | 1 + 1 | 3.35, 3.31 | 2, 1:1 | 0.500 | balanced |
| 21q | 1 + 1 | 1 + 1 | 3.56, 3.53 | 2, 1:1 | 0.500 | balanced |
| 22q | 1 + 1 | 1 + 1 | 3.23, 3.27 | 2, 1:1 | 0.470 | balanced |

### B-lymphoblastic

| arm | Wakhan, copies of the two parents, bins 500 kb | the same, bins 100 kb | depth of the two parents (500 kb) | pipeline: copies, parents | minor share at panel sites | reading of the alleles |
|---|---|---|---|---|---|---|
| 1p | 2 + 2 | 1 + 1 | 4.17, 4.14 | 2, 1:1 | 0.500 | balanced |
| 1q | 2 + 2 | 1 + 1 | 4.26, 4.29 | 2, 1:1 | 0.500 | balanced |
| 2p | 2 + 2 | 1 + 1 | 4.31, 4.26 | 2, 1:1 | 0.500 | balanced |
| 2q | 2 + 2 | 1 + 1 | 4.35, 4.33 | 2, 1:1 | 0.490 | balanced |
| 3p | 2 + 2 | 1 + 1 | 4.29, 4.31 | 2, 1:1 | 0.480 | balanced |
| 3q | 2 + 2 | 1 + 1 | 4.34, 4.36 | 2, 1:1 | 0.495 | balanced |
| 4p | 2 + 2 | 1 + 1 | 4.35, 4.36 | 2, 1:1 | 0.500 | balanced |
| 4q | 2 + 2 | 1 + 1 (79 %), 0 + 1 (21 %) | 4.45, 4.43 | 2, 1:1 | 0.495 | balanced |
| 5p | 2 + 2 | 1 + 1 | 4.42, 4.38 | 2, 1:1 | 0.465 | balanced |
| 5q | 2 + 2 | 1 + 1 | 4.35, 4.36 | 2, 1:1 | 0.480 | balanced |
| 6p | 2 + 2 | 1 + 1 | 4.22, 4.14 | 2, 1:1 | 0.445 | balanced |
| 6q | 2 + 2 | 1 + 1 | 4.43, 4.38 | 2, 1:1 | 0.480 | balanced |
| 7p | 2 + 2 | 1 + 1 | 4.35, 4.29 | 2, 1:1 | 0.500 | balanced |
| 7q | 2 + 2 | 1 + 1 | 4.30, 4.30 | 2, 1:1 | 0.500 | balanced |
| 8p | 2 + 2 | 1 + 1 | 4.23, 4.28 | 2, 1:1 | 0.500 | balanced |
| 8q | 2 + 2 | 1 + 1 | 4.36, 4.31 | 2, 1:1 | 0.465 | balanced |
| 9p | 2 + 2 | 1 + 1 | 4.47, 4.46 | 2, 1:1 | 0.500 | balanced |
| 9q | 2 + 2 | 1 + 1 | 4.21, 4.23 | 2, 1:1 | 0.475 | balanced |
| 10p | 2 + 2 | 1 + 1 | 4.18, 4.25 | 2, 1:1 | 0.485 | balanced |
| 10q | 2 + 2 | 1 + 1 | 4.17, 4.23 | 2, 1:1 | 0.490 | balanced |
| 11p | 2 + 2 | 1 + 1 | 4.37, 4.33 | 2, 1:1 | 0.500 | balanced |
| 11q | 2 + 2 | 1 + 1 | 4.22, 4.28 | 2, 1:1 | 0.500 | balanced |
| 12p | 2 + 2 | 1 + 1 | 4.33, 4.20 | 2, 1:1 | 0.480 | balanced |
| 12q | 2 + 2 | 1 + 1 | 4.25, 4.26 | 2, 1:1 | 0.500 | balanced |
| 13q | 2 + 2 | 1 + 1 | 4.39, 4.38 | 2, 1:1 | 0.480 | balanced |
| 14q | 2 + 2 | 1 + 1 | 4.28, 4.32 | 2, 1:1 | 0.480 | balanced |
| 15q | 2 + 2 | 1 + 1 | 4.14, 4.20 | 2, 1:1 | 0.500 | balanced |
| 16p | 2 + 2 | 1 + 1 | 4.05, 4.07 | 2, 1:1 | 0.475 | balanced |
| 16q | 2 + 2 | 1 + 1 | 4.24, 4.14 | 2, 1:1 | 0.490 | balanced |
| 17p | 2 + 2 | 1 + 1 | 3.94, 3.97 | 2, 1:1 | 0.475 | balanced |
| 17q | 2 + 2 | 1 + 1 | 3.96, 4.00 | 2, 1:1 | 0.490 | balanced |
| 18p | 2 + 2 | 1 + 1 | 4.16, 4.30 | 2, 1:1 | 0.495 | balanced |
| 18q | 2 + 2 | 1 + 1 | 4.39, 4.39 | 2, 1:1 | 0.500 | balanced |
| 19p | 2 + 2 | 1 + 1 | 3.75, 3.72 | 2, 1:1 | 0.475 | balanced |
| 19q | 2 + 2 | 1 + 1 | 4.01, 4.02 | 2, 1:1 | 0.500 | balanced |
| 20p | 2 + 2 | 1 + 1 | 4.22, 4.23 | 2, 1:1 | 0.500 | balanced |
| 20q | 2 + 2 | 1 + 1 | 4.00, 4.00 | 2, 1:1 | 0.475 | balanced |
| 21q | 2 + 2 | 1 + 1 | 4.30, 4.36 | 2, 1:1 | 0.500 | balanced |
| 22q | 2 + 2 | 1 + 1 | 3.90, 3.92 | 2, 1:1 | 0.485 | balanced |

### Acute myeloid

| arm | Wakhan, copies of the two parents, bins 500 kb | the same, bins 100 kb | depth of the two parents (500 kb) | pipeline: copies, parents | minor share at panel sites | reading of the alleles |
|---|---|---|---|---|---|---|
| 1p | 1 + 1 | 1 + 1 | 2.14, 2.18 | 2, 1:1 | 0.490 | balanced |
| 1q | 1 + 1 | 1 + 1 | 2.19, 2.19 | 2, 1:1 | 0.500 | balanced |
| 2p | 1 + 1 | 1 + 1 | 2.20, 2.18 | 2, 1:1 | 0.500 | balanced |
| 2q | 1 + 1 | 1 + 1 (98 %), 4 + 0 (2 %) | 2.21, 2.21 | 2, 1:1 | 0.470 | balanced |
| 3p | 1 + 1 | 1 + 1 | 2.20, 2.19 | 2, 1:1 | 0.500 | balanced |
| 3q | 1 + 1 | 1 + 1 | 2.24, 2.20 | 2, 1:1 | 0.485 | balanced |
| 4p | 1 + 1 | 1 + 1 | 2.19, 2.19 | 2, 1:1 | 0.500 | balanced |
| 4q | 1 + 1 | 1 + 1 (93 %), 4 + 0 (7 %) | 2.27, 2.24 | 2, 1:1 | 0.485 | balanced |
| 5p | 1 + 1 | 1 + 1 | 2.20, 2.17 | 2, 1:1 | below 0.050 | one parent (acquired or constitutional) |
| 5q | 1 + 1 | 1 + 1 | 2.23, 2.22 | 2, 1:1 | 0.475 | balanced |
| 6p | 1 + 1 | 1 + 1 | 2.13, 2.15 | 2, 1:1 | 0.455 | balanced |
| 6q | 1 + 1 | 1 + 1 | 2.23, 2.21 | 2, 1:1 | 0.470 | balanced |
| 7p | left out | left out |  | 1, 1:0 | 0.095 | one parent |
| 7q | left out | left out |  | 1, 1:0 | 0.100 | one parent |
| 8p | 1 + 1 | 1 + 1 | 2.17, 2.19 | 2, 1:1 | 0.500 | balanced |
| 8q | 1 + 1 | 1 + 1 | 2.22, 2.22 | 2, 1:1 | 0.500 | balanced |
| 9p | 1 + 1 | 1 + 1 | 2.24, 2.23 | 2, 1:1 | 0.500 | balanced |
| 9q | 1 + 1 | 1 + 1 | 2.16, 2.16 | 2, 1:1 | 0.500 | balanced |
| 10p | 1 + 1 | 1 + 1 | 2.20, 2.19 | 2, 1:1 | below 0.050 | one parent (acquired or constitutional) |
| 10q | 1 + 1 | 1 + 1 | 2.14, 2.15 | 2, 1:1 | 0.500 | balanced |
| 11p | 1 + 1 | 1 + 1 | 2.19, 2.23 | 2, 1:1 | 0.470 | balanced |
| 11q | 1 + 1 | 1 + 1 | 2.18, 2.17 | 2, 1:1 | 0.485 | balanced |
| 12p | 1 + 1 | 1 + 1 | 2.19, 2.21 | 2, 1:1 | 0.500 | balanced |
| 12q | 1 + 1 | 1 + 1 | 2.19, 2.21 | 2, 1:1 | 0.485 | balanced |
| 13q | 1 + 1 | 1 + 1 | 2.23, 2.21 | 2, 1:1 | 0.500 | balanced |
| 14q | 1 + 1 | 1 + 1 | 2.17, 2.19 | 2, 1:1 | 0.475 | balanced |
| 15q | 1 + 1 | 1 + 1 | 2.15, 2.17 | 2, 1:1 | 0.470 | balanced |
| 16p | 1 + 1 | 1 + 1 | 2.09, 2.12 | 2, 1:1 | 0.500 | balanced |
| 16q | 1 + 1 | 1 + 1 | 2.12, 2.16 | 2, 1:1 | 0.460 | balanced |
| 17p | 1 + 1 | 1 + 1 | 2.11, 2.10 | 2, 1:1 | 0.475 | balanced |
| 17q | 1 + 1 | 1 + 1 | 2.06, 2.08 | 2, 1:1 | 0.480 | balanced |
| 18p | 1 + 1 | 1 + 1 | 2.18, 2.14 | 2, 1:1 | 0.455 | balanced |
| 18q | 1 + 1 | 1 + 1 | 2.20, 2.16 | 2, 1:1 | 0.500 | balanced |
| 19p | 1 + 1 | 1 + 1 | 1.97, 1.96 | 2, 1:1 | 0.460 | balanced |
| 19q | 1 + 1 | 1 + 1 | 2.08, 2.05 | 2, 1:1 | 0.480 | balanced |
| 20p | 1 + 1 | 1 + 1 | 2.16, 2.18 | 2, 1:1 | 0.500 | balanced |
| 20q | 1 + 1 | 1 + 1 | 2.08, 2.06 | 2, 1:1 | 0.465 | balanced |
| 21q | 1 + 1 | 1 + 1 | 2.14, 2.12 | 2, 1:1 | 0.485 | balanced |
| 22q | 1 + 1 | 1 + 1 | 2.03, 2.05 | 2, 1:1 | 0.475 | balanced |

Testing here is regression only. Which calls are true is the laboratory's to judge.
