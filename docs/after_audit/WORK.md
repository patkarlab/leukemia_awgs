# After the audit: strands of one molecule, known places, and four wordings (written 30 December 2026)

Base: `develop/v0.3` at 0ff6777 or later, after the final timed run was resumed (point 3 of `docs/audit_of_report/WORK.md`).
It rests on points 7 to 12 of `docs/HANDOFF_2026-12-30_report_audit.md`.

## A. The two strands of a molecule count once

`support_molecules` counts read names. A pore can read one strand of a molecule and at once the other, as two reads. Of 200 junctions with
two molecules, 115 stand on one molecule. This is a change of a number, and of the rules that read it (`min_molecules`).

1. Two reads that support a junction are one molecule when all of these hold: same run and same pore (channel, and its position in the
   channel where the file gives it); the second starts within a few seconds after the first ends; opposite directions; and their
   alignments cover each other for the most part. The limits are rows of the rules table of the evidence, with their basis: measure the gap
   between such reads over all junctions, show where the two groups part, and set the limit there.
2. `support_molecules` becomes the number of molecules. The number of reads the alignment gives stays beside it in a new column
   (`junction_reads`), so nothing is hidden. The report shows both, and says where one molecule was read on both strands.
3. A read without the tags for pore and time is a molecule of its own. The head of the table then says so.
4. The same count serves the table of the germline genes, the depth beside junctions and the facts of the drug response.
5. Constructed reads: a pair of strands; two molecules of one pore one minute apart; two molecules of two pores at the same time; same
   direction; the same pore number in two runs; no tags; three reads of which two are a pair.
6. The three samples: every junction whose number changes, by the size of the change; every event that leaves or enters the starting
   view; every event of the 16 known results with its numbers before and after. No event of the starting view is expected to leave it.
   If one does, stop and show it.

## B. A remark beside places that are known not to be what they seem

7. A table of a panel block (`known_places`): `kind`, both ends (`chrom_a`, `start_a`, `end_a`, `chrom_b`, `start_b`, `end_b`; the second end may be
   empty), `sv_type`, `words`, `basis`. The annotator writes the words into one fact column. Nothing is filtered, no tier and no view changes.
8. Its rows, with the ends as measured and a margin of at most `junction_tolerance_bp`:
   - both ends chrX:956739 and chrX:1307341: "No deletion: on GRCh38 the reads run through P2RY8 in one piece. T2T lacks 41.6 kb of the gene
     here. Also in 1 of 3 normals."
   - one end alone at chrX:1307341: "One end lies where T2T lacks 41.6 kb of P2RY8. Reads of a complete gene break here, and a true
     PAR1 deletion can end here too. Look at the reads on GRCh38." **The second half matters: a true deletion whose break lies in
     the missing piece shows the same end. This row must never say that there is no deletion.**
   - the inversion chr9:3560193-4381289: "Inherited insertion of 1.2 kb against T2T, in 3 of 3 normals. No inversion; JAK2 is not touched."
   - the losses near chr7:49.84, chr11:7.91, chr13:28.86 and chr3:130.87 Mb: "Inherited loss against T2T, in 3 of 3 normals."
     These are rows of the copy number table, so the words stand there too.
   - the loss at chr11:7.87 Mb: "Also in 1 of 3 normals."
9. The words stand directly beside the name and the tier wherever the event is shown: the row, the opened row, the first page, the
   tab Genes and the final report. A reader must not meet the word "defining" without them.
10. The table is made for more normals: a script writes the count of normals that carry a place from their files. No sample label goes into it.

## C. Four wordings

11. SLCO1B1: where the engine names no star allele, the entry shows its own answer for rs4149056 as a fact, with "no star allele assigned, because the
    combination on one copy is in no table". The state of the entry stays.
12. Small variants: where the consequence and the description come from different transcripts, both are named, each beside its own, with
    "other transcript". For all rows, not for one gene.
13. The population: the source is named (VEP, or the gnomAD files), and a frequency whose gnomAD record fails its own filter says so.
14. CYP2D6: the facts name a deletion of the whole gene with its molecules and callers in the first line. The entry stays informational and
    the genotype stays as it is, because the copy number of this gene is not validated.

## D. Measure, change nothing

15. For every reportable event of the three samples: on how many of its reads does the alignment to GRCh38 run through in one piece? The
    known true events should give none, the PAR1 junction all. If the two groups part, propose it as a fact for every event.
16. Small variants in the clinical table: how many of them have an alternate allele that rests on one molecule less, or on one molecule
    alone, when strands count once.

## Proof and end

17. All tests. All other tables equal by value. The 16 known results hold.

**Stop after 17** and report in plain words, or go on with the next work order when the message of the laboratory says so. Samples are named by
their lesion. No report leaves the machine without the word of the laboratory.
