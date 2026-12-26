#!/usr/bin/env python3
"""
apply_vep_transcript_filter_parameter.py

Give the run the parameter that keeps VEP to the Ensembl transcripts in the
small-variant path.

Why
---
The path takes the targeted pipeline's VEP options and its choice of one
consequence per record (patkarlab/nf-core-tspipe, bin/annotate.py at commit
1199a60). That pipeline's cache holds Ensembl transcripts only. The cache on
this server is VEP 113's merged cache, which holds RefSeq transcripts too.
With both, VEP's own pick, which the choice uses among equally severe
consequences, falls on a RefSeq transcript for part of the records (118 of
1,963 sampled records of one sample), so the choice would differ from the
targeted pipeline's. VEP's option --transcript_filter restricts the
annotation to the transcripts the filter names; the value keeps the Ensembl
ones (laboratory, decision D4 of 26 Dec 2026: VEP 113 with the present
cache, the targeted pipeline's options and pick, among Ensembl
transcripts).

Change
------
  nextflow.config   one parameter, vep_transcript_filter, after the other
                    VEP parameters. No step reads it until the path is
                    rewired; the present VEP steps are not touched.

Usage
-----
    python3 tools/patches/apply_vep_transcript_filter_parameter.py --check
    python3 tools/patches/apply_vep_transcript_filter_parameter.py
    python3 tools/patches/apply_vep_transcript_filter_parameter.py --revert

Backup: nextflow.config.veptranscripts.bak
"""

import sys

import patchlib

OLD = """    vep_threads       = 16
"""

NEW = OLD + """    // Small-variant path: the transcripts VEP annotates (its option
    // --transcript_filter). The merged cache holds Ensembl and RefSeq
    // transcripts; the consequence of a record is chosen among the Ensembl
    // ones, as in the targeted pipeline.
    vep_transcript_filter = 'stable_id match ^ENST'
"""

EDITS = {"nextflow.config": [(OLD, NEW)]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "vep_transcript_filter_parameter_v1",
                          ".veptranscripts.bak", EDITS))
