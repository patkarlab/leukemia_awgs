# A list of what the normals carry (written 31 December 2026)

Asked for by Nikhil on 31 December 2026, 08:55. To be started after N1 has been read (`docs/panels/HEME_V1_2_WORK.md`, point 17), first with N1 to N3 and
again with all normals. It joins what exists: `known_places_t2t.tsv`, `excluded_junctions.derived.tsv`, `small_variant_blacklist.tsv` and `bin/derive_known_place_normals.py`.

## What the list says

1. For each place: seen in k of n normals. n counts only the normals with enough depth there. A place that could not be read is "not read" and not "not seen".
2. Four kinds, each with its own way of matching: junctions (both ends within the tolerance of the junction rules, and type), small variants (position and both alleles), insertions
   and deletions in repeats (region), copy number segments (both edges).
3. For each place a class, by rules in a table:
   - **inherited**: in a normal at a fraction near one half or one, on reads of good quality;
   - **technical**: at a low fraction in several normals, or on badly placed reads, on one strand, or whole on GRCh38;
   - **not settled**: anything else.

## What it does in the report

4. It marks, and it deletes nothing. The words are "in 2 of 3 normals". The starting view leaves out a marked row, with its count beside the table and one click to show it.
5. Three things are never left out of the starting view because of this list. They are shown with the count of normals beside them:
   - a rearrangement that carries a name of the dictionary;
   - a hotspot of the panel;
   - a pathogenic or probably pathogenic variant of a gene of the germline list.
   Healthy people can carry small clones with mutations of DNMT3A or TET2, a t(14;18), or a germline variant. A normal is no proof that such a finding is false.
6. Rearrangements of the immunoglobulin and T-cell receptor loci are not listed one by one. Every person has other ones. Only a place that comes back to the base in unrelated normals is listed.
7. For each hotspot the list holds the background: the share of wrong reads in the normals. It serves the limit of detection and the tier of the 24 hotspots that have none yet.

## How it is made

8. One script reads the results of the normals and writes the lists with their heads: panel, version, number of normals, date, rules and checksum. No normal is named in them. It is run
   again whenever a normal is added, and the version goes up.
9. The normals run through the same steps as a patient, with the same versions. A change of a caller or of the aligner means a new list.
10. The lists of this panel lie in its folder on gandalf and not in the public repository. The repository holds the path and the checksum.
11. The 1,613 rows of `small_variant_blacklist.tsv` come from the short read assay, and none from this one. For each row covered by this panel say whether the normals show it. A row that
    no normal shows is proposed for removal for this panel. Nothing is removed without the laboratory's word.

## Limits

12. With 3 normals the lists only mark and leave nothing out of a view. From 21 normals on a limit is proposed (for technical places, for example 2 of 21) and the laboratory sets it.
13. An allele carried by 5 per cent of chromosomes is met in 3 normals with a chance of 26 per cent and in 21 with 88 per cent; one of 1 per cent with 6 and 34 per cent. So the population
    databases stay in use for inherited variants. The normals are best at what those cannot know: the errors of this assay.

## Proof

14. Each normal is read against a list made without it: how many junctions, variants and segments are left in its starting view, before and after.
15. The three leukaemia samples: all 16 known results stay in the starting view. They were sequenced on another panel, so this is a check that nothing true is lost and no more.
16. Constructed cases: a named rearrangement, a hotspot and a pathogenic germline variant at a listed place stay in view.

## First finding: a t(14;16) in the normals (31 December 2026)

17. The annotation names a t(14;16), tier "risk", in N1 with 6 molecules. All 6 reads run through in one piece on GRCh38, and reads with the same break are in N2 (2) and N3 (7). It is an
    inherited difference from T2T and no rearrangement. It gets a row in the table of known places, both ends given and `event` = no, with the count of normals. The tier then reads "not an
    event" where every read is whole on GRCh38. A true t(14;16), at the same place or at another, is split there and keeps its tier.
18. The risk group of myeloma leaves out an event marked "not an event", but at f556550 it would count this one, because the place has no row. The same can happen at a place no
    normal has shown yet. So `risk_group.py` also looks at the reads: a named junction of which every read is whole on GRCh38 is "not read", with these words, and never "found". A lesion
    that is not read keeps the card from saying SR, and it cannot make HR or IR.
19. The same check is made for every named pair of the dictionary in N1 to N3, and not for this pair alone. List each named event of a normal with its reads on GRCh38.
20. Tests: the risk card with this junction whole on GRCh38, with one read split, and without the fact.

Points 17 to 20 come first, before the lists. No myeloma sample is reported before they are done.
