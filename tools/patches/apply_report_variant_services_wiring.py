#!/usr/bin/env python3
"""
apply_report_variant_services_wiring.py

The step that asks the outside services when a report is built enters the
run, with a switch for each service.

Why
---
Item 13 of the small-variant build: GeneBe, CancerVar, OncoKB and
MobiDetails are asked about the rows of the clinical table when the report
of a case is built, each behind its own switch, with a cache per case that
is read first; the account and the token come from the environment only.
The script (bin/report_variant_services.py), its module and its tables are
new files; this patch joins them to the run.

Change
------
  nextflow.config
        the parameter of the old services table goes (the table and its
        script are removed in the same commit). New: the two tables of the
        step, one switch per service (all on), and a text whose change
        runs a finished task again.
  conf/modules.config
        the step publishes its three kinds of file into one folder per
        case, annotation_cache/<sample>/, which is where it reads the kept
        answers.
  workflows/al_awgs.nf
        the step runs for the samples that get the report of a case, on
        their clinical table; its answers file is one of the files of the
        report. The switches are handed in by the names the services table
        gives them (serviceSwitches); the two tables that say how a block
        is drawn join the asset tables of the report.
  bin/with_service_credentials.py
        its note names the script that now reads the credentials.

Use
---
  python3 tools/patches/apply_report_variant_services_wiring.py --check
  python3 tools/patches/apply_report_variant_services_wiring.py
  python3 tools/patches/apply_report_variant_services_wiring.py --revert
"""

import sys

import patchlib

EDITS = {
    'nextflow.config': [
        (
            '    // ===== Outside services =====\n'
            '    // Inside the run only VariantValidator is asked, for the names of the\n'
            '    // rows of the clinical table; its address, pause and questions are\n'
            '    // rows of the rules table. An address is replaced here without a code\n'
            '    // change, for example\n'
            "    //   variant_service_endpoints = [VariantValidator: 'http://localhost:5001']\n"
            '    // The table of the other services, with the names of the environment\n'
            '    // variables that hold credentials, is read where the report is built.\n'
            '    variant_services          = "${projectDir}/assets/variant_services.tsv"\n'
            '    variant_service_endpoints = [:]\n'
            '    // One cache for all samples and runs; holds answers only.\n'
            "    variant_service_cache     = '/goast/leukemia_awgs_refs/service_cache'\n"
            '    // true: read the cache only, send nothing.\n'
            '    variant_services_offline  = false\n',
            '    // ===== Outside services =====\n'
            '    // Inside the small-variant path only VariantValidator is asked, for the\n'
            '    // names of the rows of the clinical table; its address, pause and\n'
            '    // questions are rows of the rules table. An address is replaced here\n'
            '    // without a code change, for example\n'
            "    //   variant_service_endpoints = [VariantValidator: 'http://localhost:5001']\n"
            '    // The same map replaces the address of a service of the report, by the\n'
            '    // name the services table gives it.\n'
            '    variant_service_endpoints = [:]\n'
            "    // One cache of VariantValidator's answers for all samples and runs.\n"
            "    variant_service_cache     = '/goast/leukemia_awgs_refs/service_cache'\n"
            '    // true: read the caches only, send nothing, in the path and where the\n'
            '    // report is built.\n'
            '    variant_services_offline  = false\n'
            '    // When the report of a case is built, four services are asked about the\n'
            '    // rows of its clinical table (modules/local/report_variant_services.nf).\n'
            '    // The services table names them with their addresses, time limits,\n'
            '    // pauses and the environment variables that hold their credentials; the\n'
            '    // rules table holds the words of the step. Each service has its own\n'
            '    // switch: off, its block in the report reads "not assessed" with that\n'
            '    // reason. Credentials are read from the environment the run is started\n'
            '    // in (bin/with_service_credentials.py), never from a parameter.\n'
            '    small_variant_services      = "${projectDir}/assets/small_variant_services.tsv"\n'
            '    small_variant_service_rules = "${projectDir}/assets/small_variant_service_rules.tsv"\n'
            '    variant_service_genebe      = true\n'
            '    variant_service_cancervar   = true\n'
            '    variant_service_oncokb      = true\n'
            '    variant_service_mobidetails = true\n'
            '    // The answers are kept per case under <outdir>/annotation_cache/<sample>/\n'
            '    // and read first. A finished task is not run again on resume; another\n'
            '    // text here (the day, say) runs it again, and it then asks only what\n'
            '    // the cache does not hold.\n'
            "    variant_services_ask_again  = ''\n",
        ),
    ],
    'conf/modules.config': [
        (
            '    // The report of a case: its folder, and beside it what the check of\n'
            '    // the folder said. The folder is written over as a whole.\n'
            '    withName: REPORT_CASE {\n',
            '    // What the outside services said of the rows of the clinical table of\n'
            '    // a case, asked when its report is built: the answers file the report\n'
            '    // reads, one line per service, and the answers kept per service. The\n'
            '    // step reads the kept answers in this folder before it asks.\n'
            '    withName: REPORT_VARIANT_SERVICES {\n'
            '        publishDir = [ path: { "${params.outdir}/annotation_cache/${meta.id}" },\n'
            "                       mode: 'copy', overwrite: true,\n"
            "                       pattern: '*.{variant_services.json,variant_services.status.tsv,cache.json}' ]\n"
            '    }\n'
            '    // The report of a case: its folder, and beside it what the check of\n'
            '    // the folder said. The folder is written over as a whole.\n'
            '    withName: REPORT_CASE {\n',
        ),
    ],
    'workflows/al_awgs.nf': [
        (
            "include { REPORT_CASE   } from '../modules/local/report_case.nf'\n",
            "include { REPORT_CASE   } from '../modules/local/report_case.nf'\n"
            "include { REPORT_VARIANT_SERVICES } from '../modules/local/report_variant_services.nf'\n",
        ),
        (
            '// What the report of a case is told of the run: for each of those names\n',
            '// The switches of the outside services the report asks, as NAME=true or\n'
            '// NAME=false: one for every row of the services table, by the run\n'
            '// parameter that row names. A row that names a parameter the run does not\n'
            '// have stops the run: a service would otherwise be off without a word.\n'
            'def serviceSwitches(table) {\n'
            '    def lines = file(table, checkIfExists: true).readLines()\n'
            "        .findAll { line -> line && !line.startsWith('#') }\n"
            "    def at = (lines[0].split('\\t') as List).indexOf('parameter')\n"
            '    return lines.drop(1).collect { line ->\n'
            "        def name = (line.split('\\t') as List)[at]\n"
            '        if (at < 0 || !params.containsKey(name)) {\n'
            '            error "${table}: no run parameter ${name} (column parameter)"\n'
            '        }\n'
            '        "${name}=${params[name] ? \'true\' : \'false\'}"\n'
            '    }\n'
            '}\n'
            '\n'
            '// What the report of a case is told of the run: for each of those names\n',
        ),
        (
            "                               'value_styles', 'figures', 'page_views'].collect { name ->\n",
            "                               'value_styles', 'figures', 'page_views',\n"
            "                               'service_blocks', 'service_values'].collect { name ->\n",
        ),
        (
            '        def report_kinds = [\n'
            '            junctions               : T2T_TRACK.out.published_junctions,\n',
            '        // What four outside services say of the rows of the clinical table\n'
            '        // of small variants is asked here, when the report of a case is\n'
            '        // built, for the samples that get one. Each service has its own\n'
            '        // switch; the answers of a case are kept under the output folder,\n'
            '        // where the step reads them before it asks. The answers file is one\n'
            '        // of the files of the report; a service that gave no answer says so\n'
            '        // there, and the step does not fail.\n'
            '        REPORT_VARIANT_SERVICES(\n'
            '            HG38_TRACK.out.small_variants_pass.filter { meta, _table -> hasCaseReport(meta) },\n'
            '            file(params.small_variant_services,      checkIfExists: true),\n'
            '            file(params.small_variant_service_rules, checkIfExists: true),\n'
            '            file(params.small_variant_rules,         checkIfExists: true),\n'
            '            serviceSwitches(params.small_variant_services),\n'
            '            file("${params.outdir}/annotation_cache").toAbsolutePath().toString()\n'
            '        )\n'
            '        def report_kinds = [\n'
            '            junctions               : T2T_TRACK.out.published_junctions,\n',
        ),
        (
            '            variants_pass           : HG38_TRACK.out.small_variants_pass,\n',
            '            variants_pass           : HG38_TRACK.out.small_variants_pass,\n'
            '            variant_services        : REPORT_VARIANT_SERVICES.out.answers,\n',
        ),
    ],
    'bin/with_service_credentials.py': [
        (
            'tasks. Scripts read them from the environment (bin/query_variant_services.py).\n',
            'tasks. Scripts read them from the environment (bin/report_variant_services.py).\n',
        ),
    ],
}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, 'report_variant_services_wiring_v1', '.services_wiring.bak', EDITS))
