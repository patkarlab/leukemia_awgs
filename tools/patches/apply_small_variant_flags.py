#!/usr/bin/env python3
"""
# Handoff: tool outputs on aWGS_AL_v2 (in progress)

Branch `overhaul/v0.2`. Nothing pushed. This note is written as the phase goes;
sections are added as each part closes.

Limit of every statement below: regression only. Calls are reported; which are
true is for the laboratory to judge against its orthogonal results.

## Copy number

### 1. ichorCNA reports tumour fraction 0 on all three validation samples (open, parked 22 Dec 2026)

Nothing in ichorCNA or its settings was changed. ICHORKARYO, the karyotype
plots and GENEBAF are not ported. Four decisions are open (below).

**Cause.** The ichorCNA run script (`runIchorCNA.R`, 0.4.0) sets the normal
fraction to 1, which prints as tumour fraction 0, when on the training
chromosomes the largest altered segment has 50 bins or fewer
(`--minSegmentBins`) and 5% or less of the bins are altered
(`--altFracThreshold`). The pipeline trains on the even chromosomes only
(`params.ichorcna_chrtrain`).

- Acute myeloid case: the only event is the loss of chromosome 7, which is not
  a training chromosome, so nothing counts as altered.
- B-lymphoblastic case: the only event is a 27 Mb loss on distal 4q (27 bins,
  2% of the bins), below both limits.
- Mixed phenotype case: no segment is called; 0 is the only possible output.

The segments are called the same in every variant below; only the reported
fraction changes.

**Scratch fits on the run's own bin counts** (tumour fraction):

| setting | acute myeloid (49% blasts) | B-lymphoblastic (90%) | mixed phenotype (89%) |
|---|---|---|---|
| as run (even chromosomes) | 0 | 0 | 0 |
| train on all autosomes | 0.89 | 0 | 0 |
| all autosomes, limits lowered to 5 bins and 0.1% | 0.89 | 0.77 | 0 |
| even chromosomes, limits off | 0 | 0.77 | 0 |
| started from 1 minus blasts, estimated | 0.89 | 0.77 | 0 |
| fixed at 1 minus blasts | 0.49 | 0.90 | 0 (printed although the fit was fixed at 0.89) |

Starting the fit from the blast percentage changes nothing. Fixing it there
returns the number put in, and the reset rule still prints 0 when no segment
is altered.

**Chromosome 7 in the acute myeloid case.**

- Depth: log2 ratio -0.85 over all 158 bins, 1.11 copies on average, one copy
  in 89% of cells.
- Allele fractions (Clair3 single-nucleotide calls at depth 20 or more, 11,308
  sites on chromosome 7): 2% lie between 0.35 and 0.65, against 59% on the
  other autosomes; the major-allele group has median 0.906, one copy in 90% of
  cells. The minor-allele group (median 0.19) is biased upward because the
  caller misses the lowest fractions and is not relied on.
- Known results: FISH 95%; blasts 49%.

**Consequences for a purity rule.** The blast percentage is not the clone
fraction (49% against about 90% here). A leukaemia without a chromosomal copy
change gives ichorCNA nothing to estimate from, so 0 means "not estimable",
not "no tumour". The IKZF1 deletion of the B-lymphoblastic case (51 kb) is far
below the 1 Mb bins and comes from the structural and gene-level calls.

**Open decisions (laboratory).**

1. Training set: all autosomes, or the even chromosomes as now.
2. Reset rule: keep 50 bins and 5%, or lower them.
3. Wording when no segment is altered: "not estimable from copy number"
   instead of 0.
4. Blast percentage: left out of the fit, a start value, or a fixed value.

Scratch files: `/goast/tmp/claude_phase1/ichor/` (run script, per-setting
output, allele-fraction script).

### 2. Gene-level copy number reference (decided 22 Dec 2026, not yet done)

No panel of normals exists. The run-mate route stays; every output is to be
labelled "run-mate reference, no panel of normals" and the reference becomes a
parameter.

## Small variants (part B), built on the design of the targeted pipeline

Limit of everything below: regression and scratch runs only. Which calls are
true is the laboratory's to judge against its own results.

### What runs now on aWGS_AL_v2 (legacy panels unchanged)

| step | process | commit |
|---|---|---|
| every record of Clair3, ClairS-TO and DeepSomatic, one row per variant | DEEPSOMATIC, UNION_SMALL_VARIANTS | 7fcf79e |
| gnomAD v4.1 and ClinVar by exact allele (self-tested), VEP 113, all-rows table, selection label | ANNOTATE_SMALL_VARIANTS | 8da3014 |
| OncoVI on the selection | SCORE_ONCOVI | 21cd08f |
| VariantValidator, GeneBe, MobiDetails, OncoKB on the selection, shared cache | QUERY_VARIANT_SERVICES | 24acc03 |
| Filter label, all-rows and PASS tables | LABEL_SMALL_VARIANTS | 2728309 |
| optional expected-variant check | CHECK_EXPECTED_VARIANTS | 3b21294 |

No step removes a row. Rows per sample in the scratch runs: 287,248
(B-lymphoblastic), 290,436 (acute myeloid), 287,156 (mixed phenotype), in and
out of every step. Selection: 199 / 289 / 215 rows.

Reference data, outside the repository, each with a VERSION.tsv:
`/goast/leukemia_awgs_refs/gnomad/v4.1_panel_AL_v2_2026-12-22` (3.6 GB),
`/goast/leukemia_awgs_refs/clinvar/2026-12-22` (file date 15 Dec 2026),
`/goast/leukemia_awgs_refs/service_cache` (26 MB),
`/goast/leukemia_awgs_refs/envs/oncovi` (OncoVI's own environment).

To have the service credentials in the run, start it as
`bin/with_service_credentials.py -- nextflow run ...`; without them GeneBe and
OncoKB read "not assessed" and nothing fails.

### Not yet run for real

The six processes have run under Nextflow as stubs only. Their scripts ran by
hand, in order, on the three samples. The first real run is the closing run of
this phase.

### Findings

1. ClairS-TO published nothing on any panel (directory output declared beside
   its files). Fixed in 7fcf79e.
2. VEP's cache missed 457 of 4,357 gnomAD v4.1 records sampled (all rare);
   the extract returns all of them. VEP's clinical-significance field is not
   specific to the allele and is no longer carried.
3. Clair3 and ClairS-TO report 43 to 46 rows per sample up to 34 bp past
   interval ends. The gnomAD extract is padded by 1 kb, and a row outside the
   regions of an extract reads "not assessed", never "absent".
4. OncoVI stops on a protein notation it cannot read; the step isolates such a
   row and scores the rest.
5. OncoKB calls two intronic indels of the acute myeloid sample "Likely
   Oncogenic" through its genomic-change lookup; shown as OncoKB gives it.

### Decisions of 22 Dec 2026 on part B, as applied

| decision | what changed | commit |
|---|---|---|
| a ClinVar oncogenicity (oncogenic, likely oncogenic) or any somatic clinical impact entry keeps a row in the selection whatever its frequency | `assets/small_variant_selection.tsv`, rule kind `always_present` | 48700e7 |
| OncoVI's value columns read "not scored" on every unscored row | `bin/score_oncovi.py` | 48700e7 |
| NO_CALLER_PASS and LOW_ALT_READS (fewer than 5) active by default | `assets/small_variant_filters.tsv` | 0c8d0cf |
| no empty cell in the all-rows table ('.' where there is no value), with a test on the output | `bin/label_small_variants.py`, new `bin/check_table_cells.py`, run by the module on both tables | 0c8d0cf |
| all-rows table compressed and indexed by position; PASS table plain | `<id>.small_variants.all.tsv.gz` and `.tbi`, about 46 MB per sample instead of 460 MB | 0c8d0cf |
| per service: transcript and consequence it assumed, and a flag where that differs from VEP | four columns per service, one rule (`compare` in `bin/query_variant_services.py`) | 6114474 |
| OncoVI clone checked against the pin at the start of the step | `assets/oncovi_pin.tsv`, `bin/check_pinned_clone.py` | d87100e |

Scratch results on the three samples (B-lymphoblastic / acute myeloid / mixed
phenotype), regression only:

- Selection 211 / 312 / 224 rows (was 199 / 289 / 215). The 12 / 23 / 9 rows
  added are all common variants that carry a somatic clinical impact entry
  in ClinVar; their entries read "Tier IV - Benign/Likely benign" (29),
  "no classification for the single variant" (12) and "Tier III - Unknown"
  (3). No row was added through an oncogenicity entry.
- PASS rows 15 / 17 / 28 (were 19 / 83 / 34). Every known variant keeps PASS:
  NRAS p.Gln61His, PAX5 p.Ile289Phe, FLT3 p.Ala352Pro, KDM6B p.Ser271Gly and
  SETBP1 p.Glu1403Asp in the acute myeloid sample; FLT3 p.Asp835Glu and the
  WT1 frameshift p.Thr382ArgfsTer9 (PASS verdict of one caller, 14 reads of
  59) in the mixed phenotype sample. Most of the rows that leave PASS in the
  acute myeloid sample are calls in DUX4 with one or two reads.
- Two rows that OncoVI scores "Likely Oncogenic" leave PASS and stay in the
  all-rows table with their label: a DDX10 frameshift in the acute myeloid
  sample (21 reads of 51; reported by DeepSomatic alone, with its germline
  verdict; NO_CALLER_PASS) and FLT3 p.Asp835Tyr in the mixed phenotype sample
  (2 reads of 38, DeepSomatic alone; LOW_ALT_READS; OncoKB "Oncogenic").
- Selected rows flagged as differing from VEP by at least one service:
  13 / 23 / 16, none a PASS row. By service: VariantValidator 0 / 0 / 0,
  GeneBe 11 / 18 / 14, MobiDetails 0 / 0 / 0, OncoKB 3 / 5 / 2. Nearly all
  come from the service reading the variant on another transcript. Four are
  on the same transcript: OncoKB reads an intronic variant near a splice site
  as a splice-region variant where VEP does not; three of these are the rows
  OncoKB calls "Likely Oncogenic" (finding 5 above), which is why. "Not
  compared" is frequent and expected: MobiDetails holds about a quarter of
  the selected variants, and OncoKB states a consequence only for genes it
  curates.
- OncoVI clone: at the pinned commit, no tracked file changed. The two files
  that differ are added files, the decompressed copies of two resource files
  the commit holds compressed. The check passes as "pin plus the 2 recorded
  added files".

### Open, for the laboratory

- **The earlier Clair3-only path (VEP_ANNOTATE_CLAIR3, FILTER_AL_REPORT) still
  runs beside the new one on aWGS_AL_v2 and still feeds the report on this
  panel. It is retired in the reporting phase.** Until then the report does
  not show the union tables.
- "Any somatic clinical impact entry" brings common polymorphisms into the
  selection (previous section). If only some tiers should do that, the rule
  is one row of the selection table.
- The difference flag ignores the version of a transcript (NM_x.4 against
  NM_x.5 is the same transcript to the rule); both versions are in the
  columns.
- The services, DeepSomatic and OncoVI steps have not yet run under Nextflow
  (previous section "Not yet run for real").
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patchlib  # noqa: E402

EDITS = {'bin/label_small_variants.py': [('                            highest value among the callers that call the row\n  Filter                    label of the first active rule that holds, or PASS\n', '                            highest value among the callers that call the row\n  <list>                    yes or no: the gene of the row is in a gene list\n                            given with --gene-list <list>=<table> (first\n                            column of the table; aliases resolved)\n  <flag>, <flag>_evidence   for every flag of the flags table: yes or no, and\n                            the active rules of the flag that hold. A flag\n                            moves no row and does not change the Filter label\n  Filter                    label of the first active rule that holds, or PASS\n'), ('__version__ = "0.2.0"\n', '__version__ = "0.3.0"\n'), ('SPLIT_TERMS = re.compile(r"[/|,]")\n\n', 'SPLIT_TERMS = re.compile(r"[/|,]")\nSPLIT_PARTS = re.compile(r"[+;/|,&]")\nNUMERIC_TESTS = ("gt", "ge", "lt", "le")\nTESTS = NUMERIC_TESTS + ("between", "eq", "ne", "has_term", "has_part", "no_term_of")\n\n'), ('        if r["test"] not in ("gt", "lt", "eq", "ne", "has_term", "no_term_of"):\n', '        if r["test"] not in TESTS:\n'), ('        elif r["test"] in ("gt", "lt"):\n            value = float(value)\n', '        elif r["test"] in NUMERIC_TESTS or r["test"] == "between":\n            value = threshold(path, r)\n'), ('\ndef holds(row, column, test, value):\n', '\ndef threshold(path, r):\n    """A number, or for \'between\' a pair low,high."""\n    try:\n        if r["test"] == "between":\n            low, high = (float(x) for x in r["value"].split(","))\n            if low > high:\n                raise ValueError\n            return (low, high)\n        return float(r["value"])\n    except ValueError:\n        raise SystemExit(f"label_small_variants: {path}: value \'{r[\'value\']}\' does not suit test \'{r[\'test\']}\'")\n\n\ndef load_flags(path):\n    """Flags table -> {flag: [(evidence, column, test, value), ...]} of the\n    active rules, flags in the order of the table. A flag whose rules are all\n    inactive is still a column and reads no on every row."""\n    flags = {}\n    for r in read_tsv(path):\n        if r["active"] not in ("yes", "no"):\n            raise SystemExit(f"label_small_variants: {path}: active must be yes or no ({r[\'flag\']})")\n        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", r["flag"]):\n            raise SystemExit(f"label_small_variants: {path}: flag \'{r[\'flag\']}\' must be a column name")\n        if r["test"] not in TESTS or r["test"] == "no_term_of":\n            raise SystemExit(f"label_small_variants: {path}: test \'{r[\'test\']}\' cannot be used for a flag")\n        value = threshold(path, r) if r["test"] in NUMERIC_TESTS + ("between",) else r["value"]\n        flags.setdefault(r["flag"], [])\n        if r["active"] == "yes":\n            flags[r["flag"]].append((r["evidence"], r["column"], r["test"], value))\n    return flags\n\n\ndef load_gene_lists(specs):\n    """--gene-list NAME=TABLE -> {NAME: set of symbols of the first column}."""\n    lists = {}\n    for spec in specs or []:\n        name, _, path = spec.partition("=")\n        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or not path:\n            raise SystemExit(f"label_small_variants: --gene-list wants NAME=TABLE, not \'{spec}\'")\n        rows = [ln.split("\\t")[0].strip() for ln in open(path) if ln.strip() and not ln.startswith("#")]\n        lists[name] = {canonical(s) for s in rows[1:] if s}\n        if not lists[name]:\n            raise SystemExit(f"label_small_variants: gene list {path} is empty")\n    return lists\n\n\ndef canonical(symbol):\n    s = symbol.strip().upper()\n    return (panel_reader.ALIAS_TO_SYMBOL or {}).get(s, s)\n\n\ndef holds(row, column, test, value):\n'), ('    if test in ("gt", "lt"):\n', '    if test in NUMERIC_TESTS:\n'), ('        return n is not None and (n > value if test == "gt" else n < value)\n', '        if n is None:\n            return False\n        return {"gt": n > value, "ge": n >= value, "lt": n < value, "le": n <= value}[test]\n    if test == "between":\n        n = number(cell)\n        return n is not None and value[0] <= n <= value[1]\n    if test == "has_part":\n        return value in SPLIT_PARTS.split(cell)\n'), ('    ap.add_argument("--excluded-loci", type=Path)\n    ap.add_argument("--out-all", required=True, type=Path)\n', '    ap.add_argument("--excluded-loci", type=Path)\n    ap.add_argument("--flags-table", type=Path, help="flags of the rows (optional)")\n    ap.add_argument("--gene-list", action="append", default=[], metavar="NAME=TABLE",\n                    help="adds column NAME: yes when the gene of the row is in the first column of TABLE")\n    ap.add_argument("--out-all", required=True, type=Path)\n'), ('    excluded = panel_reader.load_excluded_loci(str(args.excluded_loci) if args.excluded_loci else None)\n    active = "; ".join(f"{label} ({col} {test} {val if not isinstance(val, set) else \'listed terms\'})"\n', '    excluded = panel_reader.load_excluded_loci(str(args.excluded_loci) if args.excluded_loci else None)\n    gene_lists = load_gene_lists(args.gene_list)\n    flags = load_flags(args.flags_table) if args.flags_table else {}\n    extra = list(gene_lists) + [c for f in flags for c in (f, f + "_evidence")]\n    clash = [c for c in extra if c in ADDED]\n    if clash or len(set(extra)) != len(extra):\n        raise SystemExit(f"label_small_variants: a gene list or flag repeats a column name: {clash or extra}")\n    added = ADDED[:-2] + extra + ADDED[-2:]\n    active = "; ".join(f"{label} ({col} {test} {val if not isinstance(val, set) else \'listed terms\'})"\n'), ('    counts = {}\n    n = n_pass = 0\n', '    counts = {}\n    flag_counts = {}\n    n = n_pass = 0\n'), ('                f"# a cell without a value is written as \'{EMPTY}\'; no cell is empty\\n")\n        fa.write(note)\n', '                f"# a cell without a value is written as \'{EMPTY}\'; no cell is empty\\n")\n        for flag, flag_rules in flags.items():\n            stated = "; ".join(f"{e} ({c} {t} {v if not isinstance(v, tuple) else \'%g to %g\' % v})"\n                               for e, c, t, v in flag_rules) or "no active rule"\n            note += (f"# flag {flag}: yes when any of its active rules holds; it moves no row and does "\n                     f"not change Filter. Rules: {stated}\\n")\n        fa.write(note)\n'), ('        fields = reader.fieldnames + [c for c in ADDED if c not in reader.fieldnames]\n', '        fields = reader.fieldnames + [c for c in added if c not in reader.fieldnames]\n'), ('            derive(row, callers, panel, excluded)\n            hit = []\n', '            derive(row, callers, panel, excluded)\n            symbol = canonical(row.get("SYMBOL", ""))\n            for name, members in gene_lists.items():\n                row[name] = "yes" if symbol and symbol in members else "no"\n            for flag, flag_rules in flags.items():\n                seen = []\n                for evidence, col, test, val in flag_rules:\n                    if evidence not in seen and holds(row, col, test, val):\n                        seen.append(evidence)\n                row[flag] = "yes" if seen else "no"\n                row[flag + "_evidence"] = ";".join(seen) if seen else "none"\n                flag_counts[flag] = flag_counts.get(flag, 0) + bool(seen)\n            hit = []\n'), ('        fh.write(f"all rows\\t{n}\\n")\n    sys.stderr.write(f"label_small_variants: {n} rows, {n_pass} PASS\\n")\n', '        fh.write(f"all rows\\t{n}\\n")\n        for flag, k in flag_counts.items():\n            fh.write(f"flag {flag}\\t{k}\\n")\n    sys.stderr.write(f"label_small_variants: {n} rows, {n_pass} PASS\\n")\n')], 'conf/panels.config': [('            hg38_genes     = "${projectDir}/assets/aWGS_AL_v2_hg38_genes_chr.bed"\n            pgx_t2t        = "${projectDir}/assets/aWGS_AL_v2_pgx_t2t.bed"\n', '            hg38_genes     = "${projectDir}/assets/aWGS_AL_v2_hg38_genes_chr.bed"\n            // Genes with the germline role of the panel design, derived from\n            // the bundle\'s gene table by bin/derive_gene_roles.py --role GERM.\n            // A panel without this key gets no germline column and no\n            // germline candidates table.\n            germline_genes = "${projectDir}/assets/aWGS_AL_v2_germline_genes.tsv"\n            pgx_t2t        = "${projectDir}/assets/aWGS_AL_v2_pgx_t2t.bed"\n')], 'modules/local/label_small_variants.nf': [('// params.small_variant_filters; panel membership is one of the labels.\n\n', '// params.small_variant_filters; panel membership is one of the labels.\n// Flags (params.small_variant_flags, for example possible_germline) are\n// columns beside the label: they move no row and do not change it.\n\n'), ('    tuple val(meta), path(table), path(panel_bed)\n', '    tuple val(meta), path(table), path(panel_bed), path(germline_genes)\n'), ('    path  excluded_loci\n\n', '    path  excluded_loci\n    path  flags_table\n\n'), ('    script:\n    """\n', '    script:\n    // Genes with the germline role of the panel design, when the panel block\n    // names the table: a yes/no column, nothing else.\n    def gene_list = germline_genes.name != \'NO_FILE\' ? "--gene-list germline_role_gene=${germline_genes}" : \'\'\n    """\n'), ('        --excluded-loci   ${excluded_loci} \\\\\n        --out-all         ${meta.id}.small_variants.all.tsv \\\\\n', '        --excluded-loci   ${excluded_loci} \\\\\n        --flags-table     ${flags_table} ${gene_list} \\\\\n        --out-all         ${meta.id}.small_variants.all.tsv \\\\\n')], 'nextflow.config': [('    // Rules in order, each active or not; no rule removes a row.\n    small_variant_filters     = "${projectDir}/assets/small_variant_filters.tsv"\n', '    // Rules in order, each active or not; no rule removes a row.\n    small_variant_flags       = "${projectDir}/assets/small_variant_flags.tsv"\n    small_variant_filters     = "${projectDir}/assets/small_variant_filters.tsv"\n')], 'subworkflows/local/hg38_track.nf': [("                    tuple(meta, tsv, file(panelPath(meta, 'hg38'), checkIfExists: true)) },\n", '                    tuple(meta, tsv, file(panelPath(meta, \'hg38\'), checkIfExists: true),\n                          file(params.panels[meta.panel]?.germline_genes ?: "${projectDir}/assets/NO_FILE",\n                               checkIfExists: true)) },\n'), ('                file(params.excluded_loci,           checkIfExists: true)\n', '                file(params.excluded_loci,           checkIfExists: true),\n                file(params.small_variant_flags,     checkIfExists: true)\n')], 'tests/test_label_small_variants.py': [('\n    (tmp / "exp.tsv").write_text("sample\\tgene\\tprotein\\tchrom\\tpos\\tref\\talt\\n"\n', '\n    # gene list column and flags: columns beside the label, which they do not change\n    (tmp / "genes.tsv").write_text("# note\\nsymbol\\ttier\\nGENEA\\t1\\nGENEC\\t2\\n")\n    (tmp / "flags.tsv").write_text(\n        "# note\\nflag\\tevidence\\tactive\\tcolumn\\ttest\\tvalue\\tnote\\n"\n        "maybe\\thalf\\tyes\\tbest_allele_fraction\\tbetween\\t0.30,0.70\\t\\n"\n        "maybe\\tfull\\tyes\\tbest_allele_fraction\\tge\\t0.85\\t\\n"\n        "maybe\\tverdict\\tyes\\ttwo_FILTER\\thas_part\\tRefCall\\t\\n"\n        "maybe\\tverdict\\tyes\\tone_FILTER\\thas_part\\tLowQual\\t\\n"\n        "maybe\\toff\\tno\\tN_CALLED\\tge\\t1\\t\\n"\n        "other\\tnever\\tno\\tN_CALLED\\tge\\t1\\t\\n")\n    base = [sys.executable, str(LABEL), "--table", str(tmp / "t.tsv"), "--filters-table", str(tmp / "filters.tsv"),\n            "--selection-table", str(tmp / "sel.tsv"), "--callers-table", str(tmp / "callers.tsv"),\n            "--panel-bed", str(tmp / "panel.bed"), "--aliases", str(tmp / "aliases.tsv"),\n            "--excluded-loci", str(tmp / "excluded.tsv"), "--out-pass", str(tmp / "fpass.tsv"),\n            "--out-counts", str(tmp / "fcounts.tsv")]\n    p = subprocess.run(base + ["--out-all", str(tmp / "fall.tsv"), "--flags-table", str(tmp / "flags.tsv"),\n                               "--gene-list", f"listed={tmp / \'genes.tsv\'}"], capture_output=True, text=True, env=env)\n    check("flags and gene list: exit 0", p.returncode == 0, p.stderr[-400:])\n    fl = {r["pos"]: r for r in table(tmp / "fall.tsv")}\n    check("flags change no label and remove no row", len(fl) == len(a) and\n          all(fl[k]["Filter"] == a[k]["Filter"] and fl[k]["Filter_all"] == a[k]["Filter_all"] for k in a))\n    check("every earlier column unchanged", all(fl[k][c] == a[k][c] for k in a for c in a[k]))\n    check("gene list column: member, alias, comma-joined label, not a member",\n          (fl["10"]["listed"], fl["60"]["listed"], fl["30"]["listed"], fl["40"]["listed"], fl["20"]["listed"]) ==\n          ("yes", "yes", "yes", "no", "no"), [fl[k]["listed"] for k in ("10", "60", "30", "40", "20")])\n    check("flag by a band, both ends included", fl["10"]["maybe"] == "yes" and fl["10"]["maybe_evidence"] == "half"\n          and fl["20"]["maybe_evidence"] == "half", fl["10"]["maybe_evidence"])\n    check("flag: no rule holds", fl["70"]["maybe"] == "no" and fl["70"]["maybe_evidence"] == "none", fl["70"])\n    check("flag: two rules, one evidence named once", fl["60"]["maybe"] == "yes" and\n          fl["60"]["maybe_evidence"] == "half;verdict", fl["60"]["maybe_evidence"])\n    check("flag: no number never triggers", fl["90"]["maybe"] == "no")\n    check("inactive rule not applied; a flag without an active rule reads no",\n          all("off" not in r["maybe_evidence"] and r["other"] == "no" and r["other_evidence"] == "none" for r in fl.values()))\n    fnotes = [l for l in (tmp / "fall.tsv").read_text().splitlines() if l.startswith("# flag")]\n    check("flag rules stated in a note", len(fnotes) == 2 and "half (best_allele_fraction between 0.3 to 0.7)" in fnotes[0]\n          and "no active rule" in fnotes[1], fnotes)\n    fc = dict(l.split("\\t") for l in (tmp / "fcounts.tsv").read_text().splitlines()[1:])\n    check("flag counted", fc.get("flag maybe") == str(sum(r["maybe"] == "yes" for r in fl.values())), fc)\n    fbody = [l.split("\\t") for l in (tmp / "fall.tsv").read_text().splitlines() if not l.startswith("#")]\n    check("no empty cell with flags", all(c.strip() for r in fbody for c in r))\n    (tmp / "badflags.tsv").write_text("flag\\tevidence\\tactive\\tcolumn\\ttest\\tvalue\\tnote\\nmaybe\\tx\\tyes\\tN_CALLED\\tbetween\\t5\\t\\n")\n    p = subprocess.run(base + ["--out-all", str(tmp / "bad.tsv"), "--flags-table", str(tmp / "badflags.tsv")],\n                       capture_output=True, text=True, env=env)\n    check("a malformed flag value is refused", p.returncode != 0 and "does not suit" in p.stderr, p.stderr[-200:])\n    (tmp / "badflags.tsv").write_text("flag\\tevidence\\tactive\\tcolumn\\ttest\\tvalue\\tnote\\nFilter\\tx\\tyes\\tN_CALLED\\tge\\t1\\t\\n")\n    p = subprocess.run(base + ["--out-all", str(tmp / "bad.tsv"), "--flags-table", str(tmp / "badflags.tsv")],\n                       capture_output=True, text=True, env=env)\n    check("a flag may not take the name of a column of the step", p.returncode != 0 and "repeats a column name" in p.stderr,\n          p.stderr[-200:])\n\n    (tmp / "exp.tsv").write_text("sample\\tgene\\tprotein\\tchrom\\tpos\\tref\\talt\\n"\n')]}

if __name__ == "__main__":
    sys.exit(patchlib.run(__doc__, "small_variant_flags_v1", ".svflags.bak", EDITS))
