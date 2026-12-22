# tools/patches

Patch scripts that changed the code of this pipeline, kept as the record
of how each change was made. They are spent: each was applied once and
committed, and later patches changed the same text, so an older script
run with `--check` may report that the text it expects is gone. The
current files and the git history are the authority, not these scripts.

Rules (22 Dec 2026):

- A patch script is for an edit to code. It fails loudly when the text
  it expects is not found (`patchlib.py`).
- An edit to an asset table does not get a patch script. It goes through
  `tools/apply_review_rows.py` and the gates.
- Nothing here is on the path of a pipeline task. A patch script is not
  named after a gene, a pair or a case.
