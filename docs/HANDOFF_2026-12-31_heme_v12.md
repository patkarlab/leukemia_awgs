# The panel aWGS_HEME v1.2 in the pipeline, and what the first normal shows

State of 31 December 2026. The order is `docs/panels/HEME_V1_2_WORK.md` on `design/report-layout`. Points 1 to 17 are done; the work stops here.
**This is regression and measurement only; which calls are true is the laboratory's to judge.** Samples are named by their lesion, normals as N1 to N3.

## 1. What changed

| Points | Commit | What |
|---|---|---|
| 2 | 25edf67 | reference transcripts are found under another name of the gene as well |
| 1, 3 to 9, 13 | 20b1672 | the block `HEME_v1_2`; a panel whose files lie outside the repository, with tables of its own |
| 10 to 12 | 47fc124 | the column `disease_group` of the sample sheet; the sentence on the Jung 2015 cutoffs |
| 12a | 177b98b | the risk group of a disease, from two tables of the panel |
| 14 | f556550 | every named pair of a panel is tried with a made-up junction |

No file of the panel and no list of its genes is in the repository: the block holds names and checksums. Without the folder every other panel runs as before.

**The risk group.** `bin/report_builder/risk_group.py` knows no disease and no lesion. All 192 combinations of the panel's lesions were tried against an oracle that
reads the rules from the top, and again with lesions that were not read. A group is given only where every way the missing ones could turn out leads to it.

**Named pairs.** A break in each gene of a pair takes its name and tier: 393 of the 425 pairs of this panel have both genes on it, 205 of 232 on `AL_v2`; all are right.

## 2. The three samples on `AL_v2`, resumed (point 15)

487 published tables were compared: 459 are the same byte for byte, 18 but for dates or paths. The other 10 name the commit, a version, a file size, or a line of
comment. In the reports 59 of 62 tables are equal by value; the other three are those lists. **16 of 16 known results hold.** The sentence of point 12 is new.
The step of SPARSH multiome ran again once, for the way it reads its panel key; its tables are the same.

## 3. N1 as panel `HEME_v1_2` (point 16)

| | Written down before | Measured |
|---|---|---|
| time | about 1 h 15 min | 1 h 41 min |
| disk | at most 210 GB | 214 GB (output 83, work folder 131) |

At most 48 processors, so the large steps waited for one another; the estimate did not count that. The alignment on T2T is the stored one, handed over. It carries no
methylation tags and no pore or time of a read, so the other steps read N1's sequencer files, from which it was made. The GRCh38 alignment is kept
(`2026-12_heme_N1/out/hg38/bams`, 54 GB). Checks of the run: 136 passed, none failed. The report opens without an error and asks no host.

What reads as it should: 46,XX, two copies everywhere, no gain or loss; sex female from depth; median depth 49, 99.6 percent of the panel at 15 reads; SPARSH "not
callable" and SPARSH multiome "UNPLACED"; no duplication in the starting view; the genes that are read in part named on the tab Quality and beside their rows.

What a run of one sample cannot do: the gene-level depth table needs run mates and was not made. So a deletion target was looked for by junctions only, not by depth.

## 4. The noise of N1 (point 17)

**No defining rearrangement is named.** The full list of junctions, with the reads of N2 and N3 at the same two places, is on the server:
`2026-12_heme_N1/reading/N1_reportable_junctions.tsv`.

**Junctions.** 4,742 events, 101 reportable, 29 of them with 3 molecules or more, **4 in the starting view**. 25 of the 101 are also in N2 or N3.

| In the starting view | Molecules | On GRCh38 | N2, N3 | What it looks like |
|---|---|---|---|---|
| **t(14;16)(q32;q23), tier risk** | 6 | 6 of 6 reads in one piece | 2, 7 reads | a difference between the references that people inherit; not a rearrangement |
| PAR1 deletion, "not an event" | 4 | 4 of 4 in one piece | 1, 0 | the known gap of T2T in P2RY8 |
| T-cell receptor alpha/delta entry to 22q13 | 5 | 0 of 5 | 0, 0 | N1 only; confirmed by nanomonsv; not settled |
| MYC entry to 13q14 | 4 | 0 of 4 | 0, 0 | N1 only; two breaks 2.9 kb apart to one place, as an inserted piece of sequence would give; not settled |

Outside the starting view the dictionary names six more: inv(9)(p24.2p24.1), "not an event", and five of the PAR1 region, two "not an event" and three "review".
The other 92 carry no name; an anchor alone makes them reportable.

**Deletion targets.** One: ATM, inside a deletion of 39 Mb of 11q that rests on 1 molecule; the copy number shows two copies there. Not in the starting view.

**Hotspots.** Two among the 159 variants that pass: PTEN p.(Arg233Gln), 3 reads, 7 percent; and one at codon 26 of a transcript inside the T-cell receptor alpha
region (no gene name), 9 reads, 18 percent. A third call matters more: **SUZ12 p.(Arg654Ter), 6 reads, 13 percent, called oncogenic or pathogenic by four services.**

All three come from DeepSomatic alone and are C to T or G to A at a CpG, most or all alternative reads on one strand. All three are in every normal:

| Alternative reads of all (T2T) | N1 | N2 | N3 |
|---|---|---|---|
| PTEN p.(Arg233Gln) | 5 of 49 | 3 of 68 | 4 of 59 |
| SUZ12 p.(Arg654Ter) | 6 of 52 | 8 of 59 | 1 of 41 |
| codon 26, T-cell receptor alpha | 10 of 59 | 2 of 46 | 4 of 52 |

So they are most likely errors of the assay at a methylated CpG, and will come back in patients.

## 5. The risk card on real tables

A trial report of N1 was built as if its sheet said Myeloma (on the server only). It says "not assessed": the four lesions of copies were not read, for the gene-level table is
missing and a genome without changes gives no share of tumour cells. **It counts the t(14;16) of section 4 as found.** With a gain of 1q this would read HR in a
patient who has none. Until the place is listed, a t(14;16) there has to be looked at on GRCh38.

## 6. Open, for the laboratory

1. The t(14;16) place: a row in the table of known places, "not an event"? It is in 3 of 3 normals.
2. Should the risk card count a junction as not read when every read of it runs through in one piece on GRCh38, listed or not?
3. The three CpG calls: rows of the list from the normals (`docs/normals/LIST_FROM_NORMALS.md`, d1c4c11, which begins after N1 has been read).
4. N2 and N3: run them together with N1, so that the gene-level table is made?
5. The risk card: a genome without any change gives no share of tumour cells, so SR is never given there. A loss of both copies seen by the gene-level table alone, and a
   named junction outside the starting view, count as not read. Is this wanted?
6. The limit below which a share of tumour cells in a sorted sample is called low is 50 percent, my value (`assets/report_disease_groups.tsv`).
7. The printed report carries the words beside the tier, not the card. Should it?
8. `excluded_junctions_derived` is that of the `AL_v2` cohort. Some notes of columns say "leukaemia" in every report; changing them changes `AL_v2`.
9. The depth check cannot tell this panel from one that shares most of its intervals; the checksum in the sheet does.
10. 44 of 844 labels have no MANE Select transcript (loci, clusters, arrays, RNA genes). TPSB2 is not in the T2T annotation. On T2T the exons of P2RY8 lie on chrY
    only and the entry of the panel on chrX; CRLF2 and CSF2RA lie on both. Nothing was changed for it.
11. The work folder of N1 (131 GB) and `out_before_heme` of the final run can go when the laboratory has read N1. Nothing was deleted.
