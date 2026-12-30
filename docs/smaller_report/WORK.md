# A smaller report without losing a mutation (written 30 December 2026)

Base: `develop/v0.3` after `docs/audit_of_report/WORK.md` is accepted. It can be done together with `docs/leukaemia_corrections/WORK.md`.

A report takes about 490 megabytes for a case. About 334 are the table of every small variant (some 97,000 rows), and about 73 are the read
pages of variants outside the genes of the panel. The laboratory agreed on 30 December 2026, 12:36, to leave out what is not needed, on one
condition: **no mutation in a coding region, or within about 10 bases of its splice sites, is lost.**

No call, filter, label or tier changes. The clinical table (`variants_pass`) stays as it is, with every row, also outside the panel genes.
The table of every row stays as it is on the server (`<id>.small_variants.all.tsv.gz` with its index).

## A. Which rows of the full table the report carries

A row stays when one of these holds. The gene need not be a gene of the panel.

1. One of its bases lies in an exon of any transcript, coding or not, or within 10 bases of the edge of such an exon, 10 included. The rule is
   wider than the condition of the laboratory: it takes the untranslated exons too.
2. VEP gives it, on any transcript it reports (`VEP_Transcripts`, not only the one shown), a consequence whose impact is not MODIFIER, or a
   term with "splice". The column holds the terms and no impact, so the impact of each term is taken from VEP's own list, kept as a small
   asset with the version of VEP. A term that is not in the list keeps the row.
3. ClinVar calls it pathogenic, likely pathogenic, conflicting, oncogenic or likely oncogenic, or gives it a clinical impact of tier I or
   II, wherever it lies.
4. It meets a row of the hotspot table of its panel.
5. Its Filter begins with PASS.
6. It cannot be judged: its chromosome is not in the table of exons, or it has no annotation.

What is left out is intronic and intergenic, more than 10 bases from every exon, and known to none of these sources.

- The exons come from the annotation the coding exons were derived from (GCF_000001405.40, MD5 24b731562b9d4cae9e37b23404b5be16): all
  exons of all transcripts, predicted ones too, joined where they overlap. Make the table once with a script and keep it compressed in
  `assets/`, with its source in the head. No gene is chosen.
- The margin of 10 is a row of `assets/small_variant_rules.tsv` with its basis: laboratory, 30 December 2026.
- A deletion or a joined record counts with every base from Start to End, an insertion with the bases on both sides of it. A row that only
  touches the margin stays.

## B. How

7. A step of its own after FACTS_SMALL_VARIANTS reads the full table and writes `<id>.small_variants.exons.tsv.gz` with the same columns and
   one more, `kept_because`, which names each rule that holds. The full table is still published, and the report reads the new one. The
   identifier `variants_all` stays, so that a saved selection still opens.
8. The step counts, by Filter value: rows in, rows kept, rows left out. In must equal kept plus left out. It stops when a row that is left out
   has a protein change, an impact other than MODIFIER, or a Filter that begins with PASS.
9. The tab is named "Set aside by the filter: exons and splice sites". Over the table stands, with the numbers of the case: how many rows were
   called, how many are shown, that the others lie more than 10 bases from any exon, and the name of the file on the server that
   holds them. The final report says nothing of it.
10. Read pages: in `assets/report_page_rules.tsv` the row `variants_pass` with `on_panel = no` becomes `on_panel = no ; ClinVar ~ athogenic`.
    The other rows outside the panel genes stay in the clinical table and say "no page built", with their position as text.

## C. Proof

11. Constructed variants, on both strands: 11, 10 and 1 bases before an exon, its first and its last base, 1, 10 and 11 after it; a deletion that
    begins 30 bases outside and ends inside the margin; one that spans a whole exon; an insertion at the edge; a joined record of which
    one base is in the margin; an exon that does not code; a gene outside the panel; an intronic row that ClinVar calls pathogenic; an
    intronic hotspot. Only the two at 11 bases may be left out.
12. The three leukaemia samples, by a second way that does not use the new step: from the full table take every row with a protein change on
    any transcript, every row whose coding change (HGVSc) lies in the coding sequence or has an offset of at most 10 on any transcript, and
    every row with a splice term. **Not one may be missing from the new table.** Give the numbers.
13. The rows a reader had included in or excluded from a stored selection are all still there.
14. The clinical table, the germline table and all other tables are the same by value.
15. For each sample: rows called, kept and left out by Filter value; read pages before and after; size of the report before and after, by folder.
    The estimate is about 100 megabytes.

**Stop after 15** and report in plain words. Nothing is deleted on the server. No report leaves it without the word of the laboratory.
