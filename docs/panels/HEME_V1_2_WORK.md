# The panel aWGS_HEME v1.2 in the pipeline (written 30 December 2026)

Base: `develop/v0.3` after `docs/after_audit/WORK_3.md`. The speed work, the report fixes, the smaller report, the leukaemia corrections and
`docs/after_audit/WORK_2.md` are done.

Since this was written the block of `AL_v2` has more keys and shared tables, among them `known_places` and `params.alignment_fact_rules`. Both hold places or limits on T2T and
no gene of one panel, so the new panel uses the same tables. The table of the receptor loci (WORK_3, point 2) is one of the panel. Go through every key of `AL_v2` once more
and say for each whether the new panel shares it, has its own, or has none.

The aim: a sample whose sheet says panel `HEME_v1_2` runs through every step that a sample of `AL_v2` runs through, with the tables of
its own panel. `AL_v2`, `AML` and `ALL` give the same results as before.

## Rules

- The panel is locked. No interval, gene or name is changed.
- No file of this panel, and no list of its genes, goes into the repository. The repository holds the path and the checksums.
- No gene, sample or case stands in code.
- Nothing is hard filtered. The tables name, mark and describe.
- At most 48 processors; 300 GB stay free. The alignments of the normals are kept.

## A. The files

1. Take `aWGS_HEME_v1_2_pipeline_tables_v5.zip` from From_Gandalf (MD5 7679c2dbcc16060b4380e87d80525e0a). Versions 1 to 4 are
   not used. Unpack it to
   `/goast/leukemia_awgs_panel/aWGS_HEME_v1_2/pipeline/`, check `MD5SUMS.txt`, make the files read-only. Read `README.txt` there.
   The report takes the gene model on T2T and the table of the single-gene lesions among its rule files (`reportRuleFiles` in
   `workflows/al_awgs.nf`). For this panel both have to be its own.
   The three files of the locked panel in it have to equal those already in `/goast/leukemia_awgs_panel/aWGS_HEME_v1_2/`.
2. Make three more tables there with the scripts of the pipeline and the annotations named in the heads of the `AL_v2` tables:
   `gene_transcripts` (`bin/derive_reference_transcripts.py`, tag MANE Select) and `coding_exons` for both references
   (`bin/derive_coding_exons.py`). Two genes carry a newer symbol in the annotation than in the panel files: `gene_aliases` of the package
   gives both. Say which entries have no transcript. Loci, clusters, repeat entries and genes without a protein are expected there.
   P2RY8 has no coding sequence on chrX of T2T (`docs/leukaemia_corrections/WORK.md`, B); the annotation holds it on chrY only. Say in the
   report of this step which entries of the made tables lie on another chromosome than the entry of the panel, and change nothing.

## B. The block

3. `params.heme_panel_dir` with the path above, and a block `HEME_v1_2` in `conf/panels.config` with the keys of `AL_v2`.
   `disease_scope = 'ANY'`. The switches are those of `AL_v2`. Tables that hold rules and wording and no gene of a panel stay the shared
   ones (`evidence_rules`, `gene_cnv_rules`, `copy_state_columns`, `pgx_depth_facts_columns`, `caller_orientation_columns`, `qc_*`).
   No revision 5.1 keys, no mirror file: there is one interval file for the sequencer. `enrichment_beds` holds that one file (first
   eight characters 16491b70, PAR-masked, mode full).
   `excluded_junctions_derived` is that of `AL_v2` until this panel has its own cohort.
   The MD5 of every file stands in the block as for `AL_v2`.
4. If the folder is absent (another machine, the tests), the other panels have to run as before. Only a sample of this panel stops, with
   one line that names the folder.

## C. Tables that are shared today and become tables of a panel

5. These are read from `params` or from `assets/` for every panel. Let a block name its own; without the key the shared one is used:
   fusion dictionary, fusion anchors, lesion targets, gene aliases, karyotype lesions, small variant hotspots, exceptions of the panel
   check, and the four tables of the report: virtual panels, gene groups, their notes, therapy markers.
   The table is chosen by the panel of the sample, not of the run: a run may hold samples of two panels.
   The panel gate and the check for names in code read the tables of every panel in use.
6. The code check, run here with the names of this panel, finds one leftover: `bin/dashboard_builder/parsers/qc.py` line 69 and
   `templates/overview_tab.html.j2` line 182 name two genes in a help text. Word it without genes. No other code names a gene of the panel.
7. `sparsh_multiome_off_target_panels` lists the panels whose reads outside the targets feed the multiome tool: add `HEME_v1_2`.
8. Search for every other place that compares a panel name or counts on 541 entries, and list what you find before you change it.

## D. The report

9. `partly_covered_genes` is a table of a block, built with the leukaemia corrections: a gene and the words to print. The words stand beside the gene in the gene list, in
   the row of a finding in that gene and in the copy number table. A panel without the table prints nothing.
10. The report draws its buttons from the tables. One is new, Histiocytic. Check that eleven buttons fit the bar on a laptop and on
    a phone.
    The sample sheet gets an optional column `disease_group`. Its value is one of these virtual panels. The report of such a sample opens
    with that button chosen, and says so. Everything else stays one click away, and a finding outside the group is counted beside the
    button, so that nothing is hidden. Without a value the report opens on all genes, as today.
11. The names of the panel and of its version stand where the report names `aWGS_AL_v2` today.
12. Left from the move to SPARSH multiome 0.7.0: where the Jung 2015 call is shown, say that its cutoffs are still chosen by the depth of the
    main alignment. This one line is the only wanted change in reports of `AL_v2`.
12a. Risk group of myeloma. Two new tables of a block, `risk_lesions` and `risk_rules`, and one new column of the fusion dictionary,
    `risk_group`. A panel without them prints nothing.
    For a sample with the disease group Myeloma one card says HR, IR or SR, the rule that gave it, the lesions behind it with their
    evidence, and the reference. The first rule that is met gives the group.
    - Copies are read from the selected hypothesis of the copy number fit and from the gene-level table. Where the two disagree, or the
      share of tumour cells cannot be stated, the lesion counts as not read and the card says so.
    - SR is given only when every lesion could be read. IR is given only when the lesions that would make it HR could be read.
      Otherwise the card says "not assessed", gives what was found and names what is missing. An HR lesion that was found stands,
      whatever else is missing.
    - The card always carries the sentences of the head of `risk_rules`: the serum criterion that DNA cannot give, the shares that hold
      for sorted plasma cells, and, with IR, that the consensus has no intermediate group.
    - Myeloma samples are sorted CD138-positive plasma cells (laboratory, 30 December 2026). The card says so, and still prints the share
      of tumour cells that the copy number fit found. A low share in a sorted sample is stated beside the group, because the sorting may
      have failed.
    - A sorted sample holds few normal cells. In the table of germline candidates of such a sample a line says that inherited and acquired
      variants cannot be told apart by the allele fraction there.
    - `risk_group` of the dictionary stands beside the tier of a named pair, for the disease group Myeloma only.
    - Gain and loss are read against the ploidy of the selected hypothesis, as the head of `risk_lesions` says, not against two copies.
    - Names in `target` are compared as the annotation of the junctions compares them: case is not read, and IGH, IGH_locus and
      IGH_LOCUS are one name. A test holds a junction under each spelling.
    - Double-hit is counted from the letters in the column `criterion`; the sentences of the head on TP53 are printed when both of its
      lesions are found.
    - The rule engine knows no disease and no lesion: both come from the tables. Test all combinations of the lesions.

## E. Proof

13. The panel gate with `--strict` for all four panels: no open finding. Here, with the files of the package, it gave none.
14. Synthetic junctions as a test, with positions read from the panel files and none typed: for each named pair whose genes are both on the
    panel, a break in each gene takes the name of the row. Skip the test when the folder is absent.
15. The three samples of the timed run on `AL_v2`, resumed: every table identical to before, save for the line of point 12. Give the
    number of files compared.
16. One normal, N1, as panel `HEME_v1_2`, from its stored alignment on T2T. This also makes its GRCh38 alignment, which later
    copy number work needs; keep it. Before the run say what it will take in hours and in disk.
17. Look at the report of N1 as a reader does. A normal should name no defining rearrangement. List every reportable junction, every deletion
    target and every hotspot that N1 shows: these are the noise of the new windows, and the laboratory reads them first.

**Stop after 17.** Report in plain words: what works, what differs, what the noise of N1 is, and which decisions are open. N2 and N3 run
after the laboratory has read N1.
