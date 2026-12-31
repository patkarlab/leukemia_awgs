# Before the new panel (written 31 December 2026)

Base: `develop/v0.3` at 278bf7e or later. Three small jobs, then the new panel. No caller, filter, limit or starting view changes.

## A. Two corrections in the report

1. **"Not an event" needs the reads as well as the place.** Today the place alone decides (`known_place_event` = no of all records). A true deletion whose two ends happen to lie within
   200 bases of the PAR1 row would lose its tier "defining". So "not an event" is shown only where the place says no **and** every read that was looked at runs through in one
   piece on GRCh38, with at least one such read. If one read or more does not, or if the fact was not made, the tier of the dictionary stays, the words of the
   place stay beside it, and one line is added: "The reads do not confirm this: look at them on GRCh38." The rule stands in the table and not in code. The eight rows of today
   have to stay "not an event" (17 of 17, 5 of 5, 3 of 3, 2 of 2, 13 of 13, 3 of 3, 3 of 3, 5 of 5). Tests: a true deletion at the same place, one with mixed reads, one without the fact.
2. **A deleted drug entry inside a receptor locus.** PRSS1 and PRSS2 lie inside the T-cell receptor beta region, which leukaemic cells often rearrange. Such a deletion is acquired and says
   nothing of the inherited gene. Where the whole entry lies inside a receptor locus of the panel, the sentence reads: "Deleted in {molecules} by {callers}, inside the {locus} region: probably a
   receptor rearrangement of the leukaemic cells, not an inherited loss. The genotype may rest on one copy only." The receptor loci come from a table of the panel, and no gene is named
   in code. CYP2D6 keeps its sentence. State, class and result stay.

## B. SPARSH multiome 0.7.1

3. Only once the tag v0.7.1 stands in `patkarlab/sparsh_multiome_dev` and leads to a34157085de3150e9fe0df444768e59c75ac53dd. Otherwise leave out part B and say so.
4. A new pinned clone and weights folder beside those of 0.7.0, with their checksums. `--no_sv_screen` goes into the command of the step SPARSH_MULTIOME and into the text of its options, as a
   parameter that is on by default in this pipeline. The places named in section 3 of `docs/HANDOFF_2026-12-31_multiome_071.md` are brought up to date.
5. The results of 0.7.1 for the three samples come from the trial with the switch, or from a new run of this step alone. Every result has to equal the present one, save for the
   differences listed in that note.
6. The clone and the weights of 0.7.0 and the trial folder stay until the laboratory has seen the reports.

## C. Tidying

Each of the two points is done only if the prompt says that Nikhil allows it. Otherwise leave it out and say so.

7. The 223 old files listed in `/goast/tmp/claude_phase1/w2/d12.list` are deleted just before the reports are built again, so that the new list of files no longer names them. That the list of
   published files names them is no reason to keep them: it names every file. Check first that size and checksum still agree with the list.
8. The 48 links of the finished trials (`r5/c`, `speed/g3`, `speed/gene`) are removed, the links only. Then the checks of point 19 of `docs/multiome_pin/PROOF_0.7.1.md` are made again. If all hold,
   `/goast/leukemia_awgs_runs/2026-12_timed_run/work` is deleted, and only that folder. Before it, prove that the 12 files with a second name open by that name, and
   write down their size and link count. After it, prove that they are still there with the same size. Free space before and after from `df`.

## Proof

9. All tests, both stored replays, stub run and lint. The 16 known results hold. The starting view has the same events in the same order.
10. The three reports are built again by resume, with the list of steps shown first. No alignment, caller or classifier runs, save for SPARSH_MULTIOME if point 5 needs it.
11. `leukemia_reports_v9_small.zip` is made as the small file of version 8 was: pictures of every tab and the tables, no sample label, nothing else. Upload it to From_Gandalf only if the
    prompt says that Nikhil allows it.
