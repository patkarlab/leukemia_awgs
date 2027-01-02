#!/usr/bin/env nextflow
/*
 * leukemia_awgs
 * ----------------
 * Dual-reference adaptive WGS pipeline for acute leukaemia (AML and B/T-ALL).
 *
 * T2T track:  realign -> Sniffles2 + CuteSV + Severus -> SURVIVOR
 *                     -> AL fusion annotation; KMT2A-PTD; on-target QC
 * hg38 track: realign -> ClairS-TO (somatic SNV/indel) + ichorCNA (large CNV)
 *                     + Clair3 phased germline -> VEP -> panel filter;
 *                       FLT3-ITD
 *
 * Ported from patkarlab/mm-awgs-nextflow.
 */

nextflow.enable.dsl = 2

def printHelp() {
    log.info """
    leukemia_awgs v${workflow.manifest.version}

    USAGE
        nextflow run main.nf \\
            -profile gandalf,images \\
            --image_processors 0-47 \\
            --sample_sheet samples.csv \\
            --panel        AL_v2 \\
            --outdir       results/

    REQUIRED
        --sample_sheet   CSV: sample_id,minknow_bam,panel,timepoint,notes,
                         enrichment_bed_md5,enrichment_bed,minknow_report,sex
                         and, optional, blast_percent,dna_index,
                         copy_number_hypothesis,age_years,disease_group,
                         tumour_percent
                         (see assets/sample_sheet_template.csv).
                         blast_percent and dna_index are written beside the
                         copy number result and are passed to no rule.
                         blast_percent and age_years are handed to the
                         multiome add-on (--sparsh_multiome), which takes
                         both; no step of the pipeline computes with them.
                         tumour_percent is the share of tumour cells the
                         laboratory measured after sorting; the card of the
                         risk group takes it where the copy number states none.
                         copy_number_hypothesis names the hypothesis of the
                         copy number fit that later steps read (3 or h3,
                         from the sample's index); empty: the default of
                         the rule. Name one and resume to have the selected
                         tables written again for it.
                         disease_group is one of the virtual panels of the
                         panel: the report opens on it, and counts what
                         lies outside. No other step reads it.
                         sex is optional (male or female); where it is
                         empty, sex is read from depth and the tables say so.
                         enrichment_bed_md5 is required for every AL_v2
                         and HEME_v1_2 sample: the first eight characters of the MD5 of
                         the target BED loaded in MinKNOW.

    PANEL
        --panel          AL_v2 | HEME_v1_2 | AML | ALL. Default panel for sample-sheet
                         rows with no `panel` column [${params.panel}].
                         AML and ALL are the legacy panels, kept for
                         reanalysis. The files of HEME_v1_2 lie in
                         the folder --heme_panel_dir. A sheet may mix panels; each sample
                         resolves its own BEDs.

    REFERENCES (defaults point at gandalf paths; override elsewhere)
        --t2t_fasta      T2T-CHM13v2.0 chr-named FASTA
        --t2t_mmi        Pre-built minimap2 index (optional, recommended)
        --hg38_fasta     hg38 FASTA
        --severus_vntr_bed / --severus_pon

    FOCAL DUPLICATION CALLERS
        --focal_dup_targets       TSV of ITD/PTD targets [assets/focal_duplication_targets.tsv]
        --focal_dup_hotspot_bed_hg38  Optional BED of named annotation windows
        --focal_dup_exon_bed_t2t      Optional exon BED for the PTD coverage signal
        --focal_dup_simple_repeat_bed_hg38  BED of the simple repeats of GRCh38, for the column in_simple_repeat
        --focal_dup_simple_repeat_bed_t2t   The same for T2T-CHM13

    TRACK TOGGLES
        --skip_t2t_track --skip_hg38_track
        --skip_sv_calling --skip_fusion_annotation --skip_qc
        --skip_focal_dup --skip_gene_cnv
        --skip_clairs_to --skip_ichorcna --skip_clair3_phased
        --skip_vep_annotate --skip_al_filter
        --skip_report --skip_igv --skip_case_report

    OPTIONAL TABLES AND ADD-ONS
        --pharmacogenomics false  No pharmacogenomics table (on by default
                                  for a panel that names pgx_entries)
        --germline_disclosure false  No germline candidates table
        --sparsh_multiome         SPARSH multiome on the hg38 alignment
                                  (off by default; research use)
        --sparsh_multiome_no_ichorcna false  Let that add-on run its own
                                  ploidy fit and allele scan again (skipped
                                  by default: the pipeline has its own)
        --sparsh_multiome_no_sv_screen false  Let that add-on run its own
                                  search for rearrangements again (skipped
                                  by default: the pipeline has its own)
        --sparsh_multiome_predictions false  With --sparsh: do not hand the
                                  classifier's predictions to that add-on
        --methylation_shared_alignment false  With --sparsh: that add-on
                                  reads the hg38 alignment and not the
                                  reads aligned to the classifier's
                                  reference (no marrow population view)
        --sparsh_multiome_off_target false  For the panels of
                                  sparsh_multiome_off_target_panels: give
                                  that add-on all reads. By default it is
                                  given only those outside the targets of
                                  the panel, which needs --sparsh
        --sparsh                  The SPARSH classifier, on the reads of the
                                  hg38 alignment aligned to its own
                                  reference (off by default; research use)

    GATES (on by default; skipping one removes a safeguard)
        --skip_panel_consistency  Do not check each panel's BEDs and the
                                  fusion tables against it before the run
        --skip_enrichment_check   Do not check the declared enrichment BED
                                  against measured depth. The sheet column
                                  is still required.

    PROFILES
        -profile gandalf,images         the usual way on the project server:
                                        each step in its image (docs/IMAGES.md);
                                        --image_processors says which
                                        processors the steps may use
        -profile conda,docker,gandalf   the former way, conda environments
                                        and docker; the same results
        -profile test                   small synthetic inputs
        -profile stub                   stub-only mode (CI smoke test)

    OUTPUT
        --outdir         Output directory [${params.outdir}]
    """
}

include { AL_AWGS } from './workflows/al_awgs.nf'

/*
 * Help, version and input validation live inside the workflow body rather
 * than as top-level statements. Nextflow 24.10 and later reject statements
 * mixed with script declarations at file scope; this form parses on every
 * version from 23.10 onward.
 */
/*
 * Completion handlers.
 *
 * Registered from a file-scope function rather than written inline in the
 * workflow body. Inside the workflow block the name `workflow` is shadowed by
 * the block itself, so a handler closure nested there sees null instead of the
 * run metadata. At file scope the function body resolves it correctly, and
 * unlike a bare top-level `workflow.onComplete { }` statement it still parses
 * on Nextflow 24.10 and later.
 */
def registerHandlers() {
    // The metadata object is captured here, at registration time. Resolving
    // the name `workflow` from inside the handler closure returns null,
    // because by then the closure's owner chain no longer reaches the script
    // binding. WorkflowMetadata is live, so the captured reference still
    // reports the final status and duration when the handler fires.
    // params is shadowed inside the handler for the same reason as workflow,
    // so the output directory is captured here too.
    def wf  = workflow
    def out = params.outdir

    workflow.onComplete {
        log.info(
            "\n" + ("=" * 60) +
            "\nleukemia_awgs run complete\n" + ("=" * 60) +
            "\nstatus:   " + (wf.success ? "SUCCESS" : "FAILED") +
            "\nrunName:  " + wf.runName +
            "\nduration: " + wf.duration +
            "\noutdir:   " + out +
            "\nworkDir:  " + wf.workDir + "\n"
        )
    }
    workflow.onError {
        log.error "Pipeline failed: ${wf.errorMessage}"
    }
}

workflow {
    if (params.help) {
        printHelp()
    }
    else if (params.version) {
        log.info "leukemia_awgs v${workflow.manifest.version}"
    }
    else {
        if (!params.sample_sheet) {
            error "Missing required parameter: --sample_sheet. Run with --help for details."
        }
        registerHandlers()
        AL_AWGS()
    }
}
