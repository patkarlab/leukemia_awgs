# Stretches with one allele only

A cell can lose the copy of one parent and keep two copies of the other. The depth does not change, and no junction need be there. Only the
alleles show it. `bin/one_allele.py` reads them, for every sample of a panel with a copy number, as a step beside the others. Nothing is filled in from other
people: the reads of the sample itself are asked, at every common single-base site, whether both bases are there.

## The sites

`tools/make_common_sites.py` made the table once, from the public set of the 1000 Genomes Project (3,202 people, GRCh38): single bases, two alleles,
the rarer one at 5 per cent or more, outside duplicated regions and outside what the copy number leaves out. It holds 5,978,131 sites, about
2,000 in a million bases, of which a healthy person has both alleles at some 580. The table lies on the server (`params.one_allele_refs`); the repository holds its checksum
(`assets/one_allele_reference_files.tsv`). It names no person.

## How a stretch is found and told apart

The head of `bin/one_allele.py` says it in full. In short: bins of 100,000 bases; in each the reads are weighed under levels of the minor share, and
under how many of the sites have two alleles at all; one path through the bins of a chromosome, every change of level at the same price. Depth
takes no part in finding the stretch. Afterwards depth and minor share together say which of two kinds it is:

| kind | copies | in the table |
|---|---|---|
| loss of one copy | one | named as the copy number names it |
| one allele, copies not lost | two or more, all of one parent | the new kind |

A gain is not written, for both alleles are there.

A stretch is written from 5 Mb on, and from 3 Mb on where it holds or touches a gene the panel marks. Length is counted in whole bins with 100 sites or
more, so a centromere adds nothing to it; 5 Mb then read as 4.5 to 4.9, and the rule is set to that. All numbers are rows of `assets/one_allele_rules.tsv`, and provisional until there are more than three normals.

## How short a stretch can be read

`tools/measure_one_allele.py` takes one copy away from the reads of a normal, over a stretch of known length and in a known share of the cells, puts reads of the other copy in
its place, and lets the step look. Places were drawn over the whole genome, anew for every depth. In each
field first the part of 100 that was found (half of it or more), then the part that is long enough to be written: from 5 Mb on at any place, for 3 and 4 Mb
at a marked gene. N1 and N3 have 6 reads at a site, N2 has 7; fewer were drawn from the same reads.

| length | share of the cells | 4 reads at a site, 3 x 66 made | 6 reads, 3 x 66 made | 7 reads, 66 made |
|---|---|---|---|---|
| 1 Mb | 100 % | 4 / - | 2 / - | 5 / - |
| 1 Mb | 50 % | 57 / - | 93 / - | 94 / - |
| 1 Mb | 30 % | 10 / - | 19 / - | 24 / - |
| 2 Mb | 100 % | 98 / - | 99 / - | 100 / - |
| 2 Mb | 50 % | 96 / - | 100 / - | 100 / - |
| 2 Mb | 30 % | 23 / - | 63 / - | 76 / - |
| 3 Mb | 100 % | 100 / 93 | 100 / 97 | 100 / 98 |
| 3 Mb | 50 % | 99 / 85 | 100 / 93 | 100 / 89 |
| 3 Mb | 30 % | 40 / 23 | 86 / 60 | 92 / 73 |
| 4 Mb | 100 % | 100 / 100 | 100 / 100 | 100 / 100 |
| 4 Mb | 50 % | 100 / 99 | 100 / 99 | 100 / 100 |
| 4 Mb | 30 % | 61 / 56 | 98 / 95 | 100 / 98 |
| 5 Mb | 100 % | 100 / 96 | 100 / 97 | 100 / 100 |
| 5 Mb | 50 % | 100 / 86 | 100 / 94 | 100 / 95 |
| 5 Mb | 30 % | 75 / 44 | 100 / 82 | 100 / 73 |
| 6 Mb | 100 % | 100 / 100 | 100 / 100 | 100 / 100 |
| 6 Mb | 50 % | 100 / 98 | 100 / 100 | 100 / 98 |
| 6 Mb | 30 % | 80 / 68 | 100 / 95 | 100 / 97 |
| 10 Mb | 100 % | 100 / 100 | 100 / 100 | 100 / 100 |
| 10 Mb | 50 % | 100 / 100 | 100 / 100 | 100 / 100 |
| 10 Mb | 30 % | 99 / 99 | 100 / 99 | 100 / 100 |
| 30 Mb | 100 % | 100 / 100 | 100 / 100 | 100 / 100 |
| 30 Mb | 50 % | 100 / 100 | 100 / 100 | 100 / 100 |
| 30 Mb | 30 % | 100 / 100 | 100 / 100 | 100 / 100 |

- In half of the cells or more a stretch of 3 Mb is found at 4 reads already. It is written for 6 Mb or more at 97 per cent or better, for 5 Mb at 86 to 100, for 3 Mb at a marked gene at 85 to 98.
- In 30 per cent of the cells 6 reads are needed: 6 Mb are then written in 95 of 100, 5 Mb in 73 to 82, 3 Mb at a marked gene in 60 to 73. At 4 reads only stretches of 10 Mb are safe.
- 2 Mb can be found, but are not written: healthy people have such stretches themselves (below).
- 1 Mb in all cells looks like the short stretches every healthy person has, and is not told from them.
- The edges are off by 0.1 Mb (median), in 30 per cent of the cells by 0.1 to 0.9.
- None of the normals has 8 reads at a site in the middle of the genome; 7 is the most that could be measured.

## What healthy people show

With the limits as they are: the first normal has no stretch of 2.5 Mb or more; the second has four of 2.7 to 3.2 Mb; the third has one
of 12.8 Mb on the long arm of chromosome 1. So a stretch of 3 Mb alone is nothing, and even one of 10 Mb can be inherited. The weights were also
taken from two normals and used on the third, each in turn: no weight moved by more than 0.01, and the same stretches were found.

## Acquired or inherited

The program does not decide it. Beside a stretch stand:

- the share of the cells that have it, and the share of tumour cells of the sample;
- the rest of the second allele. Had the tumour acquired the stretch, its normal cells would still show both alleles: at 89 per cent tumour cells about 5 in 100 reads.
  The table says whether that rest is there, is smaller or larger, or is missing;
- how many of the normals have a stretch at the place;
- where this does not settle it: "acquired or inherited cannot be told from this sample alone". A rest that is missing speaks for an inherited stretch, and is no proof.
- several of them: where stretches whose copies are not lost lie on three chromosomes or more and show no rest of the second allele, the table and the card name these chromosomes and say
  once: "several such stretches on different chromosomes, without a rest of the second allele: most likely inherited". Three is a proposal (rule `several_chromosomes`). No stretch is left out

Only a rest as large as expected, or larger, shows that other cells of the same person have both alleles.

## In the report

- Tab Copy number: the table "Stretches with one allele", with place, length, copies, the genes of the panel in it, which of them are marked, and the clinical small variants
  of these genes with their fraction. On the drawing of the chromosome a bar under the tracks.
- First page: only a stretch that holds a marked gene together with a clinical variant of that gene. All others are a count with a link.
- No tier, no call and no starting view of another table changes.

Which genes are marked is a table of the panel (`params.one_allele_genes`): for the panel whose lists are public in `assets/`, for the other beside its
files on the server. Both were made from the workbook of the panel by `bin/derive_workbook_genes.py`.

## The normals

Their stretches lie beside the files of the panel (`params.one_allele_normals`, checked against `one_allele_normals_md5`), never in this repository.
`tools/normals.py version` makes the table with every new version where `settings.tsv` names the sites (`one_allele_sites`): it counts a new normal from its record,
copies the counts of the others, and prints the lines for `nextflow.config`. By hand:

    bin/one_allele.py count --bam RECORD/hg38.cram --reference hg38.fa --sites SITES --rules assets/one_allele_rules.tsv --out normal_4.site_counts.npz
    bin/one_allele.py normals --counts normal_1.site_counts.npz ... --women 1 2 --sites SITES --rules assets/one_allele_rules.tsv --out normals_one_allele.tsv

A record counts as its alignment does: at no site was another count found, in any of the three.

With more normals `share_weights`, `change_cost` and the lengths are measured again.

## Time

Counting the reads at the sites takes about 2 minutes with 16 processors, reading the stretches about 5 seconds.
`params.one_allele = false` leaves both out.
