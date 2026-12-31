# After N1: the corrections, the three normals, the first lists

State of 31 December 2026. The order is `docs/normals/WORK_1.md` with part B2 on `design/report-layout`; the plan of the lists is `docs/normals/LIST_FROM_NORMALS.md`. Points 1 to 18
are done; the work stops here. **This is regression and measurement only; which calls are true is the laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

**Fixed rule of the laboratory: the sequencer's BAM files in `/goast/leukemia_awgs/sequences` are never changed, and none is deleted without a proven backup.** This is the wording of 17:44; it replaces "never deleted, moved or changed". It stands in `CLAUDE.md` as rule 15.

## 1. What changed

| Points | Commit | What |
|---|---|---|
| 1 | 7c40902 | a junction of which every read is whole on GRCh38 is "not read" for the risk group |
| 2 to 6, 6a to 6g | 696e1b4 | the reads of every variant on each strand; the reads at every hotspot, called or not; both beside the normals |
| fixed rule | e3f6e04 | the sequencer's BAM files |
| 7 to 9 | 74df79d, 3560bbf | the column `tumour_percent`; the risk card in the final report. 74df79d was pushed with one test failing; 3560bbf repairs it |
| 15 | 2b1ad14 | the lists of the normals: made, checked, and set beside every row of a sample |
| 11 | 8b747df | a report without the methylation tools passes its check |
| 14 | aeece94 | the picture of a region that was not read no longer stops the report |
| 15 | 6bf07c1 | the normals and the lists are named, with their checksums |

Point 10 needed nothing: the comments were right since 392fea7.

The step that pushes a commit now refuses unless every test passed and both replays are identical.

## 2. The runs of N2 and N3 (points 11, 12)

Both are complete, without the methylation classifiers (their parameters were not given). Their GRCh38 alignments are kept. Faults met:

- **A wrong search path, mine.** The script that started both runs put one environment in front of all others, so three steps took programs of another environment. Both runs
  stopped at OncoVI and were resumed with a corrected script. The step whose results could have changed, nanomonsv, was run again in its own environment: the same 1,017
  junctions of N2 and 920 of N3, the same 628 and 607 that pass. Different are the order of two filter words, and one to two reads of one row (N2) and of two rows (N3).
- **The report ended without the classifiers**, and **the report of a female sample ended** where the gene-level table is made on a panel with regions on chrY. Both repaired, each with a test.

## 3. The gene-level table and the deletion targets (point 13)

From the stored alignments and counts; nothing was aligned or called again. X reads 2.0, 2.0 and 1.01 copies, Y only in N3 (0.99).

**No deletion target is lost as a whole in a normal.** One is borderline over its whole region: TNFRSF14 in N2, 1.60 copies (N1 1.81, N3 1.75).

| Partial loss in the starting view that covers an exon of a target | Copies | Length |
|---|---|---|
| ETS1, exon 2, N1 | 1.38 | 11 kb |
| ETS1, exons 4 to 6, N3 (another place) | 1.44 | 12 kb |
| CDKN2C and FAF1, exon 1 of each, N1 | 1.59 | 26 kb |
| CDKN2B, exon 2, N3 | 1.55 | 12 kb |
| FTO, exon 9, N3 | 1.52 | 11 kb |

None has a junction, none is in two normals, and none is near one copy. So at a reference of two run mates a loss of 10 to 30 kb at 1.4 to 1.6 copies without a
junction is noise. The 5 kb loss near IKZF1 is inherited and in 3 of 3 (known place).

By junctions: IKZF1 (N2), FAF1 (N2) and ATM (N1) on one molecule each; TNFAIP3 (N3) on two, both whole on GRCh38. None is in a starting view.

Whole regions called LOSS in all three normals, so a property of the assay: CORO1A, PMS2, RECQL4, the DUX4 array on 10q26 and the DUX4-like region on 22q. The run-mate facts of the
pharmacogenes were not made again with the three together.

## 4. The reports of the normals (points 14 and 18)

They lie in `out/report_normals/` of each run; the first report of each run stands as it was. The starting views:

| | N1 | N2 | N3 |
|---|---|---|---|
| rearrangements in the starting view, of all events | 4 of 4,742 | 2 of 4,658 | 2 of 4,575 |
| reportable | 101 | 157 | 77 |
| small variants in the starting view (tab Variants) | 24 | 27 | 39 |
| changes of whole segments | 0 | 0 | 0 |
| gene-level changes in the starting view | 116 | 83 | 110 |
| of them also in the view of another normal | 17 | 14 | 14 |

**The rearrangements of the starting views**

| Normal | Junction | Molecules | Whole on GRCh38 | The two others |
|---|---|---|---|---|
| N1, N3 | t(14;16)(q32;q23), "not an event" | 6; 7 | all | all three have it |
| N1 | PAR1 deletion, "not an event" | 4 | all | none |
| N1 | T-cell receptor alpha/delta to 22q13 | 5 | 0 of 5 | none; not settled |
| N1 | MYC region to 13q14 | 4 and 3 | none | none; a copied mobile element (section 5) |
| N2 | immunoglobulin heavy chain to 3p21 | 8 | 6 of 6 placed | reads in both |
| N2 | T-cell receptor alpha/delta to 7q32 | 4 and 4 | 0 of 8 | reads in one of two; not settled |
| N3 | MYC region to 18q21 | 11 | 0 of 10 | none; the same mobile element |

**Point 18, each normal against lists made from the two others**, as a sample from outside is read:

| | N1 | N2 | N3 |
|---|---|---|---|
| rows of junctions with a mark | 2,718 of 4,820 | 2,587 of 4,772 | 2,657 of 4,623 |
| rearrangements of the starting view with a mark | 1 of 4 | 1 of 2 | 1 of 2 |
| small variants shown at the start, with a mark | 7 of 39 | 9 of 40 | 6 of 49 |

What stays unmarked in the starting views: the PAR1 deletion, the 22q13 and 13q14 junctions (N1); the 3p21 junction (N2); the 18q21 junction (N3); 32, 31 and 43 small variants, nearly all
private and inherited. In N3, 18 of the 43 lie in CYP2D6. A place enters a list only where a caller reported it in a normal, so PTEN p.(Arg233Gln) of N1
is in no list of the two others, though both have the reads. The strand line reads the alignments of the normals and catches it.

## 5. The two junctions of N1 (point 16), and one of N3

Both stay "not settled" in the lists. **The MYC junctions are copies of one mobile element of the SVA family that lies at chr8:129,949,850 to 129,952,720 (T2T), inside the MYC
anchor region.** For it speak: in N1 the whole piece stands at 13q14 with a doubled target site of 16 bases, cut where the enzyme of LINE-1 cuts, and a new poly-A tail; in N3 the
same piece stands at 18q21 with a doubled site of 14 bases; N1 has a third one at 16p on two molecules; MYC itself is untouched. **A patient can inherit such a copy: a junction
from this piece of chromosome 8 is no rearrangement of MYC.** Two of three normals show one, each at another place, so no list of places catches the next one; a rule for the source would.

The junction of N1 from the T-cell receptor to 22q13 stays open.

## 6. The lists (point 15)

Version 1, HEME_v1_2, three normals, in `/goast/leukemia_awgs_panel/aWGS_HEME_v1_2/normals/lists_v1` with checksums. No normal is named. They mark and leave nothing out.

| | Places | Inherited | Technical | Not settled |
|---|---|---|---|---|
| junctions | 8,918 | 5,614 | 1,180 | 2,124 |
| small variants | 43,913 | 27,814 | 7,501 | 8,598 |
| stretches of repeats | 11,341 | 1,620 | 8,890 | 831 |
| altered segments | 0 | | | |

324 rearrangements of the receptor loci are not listed: each person has their own. Of the 1,612 rows of the old short read blacklist 1,108 lie in genes of the panel: 374 are shown by a normal, 11 were
not read in every normal, and 723 no normal shows. **These 723 are proposed for removal for this panel; nothing was removed.**

## 7. The hotspots with the highest background (point 5)

"Clear from" is the fewest changed reads that stand above the normals. First the changes C to T or G to A at a CpG, which point 5 asks for:

| Hotspot | In the normals | Forward, reverse | Clear from, at 50 reads | at 80 reads |
|---|---|---|---|---|
| XPO1 E571K | 8 of 151 | 7, 1 | 7 (14 %) | 10 (12 %) |
| MAPK1 E322K | 5 of 171 | 0, 5 | 5 (10 %) | 7 (9 %) |
| TP53 R282W | 2 of 120 | 2, 0 | 5 (10 %) | 6 (8 %) |
| TP53 G245S, R175C, R175H, R273C | 1 of 118 to 128 each | 1, 0 | 4 (8 %) | 5 (6 %) |
| IDH1 R132C, R132H | 1 of 147 each | 1, 0; 0, 1 | 4 (8 %) | 5 (6 %) |
| PAX5 G183S | 1 of 145 | 0, 1 | 4 (8 %) | 5 (6 %) |

Higher still is the background where a hotspot is a stretch and any inserted or deleted piece counts, one base included. The size of a piece has to be read there:

| Stretch | In the normals | Clear from, at 50 reads | at 80 reads |
|---|---|---|---|
| CALR exon 9 | 31 of 124 | 20 (40 %) | 30 (38 %) |
| NPM1 residues 285 to 292 | 35 of 152 | 19 (38 %) | 28 (35 %) |
| CEBPA residues 278 to 358 | 20 of 113 | 16 (32 %) | 24 (30 %) |
| FLT3 exons 14 and 15 | 20 of 135 | 14 (28 %) | 20 (25 %) |
| JAK2 exon 12 | 10 of 173 | 8 (16 %) | 11 (14 %) |

These numbers are for any piece at all. The table of a sample compares a piece of one kind and place with the same piece in the normals, and is stricter.

## 8. The three leukaemia samples (points 6, 6g and 17)

The final run was resumed with every change (6 min 25 s; no alignment, no caller, no classifier). **16 of 16 known results hold.** No event entered or left a starting view. Of the
published tables 477 are the same byte for byte; ten differ, seven of them lists of files, versions and checks. In the reports 51 of 62 tables are equal by value and one
is new, the hotspots. In the others only the new facts were added, save **one row: the t(14;16) of the B-lymphoblastic sample is now "not an event"**, outside the
starting view before and after.

**The line on the methylated CpG** (none is a known result):

| Sample | Variant | Reads | The normals | Starting view |
|---|---|---|---|---|
| B-lymphoblastic | **SUZ12 p.(Arg654Ter)** | 13 of 93, all forward | 15 of 154, in 3 of 3 | yes |
| B-lymphoblastic | BCR p.(Glu1216Lys) | 8 of 74, all reverse | 11 of 119, in 3 of 3 | yes |
| acute myeloid | none | | | |
| mixed phenotype | PSMB5 p.(Arg120Trp) | 4 of 67, all reverse | 4 of 120, in 3 of 3 | no |
| mixed phenotype | TRIM31, no change of the protein | 3 of 8, all reverse | not read there | no |

The normals were read on another panel. Too few of their reads to compare: 12 of 126, 10 of 153 and 9 of 136 rows; of the rows shown at the start only one, in the mixed phenotype.

**The hotspots.** 69 of the 79 rows of `AL_v2` are places that could be read, all with 15 reads or more; ten name a gene or a rearrangement and no place. The two called ones agree with their
callers: NRAS Q61H 17 of 42 reads here, 18 of 46 at the caller; FLT3 D835E 13 of 38 here, 14 of 41 there. Both stand above the normals, which have none.

**No hotspot stands above the normals without a caller.** Changed reads without a call:

| Sample | Hotspots | Single residues with one read or more |
|---|---|---|
| B-lymphoblastic | 21 | JAK2 V617, 2 of 83, and the residue stays the same; one read of a given change each at MPL W515L, NRAS G13D, PTPN11 (10 residues), TP53 R175 and U2AF1 S34 |
| acute myeloid | 13 | one read each at PTPN11 (5 residues), TP53 G245D and U2AF1 S34 |
| mixed phenotype | 14 | one read each at KIT D816N, MPL W515L, NRAS G12C, PTPN11 (4 residues) and TP53 G245 |

The other rows are the stretches of section 7 and ASXL1 G646: 1 to 6 reads with the same piece of 1 to 5 bases, "as in the normals" or "too few reads to say". The normals have none of the
single-residue changes save PTPN11 M504 and V505 (one read each) and TP53 G245S (one read). One read alone is "too few reads to say".

**What the lists mark in the starting views**: 2 of 22, 3 of 28 and 4 of 36 small variants; none of the five rearrangements. A GTF2I change is in all three samples and in all three normals,
"technical". Of all junctions 57, 68 and 60 percent carry a mark.

## 9. Open, for the laboratory

1. **A row for the mobile element of section 5** in the known places, by its source on chromosome 8 whatever the partner, "not an event"? It needs a small extension of the table.
2. **Two more places of the PAR1 region** for that table, "not an event": chrX:583,281 to 1,347,990 (3 of 3 normals) and chrX:820,181 to 1,219,472 (N1 and N2), whole on GRCh38.
3. The 723 rows of the blacklist proposed for removal (section 6): remove them for this panel, or wait for more normals?
4. The regions that read LOSS in three of three normals (section 3): mark them in the table?
5. The limits are provisional: 50 percent for a low share of tumour cells, and those of the lists, the strand line and the hotspots. From 21 normals on a limit for leaving
   rows out is proposed; until then the lists only mark, and the code that would leave rows out is not connected.
6. For a hotspot that is a stretch: count only pieces above a length, so that errors of one base do not cover a true one?
7. The work folder of the final run and `out_before_audit`: the numbers are in section 10.

## 10. Paths and space

- Runs: `/goast/leukemia_awgs_runs/2026-12_heme_N1`, `_N2`, `_N3`; what was made of the three together: `2026-12_heme_normals/together/`.
- `out_before_normals` of the final run is the state before point 17; `pipeline_before_normals` the code of that state.
- Free: 830 GB. What a deletion would free, counted block by block: `work` of the final run 412 GB, `out_before_audit` 2 GB, `out_before_normals` 1 GB (both share their blocks with `out`).
  Of the runs N2 and N3 the work folders hold 144 and 77 GB of their own; 56 GB of N2's are pieces of a step that was stopped. Nothing published, stored or tested links into the work folder of the final run;
  8,853 links of my old comparison folders do. Without it a later change means a new run of the three samples, not a resume.
- Deleted by leave before this note: `out_before_work2`, `out_before_work3`, `out_before_heme`, the work folder of N1.
- A slip that stays: "(1 expected)" is printed without a space before it in one line of the gene table (`region_copies.py`).
