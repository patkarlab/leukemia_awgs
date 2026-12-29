# Second trial of Wakhan: the copies of each parent along whole chromosomes (written 29 December 2026)

A trial beside the pipeline, after the speed work (`docs/speed/WORK.md`). Nothing is wired in, no table and no report changes. The first
trial is `WAKHAN_RESULT.md` on `develop/v0.3`. It could not show the copies of each parent: the phased variants lay on the panel
only, and about nine tenths of the bins were empty. This trial removes both causes. **It has gates. At a gate that is not met, stop and report.**

## The idea

1. Everything on T2T. The alignments, the breakpoints of Severus and the files of Wakhan for genes and centromeres are on T2T, and there is a
   public set of 3,202 phased genomes made on T2T (Lalli and others, PMC11888259).
2. The background covers the whole genome at 4 to 8 times. Common variants are filled in and phased from it with that public set (QUILT2, which
   takes long reads). So phased variants exist between the targets too.
3. The panel is thinned to the depth of the background and not cut out. So no window is empty.

Read in the code of Wakhan 0.5.0 (commit 38ca70e): it takes the depth of each parent from the alleles at the heterozygous sites of the
file it is given, with its own count from the alignment, so the reads need no haplotype tags. It uses only blocks with a phase set (`PS`) of
at least `--min-phaseblock` (300 kb by default). The default of 1,000 for `--min-aligned-length` drops the rejected reads.

## Samples

Three leukaemia samples, from their T2T alignments, and the three normals of the pan-heme panel, from the alignments kept in
`/goast/leukemia_awgs_runs/2026-12_heme_normals` (only read, never changed). Each sample with its own panel file. Named by lesion, and N1, N2, N3.

| sample | what is known | what it tests |
|---|---|---|
| acute myeloid | whole chromosome 7 lost, purity about 0.89 | one parent's copy gone along both arms |
| B-lymphoblastic | loss in 4q, purity about 0.76 | a part of an arm |
| mixed phenotype | no change found | every autosome one copy from each parent |
| N1, N2, N3 | normal | every change called is false |

Chromosomes 1 to 22 only. X has no heterozygous sites in a man.

## A. Tools and data

1. Wakhan 0.5.0 in the environment of the first trial, unedited. QUILT2 in a new environment. Record versions and commits.
2. The phased set on T2T: folder `Phased_SHAPEIT5_v1.1` of the Human Pangenome bucket (`human-pangenomics`, CHM13v2.0, 1000 Genomes), and the
   recombination maps of the same work (Zenodo 14891074, GitHub JosephLalli/phasing_T2T). State address, size and checksum. If the server cannot reach it, or
   the free space would fall below 300 GB, stop and say so. Take single nucleotide variants with two alleles and a frequency of at least
   1 percent. Say how many people of South Asian origin are in the set.
3. Contig names and lengths must be those of `params.t2t_fasta`. Test it. No liftover.

## B. The evened alignment

4. For each sample, depth of the background: positions more than 10,000 bases from a target, as `bin/off_target_reads.py` measures distance.
   Then depth of the panel.
5. Keep every background read. Of the reads that touch the panel keep one random share, **the same for all windows of the sample**, so that the panel gets
   the depth of the background. By read name, seed fixed. Never a share for each window: that would erase the copy number of the window.
6. Report depth of the two parts afterwards, and the windows that still differ by more than a fifth.

## C. Phased common variants

7. QUILT2 on the evened alignment, chromosome by chromosome, with the set and maps of item 2. Keep sites it calls with good
   confidence (state its measure and the limit).
8. **Gate 1, is it right?** The reads on the panel that were not used in item 5 are the truth. At common sites with at least 20 of them:
   share of sites whose genotype agrees, separately for heterozygous sites. Then phase those sites from the same reads with WhatsHap and compare: switch errors for each
   100 heterozygous pairs, and the typical distance between two switches. Give it for each sample. Leave out the
   regions with a known change here and show them on their own.
   Met if, in the normals, at least 95 percent of the heterozygous sites agree and the median distance between switches is above 300 kb.
9. **Gate 2, does it survive a loss?** In a lost region with many blasts a heterozygous site shows almost one allele and may be called homozygous. For each
   chromosome: number of heterozygous sites for each megabase, against the mean of the three normals. Chromosome 7 of the acute myeloid sample and the lost part of
   4q of the B-lymphoblastic sample are the ones to look at. If a region keeps less than half of the expected sites, the tool cannot read
   the two parents there. Then write down that the loss shows as missing heterozygous sites, and continue only with the samples
   and regions that pass.
10. Write the phase sets. The program phases a whole chromosome as one piece, but switches occur. So cut it into blocks and give
    each block its own `PS`, an integer above 1: blocks of 500 kb, and in a second file of 1 Mb. Wakhan then turns blocks where
    the depths of the parents differ. Index, and check with `bcftools query -i 'PS>1'` that the sites are read.

## D. Wakhan

11. For each sample, command `all`: reference and alignment on T2T, `--tumor-phased-vcf` from item 10, its T2T files for genes and centromeres, `--contigs chr1-22`,
    `--min-aligned-length 200`, change point detection, purity from 0.1 to 1. Bins of 100 kb and 500 kb. With blocks of 500 kb and 1 Mb. That is four runs
    for each sample.
12. The best of the four settings, chosen on the normals alone, once more with the breakpoints of Severus of the pipeline (three leukaemia samples only).
13. No tuning on the leukaemia samples. What is chosen on the normals stands.

## E. What to report

14. **Gate 3, the result.** One table for each sample: every arm, copies of the two parents from Wakhan, copies and allele balance from the pipeline, purity and ploidy of both.
    - Normals and mixed phenotype: share of the autosomes at one copy from each parent. Aim: 98 percent or more, no change above 5 Mb.
    - Acute myeloid: 7p and 7q with one parent's copy gone, the other parent the same along the whole chromosome; the rest balanced.
    - B-lymphoblastic: the loss in 4q, with its edges against the pipeline's.
    - Purity against the pipeline's 0.89 and 0.76.
15. Look first at 19p, 22q, 16p and 17q, which stepped by content of G and C in the first trial. Wakhan does not correct for it.
16. Does the phase hold along a chromosome? Where the parents have equal copies nothing can tell them apart, and the order of the blocks is
    by chance. Say for each sample on which arms the result means something.
17. Does it add anything the pipeline does not have? Say it plainly, also if the answer is no. State agreement and difference, and do not call either side right.
18. Time, memory, disk. Report to `docs/copy_number_trials/WAKHAN_RESULT_2.md` on `develop/v0.3`, push, stop.

## Rules

At most 48 processors, at least 300 GB free. No job or file of the SPARSH session touched. No identifiers anywhere: phased variants identify a person, so the variant
files, the evened alignments and any picture of single sites stay on the server and go into no repository or upload. No panel file of the pan-heme panel
in this repository. No gene, sample or case in code. No force push, nothing to `main`.
