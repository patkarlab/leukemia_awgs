# Merge of overhaul/v0.2 into main, and the tag v0.2.0 (29 December 2026)

The laboratory has decided on the merge. Checked from outside on 94ff184: `main` (d819ba6) has one commit the branch lacks; the only conflict is
one heading in `bin/dashboard_builder/CHANGELOG_v041.md`, where `main` put a neutral label in place of a sample label. The rule "never main"
is lifted for this one merge and this one tag, and stands again afterwards. No force push, no rewriting of history, at any time.

## A. Last changes on the branch

1. **Arcs and the diagnosis.** In the circle of page 1 no arc crosses or touches the words in the centre, also with ten and more
   rearrangements (the constructed example with 14 shows it today: the arcs come from both sides and the words lie wider than the free
   disc). Either the words keep to the free disc, or the arcs stay out of the box of the words. Test: the box of the words, at its longest
   allowed length, meets no arc in any of the three forms.
2. **SPARSH multiome 0.6.8 is accepted.** Delete the clone and the weights of 0.6.5, after a check that no configuration, link or run
   record in use points to them. Delete these two folders only, by their full names, and list what went. If the test of the ported functions needs the
   old clone, keep that and say so.
3. **Stated blast shares leave the tracked files.** Every file at the head of the branch, not only those of section 7 of the handoff: also tests,
   tables and the audit. A made-up value in a constructed test stays. The sentence keeps its sense without the number. Print counts only.
4. **`tools/patches/`** holds 247 scripts that each made one edit of the past. If nothing reads them (no test, workflow, module or
   document that is needed to run the pipeline), they are taken out of the head of the branch; the history keeps them. If something reads one, that one stays, and say which.
5. **The front page.** `README.md` still says `v0.1.0-dev`. It has to describe what is there now: the panel, the callers, copy number and ploidy, small
   variants, germline, pharmacogenomics, the two methylation classifiers, the report, how to run it, where the settings are. It says plainly:
   "Proof of concept on three samples. Not validated for clinical use." The known limitations are brought up to date. The manifest in `nextflow.config` gets the version `0.2.0`.
   A `CHANGELOG.md` with one page on what 0.2.0 brings. No result of a sample in either.
6. Full gate. Commit and push to the branch.

## B. Before the merge

7. Scan the whole tree that would go into `main`, not only the last commits: the five patterns, stated blast shares, keys and passwords, e-mail addresses, patient or
   scratch labels in file names, inside the zip of the constructed example, in pictures and in the packed files. Counts only in the output. Anything found: stop and
   show the file name, not the value.
8. List the paths of the server that stand in the files. They may stay; the README says that they are settings of this laboratory.

## C. The merge

9. In a worktree of its own from `origin/main`: `git merge --squash` of the branch. **One commit**, because the history of the branch holds stated
   blast shares and `main` is not to carry it.
10. The one conflict: the neutral label of `main` stays.
11. Proof: the tree equals the head of the branch except for that heading. Show it with `git diff --stat`.
12. The full gate on this tree, and the replays of the legacy panels. Red: stop, nothing is pushed.
13. Message in plain words, what is in it, and the head of the branch it comes from. Push to `main`. If the push is refused, do not go round it:
    stop and say what refused it.
14. Annotated tag `v0.2.0` on that commit: "Proof of concept on three samples with the panel aWGS_AL_v2. Not validated for clinical use." Push the tag.
15. The workflows on GitHub for `main`: say whether they are green, if you can see them.

## D. After it

16. New work starts on a branch `develop/v0.3` from `main`. Create and push it. `overhaul/v0.2` gets no more commits; it is neither deleted nor changed.
17. The runs, the work folder of the timed run (554 GB) and the published reports stay as they are. The reports are not built again and nothing is uploaded.
18. Handoff on the new branch: the commit of `main`, the tag, what A changed, what was found in B, and what comes next (speed, then the pan-heme
    panel and its normals). Then stop.
