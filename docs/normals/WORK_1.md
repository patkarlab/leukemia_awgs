# After N1: corrections, then the three normals, then the first lists (written 31 December 2026)

Base: `develop/v0.3` at 82dfad8 or later. The plan of the lists is `docs/normals/LIST_FROM_NORMALS.md`. The rules there hold: mark, and delete nothing.

## A. The false t(14;16)

1. Points 17 to 20 of `LIST_FROM_NORMALS.md`. A junction of which every read is whole on GRCh38 is "not read" for the risk card, whether its place is listed or not.

## B. False changes at a methylated CpG

N1 to N3 all carry PTEN p.(Arg233Gln), SUZ12 p.(Arg654Ter) and a change in the T-cell receptor alpha region: C to T or G to A at a CpG, most or all reads on one strand, one caller, about 2 to 17 per
cent of the reads. Many true hotspots are changes of the same kind at a CpG, among them residues of DNMT3A, IDH1, IDH2 and TP53. So this pattern may be named, and may never remove or hide a change.

2. For every small variant of the clinical table two facts beside the reads: the alternate reads on each strand ("5 forward, 0 reverse") with all reads on each strand, and whether it is a C to T or
   G to A change at a CpG on GRCh38.
3. From the normals the background of the same change at the same position: alternate reads and all reads of the normals together, by strand.
4. One line of words, by a rule in a table: "Probably an error of the assay at a methylated CpG: on one strand only, and as often in the normals." It stands only if all three hold: the change is of
   that kind; the alternate reads are on one strand although the other strand has enough reads to show it; and the fraction is not clearly above the normals (one-sided exact test, limit in the
   table). If the normals were not read there, the line says "on one strand only at a CpG; not compared with normals". Tier, filter, starting view and service results stay.
5. For every hotspot of both panels that is of this kind: the background in N1 to N3 by strand, and the lowest fraction that stands clear of it at a depth of 50 and of 80. List the ten worst. These
   are the places where this assay reads small clones poorly, and the laboratory has to know them.
6. The same facts for the three leukaemia samples: list every variant of their starting views that gets the line. None of the 16 known results may get it. If one does, stop there and say so.
   The normals were read on another panel, so say which positions could not be compared.

## C. The risk card and the report

7. SR is not given where no share of tumour cells can be stated. That stays. A new optional column of the sample sheet, `tumour_percent`, holds the share the laboratory measured after sorting. Where it is
   given it is used in place of the missing share only, and the card names its source.
8. The limit of 50 per cent for a low share in a sorted sample stays, marked as provisional.
9. The risk card can be put into the printed report like any other finding: left out at first, and included by the reader.
10. One slip in a comment: `modules/local/sparsh_multiome.nf` and `nextflow.config` say that `--no_sv_screen` also skips the reads at hot spots. Correct it to what version 0.7.1 does.

## D. The three normals

11. N2 and N3 run as panel `HEME_v1_2` as N1 did. The methylation classifiers are not needed for a normal: leave them out if a parameter allows it, and say so. The GRCh38 alignments are kept.
12. Space first. N1 took 214 GB, so two more at that size would go below 300 GB. Work out the need before the start. The prompt names what may be deleted. A step that would go below 300 GB does not start.
13. The gene-level depth table for the three together, from the stored counts where possible, without aligning or calling again. N1 and N2 are female and N3 is male: compare X and Y with that in mind.
    Then the deletion targets again, by depth and by junctions. Say which of the 35 targets show a loss in a normal.
14. The reports of N1 to N3 built again. For each: the junctions, variants and segments in the starting view, and which of them the others share.

## E. The first lists

15. Points 1 to 16 of `LIST_FROM_NORMALS.md` with three normals. With three the lists only mark.
16. The two junctions of N1 alone (T-cell receptor alpha/delta to 22q13, MYC region to 13q14) stay "not settled". Look whether the piece at the second is a copied mobile element, and say what speaks for it.

## Proof

17. All tests and replays. `AL_v2`: the 16 known results hold, the starting views have the same events, and tables differ in the new facts alone.
18. Each normal against a list made from the other two: what is marked, and what is left unmarked in its starting view.

**Stop after 18** and report in plain words.
