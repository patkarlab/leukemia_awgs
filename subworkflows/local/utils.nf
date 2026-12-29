/*
 * Panel path resolution.
 *
 * meta.panel is set once, in PREPARE_INPUT, and every panel-dependent file is
 * looked up through here. Keeping the lookup in one place is what allows a
 * single run to mix AML and ALL samples: nothing downstream reads a global
 * panel parameter.
 *
 * This deliberately returns a path rather than transforming a channel.
 * A helper that wrapped the .map() would not compile under Nextflow's strict
 * syntax, and the inline form at each call site is easier to follow anyway.
 */

/*
 * Panel name -> the name of its block in conf/panels.config.
 *
 * Matched without regard to case, so a sheet may say AL_v2, al_v2 or AL_V2.
 * The block's own spelling is what goes into meta.panel and into every
 * output. An unknown name stops the run.
 */
def panelName(name, sampleId) {
    def wanted = (name ?: params.panel ?: '').toString().trim()
    def hit = params.panels.keySet().find { k -> k.toString().equalsIgnoreCase(wanted) }
    if( hit == null ) {
        def who = sampleId ? "Sample '${sampleId}' requests panel" : "Unknown panel"
        error "${who} '${wanted}', which is not defined in conf/panels.config. " +
              "Known panels: ${params.panels.keySet().join(', ')}"
    }
    return hit.toString()
}

/*
 * First eight characters of a file's MD5, the form in which the panel
 * bundle's manifest and the sequencing SOP quote every checksum.
 */
def md5Hex(path) {
    def digest = java.security.MessageDigest.getInstance('MD5')
    digest.update(file(path).bytes)
    return digest.digest().encodeHex().toString()
}

def md5Prefix(path) {
    return md5Hex(path).substring(0, 8)
}

/*
 * Launch-time check of every panel block.
 *
 *   - Each file a block lists must exist.
 *   - Where a block declares checksums (md5), every file it lists must have
 *     one and must match it. A BED that was re-saved by an editor, or
 *     replaced by another release under the same name, stops the run here
 *     rather than changing calls silently.
 *   - Each enrichment BED must be a file of the block, and the checksum
 *     declared for that file must be the key it is listed under.
 *
 * All failures are collected and reported together.
 */
def verifyPanelFiles() {
    def notFiles = ['disease_scope', 'md5', 'enrichment_beds', 'enrichment_check',
                    'collapse_bnd_mates', 'nanomonsv', 'savana',
                    'small_variant_union', 'copy_number_fit',
                    'event_merge_complete_rows', 'junctions_by_orientation',
                    'support_from_merged_records', 'case_report', 'multiome_outside_classifiers',
                    'multiome_second_alignment_signatures',
                    'duplication_facts']
    def problems = []
    def nFiles = 0
    def nSums = 0
    params.panels.each { name, entry ->
        def declared = entry.md5 ?: [:]
        def fileKeys = entry.keySet().findAll { k -> !(k in notFiles) }
        fileKeys.each { key ->
            def f = file(entry[key].toString())
            nFiles += 1
            if( !f.exists() ) {
                problems << "panel ${name}, ${key}: file not found: ${entry[key]}"
            }
            else if( declared ) {
                if( !declared[key] ) {
                    problems << "panel ${name}, ${key}: no checksum declared in the block's md5 map"
                }
                else {
                    def got = md5Prefix(f)
                    nSums += 1
                    if( got != declared[key].toString() )
                        problems << "panel ${name}, ${key}: MD5 ${got}, declared ${declared[key]}: ${entry[key]}"
                }
            }
        }
        declared.keySet().findAll { k -> !(k in fileKeys) }.each { k ->
            problems << "panel ${name}: md5 declared for '${k}', which the block does not list"
        }
        (entry.enrichment_beds ?: [:]).each { prefix, bed ->
            ['bed', 'targets'].each { field ->
                if( !(bed[field] in fileKeys) )
                    problems << "panel ${name}, enrichment BED ${prefix}: '${field}' names '${bed[field]}', which the block does not list"
            }
            if( bed.bed in fileKeys && declared[bed.bed]?.toString() != prefix.toString() )
                problems << "panel ${name}, enrichment BED ${prefix}: its file '${bed.bed}' is declared with MD5 ${declared[bed.bed]}"
            if( !(bed.mode in ['full', 'restricted']) )
                problems << "panel ${name}, enrichment BED ${prefix}: mode '${bed.mode}' is neither 'full' nor 'restricted'"
            if( !bed.file_name )
                problems << "panel ${name}, enrichment BED ${prefix}: no file_name (the name of the file as MinKNOW holds it)"
        }
        if( entry.enrichment_beds ) {
            def check = entry.enrichment_check ?: [:]
            ['probe_intervals', 'added_targets'].each { field ->
                if( !(check[field] in fileKeys) )
                    problems << "panel ${name}, enrichment_check: '${field}' names '${check[field]}', which the block does not list"
            }
        }
    }
    if( problems ) {
        error "Panel files failed verification (conf/panels.config):\n  - " + problems.join("\n  - ")
    }
    log.info "Panel files verified: ${nFiles} files present, ${nSums} checksums matched"
}

def panelPath(meta, String key) {
    def name = panelName(meta.panel, meta.id)
    def entry = params.panels[name]
    def path = entry[key]
    if( path == null )
        error "Panel '${name}' has no '${key}' entry. Check conf/panels.config."
    return path
}

/*
 * Focal-duplication targets.
 *
 * Which genes are scanned for internal tandem or intragenic duplication, on
 * which reference, with which size and support thresholds, is data in
 * assets/focal_duplication_targets.tsv. Nothing here names a gene.
 *
 * Returns rows filtered to one reference and one detection mode; the caller
 * then pairs them with samples and drops rows out of scope for that sample's
 * panel.
 */
def focalTargets(String reference, String mode) {
    return Channel
        .fromPath(params.focal_dup_targets, checkIfExists: true)
        .splitCsv(header: true, sep: '\t')
        .filter { row ->
            row.reference?.toLowerCase() == reference &&
            row.mode?.toLowerCase() == mode
        }
}

/*
 * The files ANNOVAR reads, as its pin lists them
 * (params.annovar_files_table): its scripts lie in the folder of ANNOVAR
 * itself, its tables in the folder humandb under it. Returns the files of
 * one kind, 'scripts' or 'tables', under params.annovar_dir. A listed file
 * that is not there stops the run.
 */
def annovarFiles(String kind) {
    def listed = file(params.annovar_files_table, checkIfExists: true).readLines()
        .findAll { line -> line && !line.startsWith('#') }
        .drop(1)
        .collect { line -> line.split('\t')[0] }
    def wanted = kind == 'scripts'
        ? listed.findAll { name -> !name.contains('/') }
        : listed.findAll { name -> name.startsWith('humandb/') }
    return wanted.collect { name -> file("${params.annovar_dir}/${name}", checkIfExists: true) }
}
