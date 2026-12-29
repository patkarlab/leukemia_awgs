# The first normals of the pan-heme panel: is the panel good enough to be locked?

Panel aWGS_HEME version 1.2, sequenced from 24 December 2026. Data: `/goast/leukemia_awgs/sequences/20261224_aWGS_NORMALS`.
This is a measurement. It builds no panel of normals, changes no pipeline code and calls no variant.
The answer decides whether the target file stays as it is. If it changes, these normals cannot be used for the
panel of normals, and the others must wait.

The normals are people. Name them N1, N2, ... everywhere. The key from label to sample or barcode stays in one file on
the server, outside every repository, report and upload.

## A. What is there (read only)

1. List the run: how many flow cells and samples, which kinds of files, sizes, whether the copy is complete (no file still
   growing; count and size against the run report where it holds them). Every file opens.
2. From the MinKNOW report (`report_*.json` or the like): reference file, target file, number of regions and bases, enrich
   or deplete, kit, barcode at both ends or not, basecalling model with modified bases or not, run hours, active pores at the
   start. Expected: the PAR-masked reference with NC names (`..._genomic.PARmask.fa`), `aWGS_HEME_v1_2_t2t_NC_forMaskedY.bed`,
   **689 regions, about 236 megabases**, enrich. 702 regions is a void draft and 657 is version 1.1: then stop.
3. If the report is missing, say so. Test the file from the reads instead (point 9).

## B. The target file

4. Find it on this server by its MD5, wherever it lies: NC names `16491b7075f94d3b308f4b1a0e277580`, chr names
   `b1749bb55360e0dda42bad5ca9aa6852`, genes `a70c300ea9febffb1773a37cca3546aa`. The run folder may hold the first.
5. If only the NC file is there, make the chr file by replacing the contig names (NC_060925.1 to NC_060946.1 are chr1 to
   chr22, NC_060947.1 is chrX, NC_060948.1 is chrY) and nothing else. Its MD5 must be the one above. If it is not, stop.
6. If neither is there, stop and tell the user. Take no other file and download nothing.
7. The files of this panel go into no repository: the repository is public.

## C. Alignment and depth

8. Run folder `/goast/leukemia_awgs_runs/2026-12_heme_normals`. Align to T2T with the commands, index and versions of
   MERGE_MINKNOW and REALIGN_T2T at the present commit, because these alignments are meant to serve as normals later. No GRCh38,
   no GRCh37, no caller. Use samples one after another; at most 48 processors; stop below 300 GB free.
9. For each normal:
   - mean depth of the panel, and the share of its bases at 10, 15, 20 and 30 times;
   - mean depth of every one of the 689 regions, with the share at 10 times and the share of reads with mapping quality 0;
   - depth outside the panel, and the ratio of the two;
   - region shared by X and Y (the CRLF2, CSF2RA, P2RY8 region) against the median of chromosomes 1 to 22;
   - sex as read from X and Y;
   - reads: number, bases, N50 and mean length on the panel; the share and length of rejected reads, from the adaptive
     sampling table where there is one, else from the length of the reads outside the panel;
   - yield of each barcode, and reads without a barcode.
   Use `qc_al_sample.py` and its settings where it measures the same thing, so that the numbers compare with the leukaemia panel.
10. Pass, as the procedure of the panel says: mean depth 30 times or more; 95 percent of the panel at 10 times or more; the
    region shared by X and Y at 0.85 or more. A region below half of the sample's own average is Low. Compare regions on X and Y
    within the sex of the sample.
11. Low regions: list them once for all normals, with the depth in each, and sort them into: low in every normal (panel or
    mapping), low in one (sample). For the first kind say what explains it: near-identical copies elsewhere (mapping quality 0),
    satellite, a very short region, or nothing found. Also list regions above twice the average.
12. Compare with the three samples of the leukaemia panel on the regions both panels share: depth relative to the sample's own
    average. Name regions that do clearly worse on the new panel.
13. How alike are the normals: for each region the spread of the relative depth between them. This says how well a panel of normals
    can work. Give the median spread and the ten worst regions.

## D. Hand over

14. A short report, first sentence: passes, passes with remarks, or fails, for each normal and for the panel.
15. One table with the 689 regions and a column for each normal (mean depth and share at 10 times), as TSV, for the pilot sheet
    of the panel workbook. One table with the figures of each normal. Two pictures: depth per region along the genome for all
    normals, and the share of the panel at each depth.
16. Keep the alignments. Write nothing into the folder of the sequences.
