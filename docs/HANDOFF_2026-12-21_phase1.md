# HANDOFF — 2026-12-21 (phase 1: marks, enhancer and MECOM work) → next phase

Phase 1 of `docs/OVERHAUL_BRIEF.md` is done up to the points listed under "Open". Branch `overhaul/v0.2`; nothing pushed; `main` untouched. Work on the dictionary stops here by the laboratory's instruction.

**Limit of every test.** Validation against orthogonal results is the laboratory head's. My test is regression only: stored result sets (six patients, three non-independent analyses each, legacy ALL panel, no alignments) and the three December samples are replayed before and after each change, and every junction gained or lost is reported per patient. Which calls are true is not judged here, except against the three known cases below, whose results the laboratory supplied.

## Validated on three known cases

Final tables of the December re-annotation (`t2t/fusions/<id>.leukemia_annotated.tsv`). Molecules are distinct reads counted from the alignments.

| Case | Expected lesion | Call | Molecules | Callers | Orientation | Status |
|---|---|---|---|---|---|---|
| Acute myeloid, 49% blasts | MECOM rearrangement, FISH 50% of cells | inv(3)(q21.3q26.2), GATA2/RPN1 interval with MECOM, 118 kb from the EVI1 span; MECOM fires by window | 43 | Sniffles, Severus | ++ (an inversion, not t(3;3); no reciprocal junction called) | reported, "at floor" |
| Mixed phenotype, 89% blasts | BCL11B rearrangement (methylation classifier) | t(6;14)(q25;q32), 3.8 to 4.3 kb from BCL11B with 6q25.3; partner matched by band; tier printed "defining?" | 26 | Sniffles, CuteSV, Severus | ++, +-, -+ | reported, "at floor" |
| B-lymphoblastic, 90% blasts | IKZF1 deletion, FISH 90% of cells | deletion of 50.7 kb inside IKZF1, "IKZF1-del (fraction of gene deleted 50%)" | 25 | Sniffles, CuteSV, Severus | +- | reported, lesion table |
| B-lymphoblastic | ZNF384 rearrangement (methylation classifier) | ZNF362 with SMARCA2, anchor only, both derivative junctions, breakends inside both genes | 82 | Sniffles, CuteSV, Severus | ++, +-, -+ | reported, "at floor" |

Reportable junctions per case: acute myeloid 1; mixed phenotype 1; B-lymphoblastic 3 (the two above and del(13)(q12.2q12.2), FLT3 to PAN3, 14 molecules, Sniffles and Severus, +-, tier emerging).

Listed, not reportable, and worth knowing:
- Acute myeloid: a t(6;14)(q25;q32) of 2 molecules (ARID1B with a point 455 kb from BCL11B). Below the floor since an anchor window no longer exempts a named junction.
- B-lymphoblastic: ZNF384 with 11q22.3, 2 molecules, three callers, orientation --. Below the floor by decision. **No ZNF384 rearrangement is reported in this case**; the ZNF362 junction is the candidate for the classifier's result (review table I01, for mark).
- B-lymphoblastic: no deletion between UBTF and ATXN7L3 is called, and no alignment there has a gap of 2 kb or more at a median depth of 62.

**Eleven negatives, mixed phenotype case** (FISH-negative: RUNX1::RUNX1T1, CBFB::MYH11, KMT2A rearrangement, BCR::ABL1, DEK::NUP214, MECOM rearrangement, NUP98::NSD1, loss of 5/5q, loss of 7/7q, trisomy 8, TP53 deletion). Structural part: no reportable row touches RUNX1, RUNX1T1, CBFB, MYH11, KMT2A, BCR, ABL1, DEK, NUP214, MECOM, NUP98, NSD1 or TP53. 182 rows touch those intervals; 16 of them carry an anchor or a name and are listed below the floor (2 to 3 molecules), among them MECOM-window junctions. Before the floor one anchor-only MECOM junction of 2 molecules was reportable in this case. The four copy-number negatives belong to phases 4 and 5 and were not examined.

Wording fixed by the laboratory: "one December sample is a FISH-confirmed MECOM rearrangement; no TLX1 or TLX3 positive case". "Window rule validated on one FISH-confirmed MECOM rearrangement. For TLX1, TLX3, LMO2, MEF2C and MYC it is tested on constructed junctions only; no positive patient sample was available."

## The December rerun: two commits

`/goast/leukemia_awgs_runs/2026-12_rerun_phase1`, neutral sample ids, hard-link publishing.
- Alignment and calling ran from **5522d27** (`pipeline_commit.txt`; that export is kept as `pipeline_alignment_commit/`).
- Annotation was re-run once with `-resume` from **596b8cc** (`annotation_commit.txt`, exported to `pipeline/`). The outputs before it are in `out_before_reannotation/` (hard links).
- The three published fusion tables are byte-identical to the scratch replay at the same commit.
- **Still running when this note was written:** the hg38 variant steps (CLAIR3_PHASED, CLAIRS_TO), ichorCNA and gene copy number, which the earlier run had not finished; reports follow them. `bin/compare.sh out_before_reannotation out` was run mid-way: T2T differs in all three as intended; hg38 "differs" only by tables that did not exist before. Run it again when the run ends. Stop the run only by the PID in `logs/nextflow.pid`.

## What changed in this part of phase 1

| Commit | Content |
|---|---|
| 10054c3 | Annotator: call type is read from breakend orientation; a mismatch keeps the name at tier "review" |
| 836223b | Anchor windows: the design flank of each enhancer-class anchor and MECOM, as a gated asset |
| b6cbb47 | Exclusion list derived from the cohort: both breakends within 200 bp in 2 or more of 9 patients (aWGS_AL_v2) |
| 17923e5 | Support floor on aWGS_AL_v2: 3 distinct molecules and 2 callers, counted from the alignments |
| 7b79ca8 | Dictionary: MECOM with MYC, THADA, CDK6 and ARID1B, each with its band (group H) |
| 99c346b | Annotator: on aWGS_AL_v2 a breakend in the design flank of an enhancer-class anchor or of MECOM fires the anchor |
| 2500b74 | Dictionary: hold del(13)(q12.2q12.2), PAN3 with CDX2/FLT3, at tier review (A13) |
| fcce727 | Support floor: an anchor window no longer exempts a named junction |
| f8540b1 | Test: MECOM with a mate in the CCDC26 entry is named t(3;8) by band |
| 0c3518f | Lesion column: "fraction of gene deleted", not a bare percentage |
| 93412df | Anchors: PRDM16, RARG, HLF, NOTCH1, NKX2-1 and NKX2-5 (group C); NKX2-2 held |
| b2072b2 | Dictionary: the FLT3 to PAN3 deletion is emerging alone, defining with the UBTF deletion (A13) |
| c44e623 | Review table: proposed rows for ZNF362 with SMARCA2 and with TAF15 (group I) |
| 596b8cc | Docs: the anchor window, the derived exclusion list and the support floor |

On aWGS_AL_v2 only (keys of its panel block): anchor windows from the bundle (16 rows), exclusion list derived from the cohort (both breakends within 200 bp in 2 or more of 9 patients; 236 junctions, a named one only on the laboratory's mark), support floor (3 molecules, 2 callers; a named junction exempt only with each breakend in or within 100 kb of the named gene), type of a call read from breakend orientation (mismatch gives tier "review"), and the dictionary columns `with_row`, `tier_with`, `entity_with`.

Reportable junctions per patient, before the series → now: stored six 31→1, 36→1, 41→1, 51→7, 33→7, 47→5; December B-lymphoblastic 60→3, acute myeloid 22→1, mixed phenotype 40→1. Legacy configuration as run: identical after every commit on every column, with one exception that was asked for: the wording of the `lesion` column (18 rows).

## Limits

- Regression only, as above. The six stored patients have no alignments: the callers' read count stands in for molecules there, and every line says so.
- The exclusion list rests on nine patients; regions only aWGS_AL_v2 covers rest on three. RAG-mediated breakpoints recur to the base; they are protected only where the dictionary or the lesion table names them.
- Twelve IGK junctions with both ends in the locus are no longer reported (both breakends in one window). Loss accepted by the laboratory.
- The FLT3 to PAN3 rule does not test whether FLT3 exon 1 is deleted, which separates the two published kinds (Kimura 2022).
- Stub runs do not execute the real command lines of the annotator or the evidence step; the December re-annotation is the only end-to-end run of them.

## Open, for the laboratory

1. Review table rows without a mark: **I01** (ZNF362, SMARCA2), **I02** (ZNF362, TAF15: its present PMID was not checked), F02, F03, F04.
2. **C12, NKX2-2**: held. The bundle has no NKX2-2 entry (the gene lies in the NKX2-4 interval), so no window can be derived. C07 (PTK2B) stays deferred.
3. PMID:28671688 on five T-ALL rows is Liu 2017, not Seki (28671687).
4. Possible gap in the VEP publish rule and the CLAIRS_TO publish: to be checked when the run ends.
5. Carried to later phases, not acted on: monosomy 7 in 95% of cells and NRAS p.Gln61His at 43.9% in the acute myeloid case; the copy-number negatives of the mixed phenotype case; ZEB2 p.H1038R missing from `focal_hotspots_hg38.bed`; LIG4 germline role.
6. Older findings still open: `build_report_bundle.sh` matches samples by substring; variant tables are not masked in restricted mode; CI workflows have not run on GitHub; two older commit messages say "samples".

## Next

Structural variant callers and filterable output, ported from mm-awgs-nextflow (collapse of BND mates, nanomonsv as confirmation, SAVANA, caller comparison, Rearrangements tab). Plan first; no edits before approval.
