# The report after the audit of version 7 (written 30 December 2026)

A second reader audited the three generated reports. Every finding was checked against the code. The fixes stand on the branch
`fix/report-audit-v7`, which starts from `develop/v0.3` at 21103c2. They change the report and two published files. No call changes.

Base: `develop/v0.3` at f8a6676 or later, after the final timed run (`docs/speed/WORK.md`, points 19 and 20) has ended with every published
table equal. Before `docs/leukaemia_corrections/WORK.md`.

## A. Merge

1. Merge `fix/report-audit-v7` into `develop/v0.3`. Where the speed work touched the same lines (`conf/modules.config`,
   `workflows/al_awgs.nf`), keep both.
2. Make the constructed example and its pictures again on the machine, and run all tests. Every test has to pass.
3. Resume the final timed run with the merged code, in its own work folder. Only the table of the engine of the drug response, the steps
   that read it (`COLLECT_VERSIONS` and `PIPELINE_CHECKS` among them), the search of the code for gene names (`CODE_SYMBOLS`), the report and
   the page of the run may run again. Stop if any other step would. Time and trace of the timed run are
   saved under another name first.

## B. Prove

4. `cn_changes`, before and after, for each sample: the number of rows, how many have another name, how many had a reading before and
   have none now, and how many the other way round. No row has the name of a gene its interval does not meet. Look at the segment
   618.7 kb before IKZF1: it has to read "loss beside IKZF1".
5. Rearrangements: the events without a name that have the tier of a single-gene lesion now, by lesion.
6. Every other table: the cells are those of version 7, save for the starting views and the notes of the engine without web marks.

## C. Measure, change nothing

7. G6PD in the B-lymphoblastic sample: chrX:154533004 on GRCh38 has 69 reads and quality 0. Give the bases, the record of the caller
   and the alleles that need this position. The copy number of the terminal part of Xq is not stated there although a gain ends
   531 kb before the gene: give the bins between and the reason.
8. CYP2D6: the ratio to the sub-panel in every sample and normal there is. One sample has 0.52. No statement on a deletion of the gene
   can be made before the normals give its spread.
9. SLCO1B1 in the B-lymphoblastic sample: 35 of 35 positions are read and the engine gives no diplotype. Say why, and whether the
   engine gives its own answer for rs4149056 alone.
10. CDKN2A in the mixed phenotype sample: one variant has a consequence for one protein and the description of another transcript.
    Name both transcripts and the rule that chose each.
11. Places that come back in two or in all three samples: the losses without an exon near chr7:49.84, chr11:7.91, chr13:28.86 and chr3:130.87 Mb,
    the junctions of SAVANA alone at chrX:1307341, and the inversion chr9:3560193-4381289. Look for each in N1, N2 and N3.
    chrX:1307341 is the place where T2T lacks 41.6 kilobases of P2RY8 (`docs/leukaemia_corrections/WORK.md`, part C). The inversion
    is named an actionable JAK2 event in the rows outside the starting view. The B-lymphoblastic sample also has a deletion of PAR1
    from SAVANA alone on 2 reads, with the tier "defining" and reportable: give both its ends and say whether one is that place.
    Propose a remark for the annotator. Do not filter anything.
12. t(6;14)(q25;q32) stands in the mixed phenotype sample with 26 molecules and in the acute myeloid sample with 2. Compare the
    positions of the breaks. If they are the same, look at whether the two reads belong to the other sample: the barcodes, the scores
    of the barcodes and the flow cells of both.
13. The size of each report by folder.

**Stop after 13** and report in plain words. Samples are named by their lesion. No report leaves the machine without the word of the
laboratory.

## What was not taken over, and why

- All segments stay in the table of the changes. Those with a junction at both edges and an exon are highlighted, as the laboratory
  decided on 28 December.
- The drug response applies no rule of its own: a position without a call is never read as reference.
- An entry with a genotype and no stated effect allele stays "not assessed". The first page no longer counts it as not read.
- `duplications` is the table as the callers wrote it. `duplication_rows` is the readable one.
- Nothing enters the final report by itself.
- Green is the colour of one copy in every drawing.
