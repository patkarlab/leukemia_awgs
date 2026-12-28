#!/usr/bin/env python3
"""
Pharmacogenomics: the step PGX_ENTRIES in the pipeline.

A row for every pharmacogenomic entry of the panel, with its state, its result and its
meaning (bin/pgx_entries.py). The step reads the table of PHARMACOGENOMICS and the call
files; the steps before it are not changed.
"""

import sys

import patchlib

EDITS = {
    'conf/modules.config': [
        (
            '    }\n'
            '    // The copy state of the selected hypothesis in a table read by position.\n',
            '    }\n'
            '    withName: PGX_ENTRIES {\n'
            '        publishDir = [ path: { "${params.outdir}/hg38/calls/pharmacogenomics/${meta.id}" },\n'
            "                       mode: 'copy', overwrite: true, pattern: '*.{pgx_entries.tsv,pgx_named_positions.tsv}' ]\n"
            '    }\n'
            '    // The copy state of the selected hypothesis in a table read by position.\n',
        ),
    ],
    'nextflow.config': [
        (
            '    pgx_retired_nomenclature  = "${projectDir}/assets/pgx_retired_nomenclature.tsv"\n'
            '    // How the sex of a sample is read where the sample sheet gives none\n',
            '    pgx_retired_nomenclature  = "${projectDir}/assets/pgx_retired_nomenclature.tsv"\n'
            '    // The entries no engine reads: their positions with the allele that\n'
            '    // carries the reported effect, their rules, the groups of drugs, what a result means,\n'
            '    // and the words of the table.\n'
            '    pgx_named_positions       = "${projectDir}/assets/pgx_named_positions.tsv"\n'
            '    pgx_entry_rules           = "${projectDir}/assets/pgx_entry_rules.tsv"\n'
            '    pgx_drug_groups           = "${projectDir}/assets/pgx_drug_groups.tsv"\n'
            '    pgx_implications          = "${projectDir}/assets/pgx_implications.tsv"\n'
            '    pgx_entry_words           = "${projectDir}/assets/pgx_entry_words.tsv"\n'
            '    // How the sex of a sample is read where the sample sheet gives none\n',
        ),
    ],
    'subworkflows/local/pharmacogenomics.nf': [
        (
            '//   PHARMACOGENOMICS        per sample: the engine and the table\n'
            '//\n',
            '//   PHARMACOGENOMICS        per sample: the engine and the table\n'
            '//   PGX_ENTRIES             per sample: a row for every entry of the panel with\n'
            '//                           its state and its meaning; the entries whose\n'
            '//                           variants are single bases are read here\n'
            '//\n',
        ),
        (
            "include { PHARMACOGENOMICS       } from '../../modules/local/pharmacogenomics.nf'\n"
            "include { panelPath              } from './utils.nf'\n",
            "include { PHARMACOGENOMICS       } from '../../modules/local/pharmacogenomics.nf'\n"
            "include { PGX_ENTRIES            } from '../../modules/local/pgx_entries.nf'\n"
            "include { panelPath              } from './utils.nf'\n",
        ),
        (
            '    rules = file(params.pgx_rules, checkIfExists: true)\n',
            '    rules   = file(params.pgx_rules,           checkIfExists: true)\n'
            '    pending = file(params.pgx_pending_alleles, checkIfExists: true)\n'
            '    named   = file(params.pgx_named_positions, checkIfExists: true)\n',
        ),
        (
            '        file(params.pgx_pending_alleles,      checkIfExists: true),\n',
            '        pending,\n',
        ),
        (
            '\n'
            '    emit:\n',
            '\n'
            '    // meta, table, sex table, call files with their index, gVCF with its index\n'
            '    PGX_ENTRIES(\n'
            '        PHARMACOGENOMICS.out.table\n'
            '            .join(sample_sex, by: 0)\n'
            '            .join(CLAIR3_REFERENCE_CALLS.out.gvcf, by: 0)\n'
            '            .join(calls, by: 0)\n'
            '            .join(phased, by: 0, remainder: true)\n'
            '            .filter { row -> row[1] != null && row.size() > 6 && row[5] != null }\n'
            '            .map { row ->\n'
            '                def meta = row[0]\n'
            '                def call_files = row.size() > 8 && row[7] ? [row[7], row[8]] : [row[5], row[6]]\n'
            '                tuple(meta, row[1], row[2], call_files, [row[3], row[4]],\n'
            '                      file(params.panels[meta.panel].pgx_entries, checkIfExists: true))\n'
            '            },\n'
            '        rules, file(params.pgx_entry_rules, checkIfExists: true), pending, named,\n'
            '        file(params.pgx_drug_groups,  checkIfExists: true),\n'
            '        file(params.pgx_implications, checkIfExists: true),\n'
            '        file(params.pgx_entry_words,  checkIfExists: true)\n'
            '    )\n'
            '\n'
            '    emit:\n'
            '    entries   = PGX_ENTRIES.out.entries      // meta, a row for every entry with its state and meaning\n'
            '    named     = PGX_ENTRIES.out.positions    // meta, what was read at the named positions\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "                               'gene_findings'].collect { name ->\n",
            "                               'gene_findings', 'drug_groups'].collect { name ->\n",
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'pgx_entries_step_v1', '.pgxentriesstep.bak', EDITS))
