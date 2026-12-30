# After the reports of version 8 (written 30 December 2026)

Nikhil agreed to these points on 30 December 2026, 22:13. Base: `develop/v0.3` at 57c7f41 or later. It answers the seven questions of `docs/HANDOFF_2026-12-30_after_audit.md` and adds what a second look
at the pages and tables of version 8 found. No caller, filter, limit or starting view changes.

## A. Places and tiers

1. Two rows for `known_places`, both ends given: the PAR1 inversions chrX:600927-1307341 and chrX:1307341-1655270. Words: "No inversion: on
   GRCh38 the reads run through in one piece. T2T lacks 41.6 kb of P2RY8 here. Also in {normals} normals." The count comes from the normals.
2. A further column of the table says whether the place is an event at all. Where both ends match a row that says "no deletion" or "no inversion",
   the report shows "not an event" in place of the tier, and keeps the tier of the dictionary in a column of its own. This concerns the PAR1
   deletion and the inversion on chromosome 9 as well. A row for one end alone never does this, because a true PAR1 deletion can end there.
   The event stays in the table and can be included by the reader.
3. For every reportable event a fact: on how many of its reads the alignment to GRCh38 runs through the break in one piece ("0 of 40"). It stands
   beside the support. It changes no tier and hides nothing.
4. The pair of reads 10 seconds apart stays two molecules. The limit of 5 seconds stays.

## B. The first page and the tab Copy number

5. The line "Inside genes, junction at both edges" lists segments that lie beside a gene ("loss beside PAN3, 1.35 Mb away"). It may list only
   segments that meet a gene. The others are one count with a link: "beside a gene: 9".
6. Segments at a known place leave this line as well, with their own count: "at known inherited places: 4". The table keeps every row.
7. Segments with a junction at both edges that come back in more than one sample are looked for in N1, N2 and N3, and get a row of `known_places`
   where a normal carries them. Among them: chr4:91497760 (ABCG2), chrX:884683 (beside CRLF2), chr6:32366458 and 32503458 (HLA), the segments
   beside PRDM16 near chr1:2.2 Mb. The script of point 10 of the earlier work order does this for all of them, not for a list of names.

## C. Small variants and drug response

8. The molecules behind the alternate allele stand beside its reads, counted as for the junctions: "12 of 87 reads, 11 molecules". The allele fraction
   stays as the callers give it. Nothing is filtered by it.
9. The rule that VEP's exons also keep a row in the report stays.
10. The row of drug buttons gets the style of the other buttons, with a space between name and count. "Informational" is not broken in the
    narrow list.
11. Where the junctions show a deletion of a whole entry, the entry itself says so in the tab and not in the depth facts alone. For CYP2D6 of the acute myeloid sample:
    "Deletion of the whole gene on 6 molecules, by 4 callers; the genotype is not given until the copy number is validated." State and class stay.

## D. Tidying

12. The read pages in `igv_pages/` that no report links to, and `t2t/qc/<sample>/versions.yml` of the earlier version, may be deleted, in the folder of the final run
    only. List them first, with the proof that no report and no table names them. Nothing else is deleted.

## Proof

13. All tests. The 16 known results hold, with their tiers. No event leaves or enters the starting view. All other tables are equal by value.
14. The three reports are built again by resume, with the list of steps shown first. No alignment, caller or classifier runs.

**Stop after 14** and report in plain words.
