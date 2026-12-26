#!/usr/bin/env python3
"""
apply_annovar_cava_parameters.py

Give the run the parameters of the two annotation tools that the
small-variant path takes over from the targeted pipeline
(patkarlab/nf-core-tspipe): ANNOVAR and CAVA.

Why
---
Both tools are called where they lie on the server, and each is pinned:

  ANNOVAR  its folder; the table of every file it reads with size and
           checksum (assets/annovar_files.tsv: its scripts and the tables
           of the protocol); the build; and the protocol, that is, the
           tables in the order of use, each name:kind with kind g (by
           gene), f (by allele) or r (by region). The protocol is the
           targeted pipeline's (bin/annotate.py at commit 1199a60).
  CAVA     the laboratory's container image and its id; the folder with
           the configuration template and the transcript catalogue taken
           over at step 1 (assets/cava).

A table or an image that differs from its pin stops the step; nothing is
named in code.

Change
------
  nextflow.config   a block of seven parameters after the parameters of
                    the small-variant union. Nothing else is touched; no
                    step reads them until the path is rewired.

Usage
-----
    python3 tools/patches/apply_annovar_cava_parameters.py --check
    python3 tools/patches/apply_annovar_cava_parameters.py
    python3 tools/patches/apply_annovar_cava_parameters.py --revert

Backup: nextflow.config.annovarcava.bak
"""

import sys

import patchlib

OLD = """    small_variant_callers     = "${projectDir}/assets/small_variant_callers.tsv"
"""

NEW = OLD + """
    // ===== ANNOVAR and CAVA on the small-variant records (hg38) =====
    // The annotation tools of the targeted pipeline, called where they lie
    // on the server. Each is pinned, and a pin that does not hold stops
    // the step.
    // ANNOVAR: its folder; the table of every file it reads, with size and
    // checksum (its scripts and the tables of the protocol); the build;
    // and the tables in the order of use, each name:kind with kind g (by
    // gene), f (by allele) or r (by region).
    annovar_dir               = '/goast/hemat_data/targeted-seq-pipeline/software/annovar'
    annovar_files_table       = "${projectDir}/assets/annovar_files.tsv"
    annovar_build             = 'hg38'
    annovar_protocol          = 'refGene:g,cosmic103:f,gnomad211_exome:f,clinvar_20220320:f,avsnp150:f'
    // CAVA: the laboratory's image and its id; the folder with the
    // configuration template, the transcript catalogue and the table of
    // what was taken over.
    cava_image                = 'local/cava:v2.0.15'
    cava_image_id             = 'sha256:1a143a66f9ba1a0271ccb72c61ac15078dd2fc4ffadd5e1d7fe6f9392f2a7a42'
    cava_dir                  = "${projectDir}/assets/cava"
"""

EDITS = {"nextflow.config": [(OLD, NEW)]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "annovar_cava_parameters_v1", ".annovarcava.bak", EDITS))
