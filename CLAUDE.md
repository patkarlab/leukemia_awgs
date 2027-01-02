# leukemia_awgs: notes for an assistant working in this repository

**Read `docs/HANDOFF_2027-01-02_rehearsal.md` first, whole:** the state, the results and the open
points; then `docs/HANDOFF_2027-01-02_images.md`, `docs/HANDOFF_2027-01-01_one_allele.md`, `docs/HANDOFF_2027-01-01_records_and_wakhan.md`, `docs/HANDOFF_2027-01-01_copy_number_2.md`, `docs/HANDOFF_2026-12-31_copy_number_normals.md`, `docs/HANDOFF_2026-12-31_normals_2.md`, `docs/HANDOFF_2026-12-31_normals.md`, `docs/HANDOFF_2026-12-31_heme_v12.md`, `docs/HANDOFF_2026-12-31_work_3.md`, `docs/HANDOFF_2026-12-31_work_2.md`, `docs/HANDOFF_2026-12-31_multiome_071.md`, `docs/HANDOFF_2026-12-30_after_audit.md`, `docs/HANDOFF_2026-12-30_report_audit.md`, `docs/HANDOFF_2026-12-30_speed.md`, `docs/HANDOFF_2026-12-29_multiome_070.md`, `docs/HANDOFF_2026-12-29_round5.md`, `docs/HANDOFF_2026-12-29_v0.2.0.md`, `docs/HANDOFF_2026-12-28_report_v4.md`, `docs/HANDOFF_2026-12-28_report_v3.md` and `docs/HANDOFF_2026-12-28_report_v2.md`. Then section 2 of `docs/HANDOFF_2026-12-27_report_phase_end.md`, the known results that must
hold, and `docs/HANDOFF_2026-12-27_report_phase.md`, sections 2 to 5: every standing rule in full, the
user's decisions, the working procedure and the paths. Then read
`docs/OVERHAUL_BRIEF.md` (on the server, untracked) and the earlier `docs/HANDOFF_*.md` notes.

Standing rules in brief. The handoff has the full wording; where this list and the handoff differ,
the handoff wins.

1. Work on `develop/v0.3`. `overhaul/v0.2` is closed: no more commits, neither deleted nor changed.
   Never commit to, push to, merge into or rebase onto `main`. Never rewrite history, fetch or force.
2. After a commit has passed its checks and its scan is zero on the strict accession pattern, the
   scratch labels and the flow-cell ids, push it to `develop/v0.3` on origin without asking, and
   name the commit origin holds in every report. No pull request unless asked.
3. General rules only: no gene, sample or case in code, tests or tools. What carries clinical
   meaning (genes, coordinates, thresholds, wording) is a row of a table under `assets/`. The
   code-symbol gate has a ceiling that may only go down.
4. Evidence describes and the reader filters: no pipeline evidence gate; fact columns feed no rule.
5. Legacy panels and the legacy path give identical output, shown by both stored replays at every
   commit.
6. No accession number, patient identifier, scratch label, barcode label, flow-cell id, stated
   blast percentage or age in any tracked file, commit message or report. Samples are named by
   lesion. Leave the commit-msg hook as it is.
7. Tool output is masked by value, nested fields included, before it is printed.
8. Credentials reach a tool through the environment only (`bin/with_service_credentials.py`). Only
   chromosome, position, alleles and HGVS leave the server, never a sample label. Every outside
   answer is cached.
9. No patient report, and no picture of one, leaves the server. Pictures are taken of the
   constructed example only (`tests/constructed_case/`).
10. Never ask the user for a validation sample sheet. Testing is regression only; which calls are
    true is the user's to judge. Say so in every handoff.
11. Pinned tools stay pinned and unedited. Change no pin and port nothing without asking. Never
    edit the SPARSH repositories, the myeloma pipeline, the panel bundle or the targeted pipeline's
    clone, and never read its `references/blacklist_input/`.
12. Change existing code through patch scripts that fail loudly; asset rows through
    `tools/apply_review_rows.py`. The scripts used up to 0.2.0 are not in the tree (nothing reads
    them); they stand in the history of `overhaul/v0.2`. One atomic commit per step, with a
    detailed message.
13. Plan first, begin on approval, and stop where the user said to stop. A known result that
    leaves the default view or leaves PASS is a stop.
14. On the server: work directories under `/goast`; stop only programs you started, by id; ask
    before any step that needs more than 300 GB of new disk.
15. **Fixed rule of the laboratory, 31 December 2026 (17:44, in place of the wording of 13:09): do
    not delete without a backup. The sequencer's BAM files in `/goast/leukemia_awgs/sequences`, of
    patients and of normals, are never changed, and none is deleted before its copy on Google Drive
    has been proven by the steps in `docs/archive_of_reads/WORK.md` (branch `design/report-layout`).
    A permission to make space does not cover them. No password, token or key of the archive goes
    into a chat, a log, the repository or a memory file.**
