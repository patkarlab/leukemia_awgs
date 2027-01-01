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
its place, and lets the step look. Places were drawn over the whole genome, the same for every depth. Found (half of it or more), of those made,
in the three normals together:

| length | share of the cells | 4 reads at a site, three normals | 6 reads, three normals | 7 reads, one normal |
|---|---|---|---|---|
| 1 Mb | 100 % | 7 of 198 | 5 of 198 | 3 of 66 |
| 1 Mb | 50 % | 120 of 198 | 184 of 198 | 62 of 66 |
| 1 Mb | 30 % | 16 of 198 | 35 of 198 | 16 of 66 |
| 2 Mb | 100 % | 193 of 198 | 197 of 198 | 66 of 66 |
| 2 Mb | 50 % | 193 of 198 | 198 of 198 | 66 of 66 |
| 2 Mb | 30 % | 41 of 198 | 121 of 198 | 50 of 66 |
| 3 Mb | 100 % | 198 of 198 | 198 of 198 | 66 of 66 |
| 3 Mb | 50 % | 198 of 198 | 198 of 198 | 66 of 66 |
| 3 Mb | 30 % | 76 of 198 | 172 of 198 | 61 of 66 |
| 5 Mb | 100 % | 198 of 198 | 198 of 198 | 66 of 66 |
| 5 Mb | 50 % | 198 of 198 | 198 of 198 | 66 of 66 |
| 5 Mb | 30 % | 143 of 198 | 197 of 198 | 66 of 66 |
| 10 Mb | 100 % | 189 of 189 | 189 of 189 | 63 of 63 |
| 10 Mb | 50 % | 189 of 189 | 189 of 189 | 63 of 63 |
| 10 Mb | 30 % | 186 of 189 | 189 of 189 | 63 of 63 |
| 30 Mb | 100 % | 135 of 135 | 135 of 135 | 45 of 45 |
| 30 Mb | 50 % | 135 of 135 | 135 of 135 | 45 of 45 |
| 30 Mb | 30 % | 135 of 135 | 135 of 135 | 45 of 45 |

- From 5 Mb on a stretch in half of the cells or more is found at 4 reads already; in 30 per cent of the cells it needs 6.
- 3 Mb is found at 4 reads in half of the cells or more. In 30 per cent of the cells some are missed at 6 and 7 reads, and more than half at 4.
- 2 Mb can be found, but is not written: healthy people have such stretches themselves (below).
- 1 Mb in all cells looks like the short stretches every healthy person has, and is not told from them.
- The edges are off by 0.1 Mb (median), in 30 per cent of the cells by 0.1 to 1.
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
