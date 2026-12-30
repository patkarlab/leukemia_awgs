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
`test_report_quality_tab` (2, the marks of two charts). All have to pass on the machine. The pictures of the constructed example are to
be taken again there. No Nextflow run was made with these changes.
