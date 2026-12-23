#!/usr/bin/env python3
"""
Gene-level copy number: a rules table, the reference stated in every table,
and the per-bin table.

  First step of the gene-level fixes. Nothing is called differently yet: the
  step gains a rules table, says in every table what it was read against,
  and writes the values it works on.

  The switch is a panel key. A panel block that names a rules table
  (gene_cnv_rules, here aWGS_AL_v2 with assets/gene_cnv_rules.tsv) gets the
  new behaviour; a block without the key runs the step as it was, and its
  tables are byte for byte what they were.

  bin/call_gene_cnv.py (0.1.0 to 0.2.0)
      New options --rules-table and --reference-kind. With a rules table the
      step writes its tables once more through bin/gene_cnv_describe.py: note
      lines at the head (the statement of the reference first) and the
      columns reference_kind and reference_n at the end of every row, and it
      writes <prefix>.gene_cnv_bins.tsv.gz. The run-mates' depths are kept
      for that table (they were dropped once the reference was built). The
      path without the option is not touched.

  bin/gene_cnv_describe.py (new, not part of this patch)
      The statement of the reference ("reference: run-mates, the N other
      sample(s) of the same run, panel and enrichment; no panel of normals.
      A change in one sample of the run can appear inverted in the others"),
      taken from the rules table; the writer of the tables, which refuses an
      empty cell; the per-bin table: for every bin of every panel region the
      depth, whether it counts as covered, the sample's own value, the
      reference value, the reference-adjusted value and each run-mate as a
      column of values (run_mate_1, run_mate_2, in the order of the file
      names, which are not written). The compressed table has the same bytes
      whenever it is written. With one run-mate or none no reference value
      can be built (it needs two); the tables then say "reference: none".

  modules/local/gene_cnv.nf
      The rules table is the seventh element of the input tuple (staged in
      its own folder, so that two absent files cannot collide); the per-bin
      table is an optional output; the task script names the two scripts the
      command now imports.

  subworkflows/local/t2t_track.nf
      The rules table of the sample's panel, or the placeholder. A value of
      gene_cnv_reference other than run-mates stops the run at this point.

  conf/panels.config, nextflow.config
      Key gene_cnv_rules and its checksum in the aWGS_AL_v2 block; new
      parameter gene_cnv_reference = 'run-mates', the only value accepted
      today.

  bin/dashboard_builder/build.py, bin/compare_tables.py
      Their readers of tab-separated tables take lines that start with '# '
      at the head of a table as notes. Without this the header of the three
      gene-level tables would be read as a row. Nothing else of the
      dashboard is changed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/call_gene_cnv.py': [('\nDependencies: pysam, numpy, matplotlib (all in the awgs_sv env).\n', '\nRULES TABLE\n-----------\nWith --rules-table (assets/gene_cnv_rules.tsv; a panel block names it with the\nkey gene_cnv_rules) the step also does what bin/gene_cnv_describe.py\ndescribes: every table says what the reference was, in note lines at its head\nand in two columns, and the per-bin table <prefix>.gene_cnv_bins.tsv.gz is\nwritten. Without the option the tables are byte for byte what they were.\n\nDependencies: pysam, numpy, matplotlib (all in the awgs_sv env).\n'), ('import panel_labels\n\n', 'import panel_labels\n# What the step does with a rules table; beside this script in bin/.\nimport gene_cnv_describe\n\n'), ('__version__ = "0.1.0"\n', '__version__ = "0.2.0"\n'), ('                         "as much as it needs the abnormal ones.")\n    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")\n', '                         "as much as it needs the abnormal ones.")\n    ap.add_argument("--rules-table", type=Path, default=None,\n                    help="Rules and wording of the step (assets/gene_cnv_rules.tsv). "\n                         "With it every table states the reference and the "\n                         "per-bin table is written; without it the step writes "\n                         "what it always has.")\n    ap.add_argument("--reference-kind", default="run-mates",\n                    help="What the reference is built from [run-mates]. Read "\n                         "only with --rules-table, whose rows name the kinds "\n                         "the pipeline builds; today that is run-mates alone.")\n    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")\n'), ('    args = ap.parse_args()\n\n', '    args = ap.parse_args()\n\n    rules = gene_cnv_describe.read_rules(args.rules_table) if args.rules_table else None\n\n'), ('    ref, ref_xr = {}, 1.0\n', '    ref, ref_xr, refs = {}, 1.0, []\n'), ('        w.writeheader(); w.writerows(chrom_rows)\n    for r in chrom_rows:\n', '        w.writeheader(); w.writerows(chrom_rows)\n\n    if rules:\n        # The same rows once more, with the statement of the reference at the\n        # head of every table and in two columns, and the per-bin table.\n        reference = gene_cnv_describe.Reference(rules, args.reference_kind,\n                                                len(args.reference_bam), bool(ref))\n        facts = [\n            f"autosomal on-target median depth {auto_med:.1f}; depth of chrX against the "\n            f"autosomes {xr:.2f}, in the reference {ref_xr:.2f}",\n            f"bins of {args.binsize} bp; reads of mapping quality {args.min_mapq} or more; "\n            f"a bin counts as covered at {args.min_covered_fraction} of the autosomal median",\n            f"call_gene_cnv.py {__version__}; rules table "\n            f"{gene_cnv_describe.rules_identity(args.rules_table)}",\n        ]\n        gene_cnv_describe.write_tables(args.out_prefix, rules, reference, facts,\n                                       chrom_rows, gene_rows, seg_rows, uninformative)\n        # Run-mates in the order of their file names, so that the columns do\n        # not depend on the order of the command line; no name is written.\n        order = sorted(range(len(refs)), key=lambda i: args.reference_bam[i].name)\n        mates = [refs[i]["bins"] for i in order]\n        bpath = Path(f"{args.out_prefix}.gene_cnv_bins.tsv.gz")\n        n_bins = gene_cnv_describe.write_bins(\n            bpath, rules, reference, facts, by_region, smp["bins"], auto_med,\n            args.min_covered_fraction, args.binsize, ref, mates,\n            [autosomal_median(m) for m in mates])\n        sys.stderr.write(f"  {reference.statement}\\n  {n_bins:,} bins -> {bpath}\\n")\n    for r in chrom_rows:\n')], 'bin/compare_tables.py': [('    lines = [l for l in lines if l.strip()]\n    if not lines:\n', '    lines = [l for l in lines if l.strip()]\n    # Lines that start with \'# \' at the head of a table are notes, not rows.\n    while lines and lines[0].startswith("# "):\n        lines.pop(0)\n    if not lines:\n')], 'bin/dashboard_builder/build.py': [('                return list(csv.DictReader(fh, delimiter="\\t"))\n', '                # Lines that start with \'# \' at the head of a table are notes.\n                lines = [ln for ln in fh if not ln.startswith("# ")]\n            return list(csv.DictReader(lines, delimiter="\\t"))\n')], 'conf/panels.config': [('            pgx_entries    = "${projectDir}/assets/aWGS_AL_v2_pgx_entries.tsv"\n\n', '            pgx_entries    = "${projectDir}/assets/aWGS_AL_v2_pgx_entries.tsv"\n            // Rules and wording of the gene-level copy number step. With it\n            // every table of the step states the reference (the run-mates)\n            // and the per-bin table is written. A panel without this key\n            // runs the step as it was.\n            gene_cnv_rules = "${projectDir}/assets/gene_cnv_rules.tsv"\n\n'), ("                pgx_entries     : '11dfae8e',\n            ]\n", "                pgx_entries     : '11dfae8e',\n                gene_cnv_rules  : '29dac5bd',\n            ]\n")], 'modules/local/gene_cnv.nf': [('    tuple val(meta), path(bam), path(bai), path(panel_bed), path(ref_bams), path(ref_bais)\n', "    tuple val(meta), path(bam), path(bai), path(panel_bed), path(ref_bams), path(ref_bais), path(rules, stageAs: 'rules/*')\n"), ('    tuple val(meta), path("${meta.id}.gene_cnv_plots"),         emit: plots, optional: true\n    path "versions.yml",                                        emit: versions\n', '    tuple val(meta), path("${meta.id}.gene_cnv_plots"),         emit: plots, optional: true\n    tuple val(meta), path("${meta.id}.gene_cnv_bins.tsv.gz"),   emit: bins,  optional: true\n    path "versions.yml",                                        emit: versions\n'), ('    def gff_arg = gff.name != \'NO_FILE\' ? "--gff ${gff}" : \'\'\n    """\n', '    def gff_arg = gff.name != \'NO_FILE\' ? "--gff ${gff}" : \'\'\n    // The rules table of the sample\'s panel (key gene_cnv_rules). With it\n    // every table states the reference and the per-bin table is written; a\n    // panel without the key runs the step as it was.\n    def rules_arg = rules.name != \'NO_FILE\'\n        ? "--rules-table ${rules} --reference-kind ${params.gene_cnv_reference}" : \'\'\n    """\n'), ('    #   panel_labels.py\n', '    #   panel_labels.py gene_cnv_describe.py copy_number_tables.py\n'), ('        ${gff_arg} ${refs} \\\\\n', '        ${gff_arg} ${refs} ${rules_arg} \\\\\n'), ('    stub:\n    """\n', '    stub:\n    def with_rules = rules.name != \'NO_FILE\'\n    """\n'), ('    touch ${meta.id}.chrom_cnv.tsv ${meta.id}.gene_cnv.tsv ${meta.id}.gene_cnv_segments.tsv\n    mkdir -p ${meta.id}.gene_cnv_plots\n', '    touch ${meta.id}.chrom_cnv.tsv ${meta.id}.gene_cnv.tsv ${meta.id}.gene_cnv_segments.tsv\n    ${with_rules ? "touch ${meta.id}.gene_cnv_bins.tsv.gz" : \'\'}\n    mkdir -p ${meta.id}.gene_cnv_plots\n')], 'nextflow.config': [("    // ===== Gene-level CNV =====\n    gene_cnv_gff               = '/goast/hemat_data/references/T2T/GCF_009914755.1_T2T-CHM13v2.0_genomic.gff'\n", "    // ===== Gene-level CNV =====\n    // What a sample is read against. 'run-mates': the other samples of the\n    // same run, panel and enrichment. No panel of normals exists, so this\n    // is the only value accepted today; every table of the step states it\n    // (panels whose block names gene_cnv_rules).\n    gene_cnv_reference         = 'run-mates'\n    gene_cnv_gff               = '/goast/hemat_data/references/T2T/GCF_009914755.1_T2T-CHM13v2.0_genomic.gff'\n")], 'subworkflows/local/t2t_track.nf': [('    // it would read as a deletion, or make the tested sample read as a gain.\n    if (!params.skip_gene_cnv) {\n        ch_pool = t2t_bam_bai.map { meta, bam, bai ->\n', '    // it would read as a deletion, or make the tested sample read as a gain.\n    //\n    // A panel block that names a rules table (key gene_cnv_rules) gets the\n    // statement of the reference in every table and the per-bin table; a\n    // block without the key runs the step as it was.\n    if (!params.skip_gene_cnv) {\n        if (params.gene_cnv_reference != \'run-mates\')\n            error "gene_cnv_reference = \'${params.gene_cnv_reference}\': the only reference the pipeline builds today is \'run-mates\'"\n        ch_pool = t2t_bam_bai.map { meta, bam, bai ->\n'), ('                tuple(meta, bam, bai, bed, obams, obais)\n', '                tuple(meta, bam, bai, bed, obams, obais,\n                      file(params.panels[meta.panel].gene_cnv_rules\n                               ?: "${projectDir}/assets/NO_FILE", checkIfExists: true))\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "gene_cnv_rules_table_v1", ".pregcr.bak", EDITS))
