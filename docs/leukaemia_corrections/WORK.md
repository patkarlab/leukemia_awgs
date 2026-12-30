# Corrections of the leukaemia tables (written 30 December 2026)

Base: `develop/v0.3` after the speed work and the report fixes of `docs/audit_of_report/WORK.md` are accepted, and before the work of `docs/panels/HEME_V1_2_WORK.md`. Approved by the
laboratory on 30 December 2026, 10:16.

No call, tier, disease scope, match or order changes. What changes is words, and one drawing.

## A. The fusion dictionary

1. `DICTIONARY_CHANGES.tsv` beside this file holds 39 cells of 33 rows of `assets/al_fusion_dictionary.tsv`: both partners, the column, the
   text before and the text after. Apply it with a script that stops when a pair is not found exactly once or when the text before is not
   the text in the table. Every other byte of the table stays.
   - 23 rows carried the PubMed number of an unrelated paper; the others had a paper that does not hold the pair.
   - Where no publication was found the reference says so, and the row stays.
   - Three names get their bands in the order of the nomenclature.
2. Proof: the stored junctions of the three samples through the annotator with the table before and after. Only the columns that print the
   reference, the entity or the name of these rows may differ. Give the number of rows that differ.
   The dictionary is shared, so the words change for the legacy panels `AML` and `ALL` too. Their calls have to be identical.

## B. The exons of P2RY8 on T2T

The report draws no exons for P2RY8 on T2T, because the annotation of NCBI holds the gene on chrY only. The reason lies in the reference.
The chromosome X of T2T-CHM13v2.0 lacks 41,628 bases of the gene: after chrX:1307344 it goes on with what is chrY:1370424, and the piece
chrY:1328796-1370424 has no counterpart. The piece holds the whole coding sequence (chrY:1328846-1329926) and the part of the intron next
to it. GRCh38 has all of it. This was read from the sequences NC_060947.1 and NC_060948.1 and the transcript NM_178129.5.

3. Check this with the reference on the machine first: the coding sequence has no match on chrX. Stop if it has one.
4. Add this row to `assets/transcript_exons_t2t.tsv.gz`. The table is not edited by hand: give `bin/derive_transcript_exons.py` an option for
   a small asset of transcripts placed by sequence, with the source of each, and derive again. The other rows stay as they are.

   | column | value |
   |---|---|
   | chrom, start, end, strand | chrX, 1304498, 1338509, - |
   | gene, transcript | P2RY8, NM_178129.5 |
   | basis | placed by sequence; this reference lacks the coding sequence on chrX |
   | exons | 2 |
   | exon_starts | 1338244,1304498 |
   | exon_ends | 1338509,1307344 |
   | coding_start, coding_end | none, none |

   Exon 2 is a stump of its last 2,846 bases, none of them coding. The drawing says so where it names the exon.
5. The drawing of P2RY8::CRLF2 of a stored sample, before and after, as pictures.

## C. Measure, change nothing

6. In the three leukaemia samples: the depth over chrX:1465478-1466558 on GRCh38 (the coding sequence of P2RY8) beside the mean depth of the
   panel, and the number of reads and their median length there. The sequencer cannot select reads from this piece, so a depth near the
   background is expected.
7. In the same samples: every record of a structural variant caller on T2T within 1 kb of chrX:1307344. A person with the full gene has
   41.6 kilobases more than the reference there, which is no finding. Say whether such a record reaches the report. Do not filter it.

## D. The report says it beside P2RY8

Approved by the laboratory on 30 December 2026, 12:34.

8. A panel block may name a table `partly_covered_genes`: a gene and the words to print. The words stand beside the gene in the gene
   list, in the row of a finding in that gene, in the copy number table, and in the final report where a finding in the gene is included. A
   panel without the table prints nothing. `docs/panels/HEME_V1_2_WORK.md`, point 9, uses the same table later: build it once.
9. The table of `AL_v2` has one row. It stands in `assets/`, with the columns `gene`, `words`, `basis`:

   | column | value |
   |---|---|
   | gene | P2RY8 |
   | words | Mutations of P2RY8 are not read reliably: the T2T reference lacks 41.6 kilobases of this gene, with its whole coding sequence, so the sequencer cannot select reads from there. No finding here does not mean no change. P2RY8::CRLF2 is read where the break lies in exon 1 or the 31 kilobases after it. |
   | basis | NC_060947.1, NC_060948.1, NM_178129.5; laboratory, 30 December 2026 |

   The same words also stand once on the tab Quality, so that they are seen in a report without a finding in P2RY8.
10. A picture of the three places, from the constructed example with a made-up gene.

**Stop after 10** and report in plain words.
