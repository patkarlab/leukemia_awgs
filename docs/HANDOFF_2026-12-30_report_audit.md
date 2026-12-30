# The report after the audit of version 7

What this branch changes. The base is `develop/v0.3` at 21103c2. No caller, filter or limit of a call is changed.

## Copy number inside genes

A region of the panel is wider than its genes, and one region can hold several. The report named every segment by the region and read it
for the first marked gene of the region, also where the segment met none. Now the place of each gene (`gene_model_t2t`, and the
reference transcripts for the exons) says which genes a segment meets (`bin/report_builder/change_table.py`, `genes_at`).

- One gene: `TP53 loss, exon 1`. Several: all of them, with the exons of the one that has any.
- None: `loss beside IKZF1, 618.7 kb away`. Such a row has no reading, and the tab Genes does not show it under a gene.
- `exons` says which gene the numbers belong to where the region has the transcripts of several. A new column `genes` lists what is met.
- Where a gene of the region has no place, the row keeps the name of the region and says "not assessed".

## Rearrangements

- An event without a name that is a single-gene lesion has the tier of that lesion (`al_lesion_targets.tsv`, handed over as the rule file
  `lesion_targets`; `named_or_lesion` in `report_event_columns.tsv`).
- Molecules are counted in the alignment, reads by the callers. The headings and the final report say so.

## Small variants

- The clinical impact of ClinVar in cancer (tiers I to IV) is read. The population takes the gnomAD files where VEP gives no frequency.
- REVEL and AlphaMissense are shown for missense variants only (new column `only_where` of `report_tablets.tsv`).
- The first page leaves out synonymous variants, and among the germline candidates also the hotspots of cancer and those the germline
  caller did not genotype. It says how many. The tabs keep every row.

## The rest

- First page: cards for copy number and for duplications inside a gene; the drug card counts only entries with nothing read.
- `germline_gene_sv` opens on two callers and five reads. The controls show all rows again.
- Quality: a card for the regions with less than 90 percent of their bases at 15x, and a control on that share.
- A cell with one number for each reference ("99.1 | 99.5") sorts by the first, on the page and on the command line alike.
- The notes of the drug response engine lose their web marks. A support line drops parts that say nothing.
- The page of the run names checks that note something. `versions.yml` of the on-target count is no longer published.
- `report_gene_groups.tsv` may have a column `loss_words`: the heading of a loss that is not that of a tumour suppressor gene.
- A table of events that is opened from the first page no longer calls itself without end (`EventFrame` in `report_page.js`).
- The search for machine paths in the constructed example no longer reads packed data as text.

## Tests

Made in a container, not on the machine: 143 of 147 test files pass there. In four files six checks fail with and without these
changes, because the fonts and the tools differ: `test_qc_figures` (1), `test_report_final_sizes` (1), `test_report_print` (2) and
`test_report_quality_tab` (2, the marks of two charts). On the machine all 150 test files pass (next
section).

## On the machine: points 1 to 13 of docs/audit_of_report/WORK.md

State: points 1, 2 and 4 to 13 are done. **Point 3, the resume of the final timed run, is stopped and waits for the user's word.** This
is regression and measurement only; which calls are true is the laboratory's to judge.

### 1 and 2. Merge and example

Merged as 0a5cac9 without a conflict; every line of the speed work and of the branch stands. The example and its pictures were made again.
With the fonts of the machine the heading "Caller reads" pushed the column Flag 39 points out of view, and two checks failed. A heading
of two words in the table of events now wraps at every width (`report.css`). Then all 150 test files passed.

### 3. The resume

Any change of code makes `CODE_SYMBOLS` run again, the gate that searches the code for gene names. It is not among the steps the work order
allows, so the guard stopped the run before any other step. The published results are those of before. The three reports of points 4 to 6
were built beside the run, from the inputs of its own tasks and with the commands of its steps. All three pass the gate of reports.
`COLLECT_VERSIONS` and `PIPELINE_CHECKS` will run in the resume too: they read the versions of the step of the drug response.

### 4. Table of the changes of copy number

| sample | rows before, after | another name | a reading before, none now | none before, a reading now |
|---|---|---|---|---|
| B-lymphoblastic | 119, 119 | 46 | 6 | 0 |
| acute myeloid | 147, 147 | 45 | 4 | 0 |
| mixed phenotype | 83, 83 | 33 | 3 | 0 |

No row has the name of a gene it does not meet. One row meets MECOM only by exon 1 of the reference transcript, which reaches beyond the
place of the gene in the panel's table. The segment before IKZF1 reads "loss beside IKZF1, 618 kb away" in all three samples; 618.7 kb is
the distance to the first exon, 618.0 kb the distance to the place in the panel's table. The rows that lost their reading had it from a
marked gene of the region that the segment does not meet.

### 5 and 6. Rearrangements and the other tables

One event has a tier it did not have: the IKZF1 deletion of the B-lymphoblastic sample, "risk". No event of the two other samples changed.

Every other table is equal but for the notes of the drug response engine and the small variants. There the change is the one described
above: the population takes the gnomAD files, REVEL and AlphaMissense say "Not made for this kind of variant" where the variant is not a
missense, and one missense variant of the mixed phenotype shows the strongest clinical tier of ClinVar. The IGV pages, the pictures and
the files of the drawings are the same byte for byte. The 16 known results hold. Two points of wording for the laboratory: the note of a
population names both of its sources "this report", and a frequency is also shown where the gnomAD record fails its own filter.

### 7. G6PD, B-lymphoblastic

66 reads count at chrX:154533004: 61 C (the reference), 2 A, 2 G, 1 T, the others of low base quality. The caller wrote a reference block with
genotype `./.`, quality 0 and likelihoods 32,0,1622. One allele alone needs the position, Insuli. Without it the engine
gives B (reference); the pipeline says "not assessed" because it wants every position read.

The fit has no bin after 154 Mb. The three bins there have a mappability of 0.79, 0.72 and 0.22, and the limit is 0.85. Their raw reads
against the two other samples show the gain going on: log2 0.75 and 0.64 in the first two, 0.77 to 0.83 in the four bins before.

### 8. CYP2D6

| | B-lymphoblastic | acute myeloid | mixed phenotype | N1 | N2 | N3 |
|---|---|---|---|---|---|---|
| depth over the sub-panel | 0.96 | 0.52 | 1.11 | 0.73 | 1.09 | 1.37 |
| reads with a deletion of the whole gene | 0 | 6 | 0 | 0 | 0 | 0 |
| reads through the whole gene | 20 | 2 | 23 | 5 | 12 | 25 |

Three normals spread from 0.73 to 1.37, so the depth alone supports no statement. In the acute myeloid sample it does not stand alone: six
reads carry a deletion of the whole gene, four of 12.2 kb and two of 9.4 kb, and four callers report it.

### 9. SLCO1B1, B-lymphoblastic

Three variants lie on one copy: rs2306283, rs11045852 and rs34671512. No star allele of the engine's table holds these three and no other
(`*54` needs a fourth), so there is no diplotype. The engine does answer for rs4149056 alone: T/T, normal function. The entry in the report does not show it.

### 10. CDKN2A, mixed phenotype

The consequence, p.(Thr31Arg), is on NM_058195.4 (ENST00000579755.2), the protein p14ARF: VEP names no MANE Select transcript at
this position, and the row then takes the most severe consequence, and among equals the one VEP picks. The description, c.-4+581C>G, is on
NM_001363763.2: VariantValidator was asked for MANE Select, had none here, and was asked again for the set RefSeq Select. For the protein p16
the variant lies outside the coding sequence.

### 11. Places that come back

- The four losses without an exon are in all three normals too, chr7:49.84 and chr11:7.91 with no copy left in any of the six. The loss at
  chr11:7.87 of the mixed phenotype is in N1. They are inherited differences from T2T.
- The inversion chr9:3560193-4381289 is an inserted piece of 1.2 kb at chr9:4381285, in all three normals too. A part of the piece resembles
  chr9:3559632-3560192 in the opposite direction, and SAVANA reads that as an inversion. JAK2 is not touched. The mixed phenotype lacks it.
- chrX:1307341 is the place where T2T lacks 41.6 kb of P2RY8. All six alignments have 10 to 24 reads that break there.
- The PAR1 deletion of the B-lymphoblastic sample on 2 reads (tier defining, reportable) has the ends chrX:956739 and chrX:1307341. The second
  end is that place. N1 has the same junction on 4 reads. On GRCh38 both reads run through P2RY8 in one piece, without a gap.

Proposed remark, nothing filtered and no tier changed: a small table of places (`chrom`, `start`, `end`, `kind`, `words`, `basis`) that the
annotator reads into one fact column, shown in the row and on the final report:

- "One end lies where T2T lacks 41.6 kb of P2RY8. Reads of a complete gene break here. Look at the reads on GRCh38."
- "Inherited insertion against T2T, seen in 3 of 3 normals. Not an inversion."
- "Inherited deletion against T2T, seen in 3 of 3 normals."

### 12. t(6;14)(q25;q32) in two samples

The breaks are not the same: they lie 821 kb apart on chromosome 6 and 562 kb apart on chromosome 14, and neither sample has a read of the
other's junction. The two reads are not carried over from the other sample. They are the two strands of one molecule: same pore, the
second starts 2 milliseconds after the first ends, opposite directions. So the junction of the acute myeloid sample stands on one molecule.

This is general. The pipeline counts read names. Of the 200 junctions with 2 molecules in the three samples, 115 are one molecule read on both
strands. One junction outside the starting view falls from 3 to 2. Proposed: count the two strands of a molecule once.

### 13. Size of the reports, in MB

| | B-lymphoblastic | acute myeloid | mixed phenotype |
|---|---|---|---|
| whole report | 517 | 469 | 472 |
| table of all variants | 337 | 338 | 313 |
| IGV pages | 133 | 80 | 113 |
| pictures | 22 | 24 | 22 |
| drawings | 11 | 12 | 11 |
