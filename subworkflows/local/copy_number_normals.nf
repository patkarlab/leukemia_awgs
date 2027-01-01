/*
 * Copy number read against the normals of the panel, for the samples of the panel that
 * params.cnv_normals_panel names. The folder params.cnv_normals holds, beside its MD5SUMS.txt:
 *
 *   cnv_bins.tsv.gz        the fixed bins of the panel           (bin/derive_cnv_bins.py)
 *   cnv_exons.tsv.gz       the exons that belong to them
 *   normal_<n>.counts.tsv.gz   each normal, counted once         (bin/cnv_count.py)
 *   normals_cnv.tsv        number, sex, counts, sha256           (read by bin/cnv_pool.py)
 *   cnv_limits.tsv         the limits, from the normals          (bin/derive_cnv_limits.py)
 *
 * A sample whose counts are those of a normal is read against the others. A run without the structural table has no
 * junction vote. A sample without phased variants is not read here, since the copies need them. The tables of the panel say for
 * which genes a weak loss (lesion_targets, mode deletion) or a weak gain (report_gene_groups) is in the starting view.
 *
 * ExomeDepth is run with params.cnv_normals_exome_depth only. Whether it then votes is a row of the rules (exome_depth_votes).
 */
include { CNV_NORMALS_READS       } from '../../modules/local/copy_number_normals.nf'
include { CNV_NORMALS_CNVKIT      } from '../../modules/local/copy_number_normals.nf'
include { CNV_NORMALS_EXOME_DEPTH } from '../../modules/local/copy_number_normals.nf'
include { CNV_NORMALS_VERDICT     } from '../../modules/local/copy_number_normals.nf'
include { panelPath               } from './utils.nf'
include { panelTable              } from './utils.nf'
include { checkedFolder           } from './utils.nf'

workflow COPY_NUMBER_NORMALS {

    take:
    t2t_bam_bai      // meta, the T2T alignment, its index
    hg38_bam_bai     // meta, the GRCh38 alignment, its index
    phased           // meta, the phased calls on GRCh38, their index
    sample_sex       // meta, the one-line table of SAMPLE_SEX
    junctions        // meta, the structural table; empty in a run without it
    segments         // meta, the segments of the gene-level step; empty in a run without it

    main:
    normals = checkedFolder(params.cnv_normals, params.cnv_normals_md5, 'The counts of the normals')
    rules   = file(params.cnv_normal_rules, checkIfExists: true)

    CNV_NORMALS_READS(
        t2t_bam_bai
            .filter { meta, _bam, _bai -> meta.panel.toString() == params.cnv_normals_panel.toString() }
            .join(hg38_bam_bai, by: 0)
            .join(phased,       by: 0)
            .map { meta, bam, bai, hg38_bam, hg38_bai, vcf, tbi ->
                tuple(meta, bam, bai, hg38_bam, hg38_bai, vcf, tbi,
                      file(panelPath(meta, 't2t_chr'), checkIfExists: true),
                      file(panelPath(meta, 'hg38'),    checkIfExists: true))
            },
        normals, rules
    )
    with_sex = CNV_NORMALS_READS.out.counts.join(sample_sex, by: 0)
    CNV_NORMALS_CNVKIT(with_sex, normals, rules,
                       file(params.t2t_fasta, checkIfExists: true), file(params.t2t_fai, checkIfExists: true))
    exome_depth = Channel.empty()
    if (params.cnv_normals_exome_depth) {
        CNV_NORMALS_EXOME_DEPTH(with_sex, normals, rules)
        exome_depth = CNV_NORMALS_EXOME_DEPTH.out.calls
    }
    CNV_NORMALS_VERDICT(
        CNV_NORMALS_READS.out.copies
            .join(CNV_NORMALS_CNVKIT.out.read,         by: 0)
            .join(exome_depth.map { meta, calls, fit -> tuple(meta, [calls, fit]) }, by: 0, remainder: true)
            .join(junctions,                           by: 0, remainder: true)
            .join(segments,                            by: 0, remainder: true)
            .filter { row -> row[1] }
            .map { meta, copies, cnr, cns, pool, exome, table, own ->
                def targets = panelTable(meta.panel, 'lesion_targets', params.al_lesion_targets)
                def groups  = panelTable(meta.panel, 'report_gene_groups', "${projectDir}/assets/report_gene_groups.tsv")
                tuple(meta, copies, cnr, cns, pool, exome ? exome[0] : [], exome ? exome[1] : [], table ?: [], own ?: [],
                      targets ? file(targets, checkIfExists: true) : [], file(groups, checkIfExists: true))
            },
        normals, rules,
        file(params.cytoband_bed_t2t, checkIfExists: true)
    )

    emit:
    verdicts = CNV_NORMALS_VERDICT.out.verdicts      // meta, the verdicts
    regions  = CNV_NORMALS_VERDICT.out.regions       // meta, one line for each region of the panel
    segments = CNV_NORMALS_VERDICT.out.segments      // meta, the segments of the gene-level step beside the starting view
    arms     = CNV_NORMALS_VERDICT.out.arms          // meta, the chromosome arms
    pool     = CNV_NORMALS_VERDICT.out.pool          // meta, how many normals, and whether X and Y were read
}
