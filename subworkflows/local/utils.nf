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
    if( !panelIsHere(hit) ) {
        def who = sampleId ? "Sample '${sampleId}': " : ''
        error "${who}the files of panel ${hit} are not on this machine: folder " +
              "${params.panels[hit].folder ?: '(none named)'} not found (key folder of its block in conf/panels.config)."
    }
    return hit.toString()
}

/*
 * Whether the files of a panel are on this machine. A block may name the
 * folder its files lie in (key folder), for a panel whose files are not part
 * of the repository. Where that folder is absent every other panel runs as
 * before; only a sample of that panel stops the run (panelName).
 */
def panelIsHere(name) {
    def block = params.panels[name]
    return !block.containsKey('folder') || (block.folder && file(block.folder.toString()).isDirectory())
}

/*
 * A table that every panel shares unless its block names one of its own.
 * `key` is the key of the block, `shared` what a panel without it uses (a
 * parameter of the run, or a file of assets/). The choice is that of the
 * panel of the sample: a run may hold samples of two panels.
 */
def panelTable(name, String key, shared) {
    return params.panels[name.toString()]?.get(key) ?: shared
}

/*
 * The hotspot residues for a sample: those of its panel, or the shared ones.
 */
def hotspotsOf(meta) {
    return file(panelTable(meta.panel, 'small_variant_hotspots', params.small_variant_hotspots), checkIfExists: true)
}

/*
 * A value of the block of a panel, or null. For a step that needs one in its
 * script: a script that reads the map of the blocks itself has the whole map
 * in the cache key of its tasks, and a new panel would repeat it for every
 * sample of every other one.
 */
def panelValue(meta, String key) {
    return params.panels[meta.panel]?.get(key)
}

/*
 * The panels whose tables the check of the names in code reads: those of the
 * repository, and those of the run whose files lie in a folder of their own.
 */
def panelsForCodeCheck(inUse) {
    return params.panels.keySet().collect { name -> name.toString() }
        .findAll { name -> !params.panels[name].containsKey('folder') || name in inUse }
}

/*
 * The tables of the report of a case that a panel has as its own, by the
 * name of the shared table each stands in for: pairs of name and file. The
 * key report_texts names a table of a few rows of report_texts.tsv only,
 * which are put in the place of the rows of the same name.
 */
def reportTablesOfPanel(meta) {
    def shared_of = [report_virtual_panels : 'panel_virtual_panels.tsv',
                     report_gene_groups    : 'report_gene_groups.tsv',
                     report_gene_group_notes : 'report_gene_group_notes.tsv',
                     report_therapy_markers : 'report_therapy_markers.tsv',
                     report_texts          : 'report_texts.tsv:rows']
    return shared_of.findAll { key, _name -> panelValue(meta, key) }
        .collect { key, name -> [name, file(panelValue(meta, key), checkIfExists: true)] }
}

/*
 * The disease group a sample sheet names, in the spelling of the table of the
 * virtual panels (list panel of report_gene_group_notes, the panel's own or
 * the shared one), or ''. Compared without regard to case. A name the table
 * does not have stops the run, and so does one for a panel without a report
 * of the case: nothing else reads it.
 */
def diseaseGroup(String wanted, panel, sampleId) {
    if( !wanted ) return ''
    if( !params.panels[panel].case_report ) {
        error "Sample '${sampleId}': disease_group is given, and panel ${panel} has no report of the case, " +
              "which alone reads it. Leave the cell empty."
    }
    def table = panelTable(panel, 'report_gene_group_notes', "${projectDir}/assets/report_gene_group_notes.tsv")
    def lines = file(table, checkIfExists: true).readLines().findAll { line -> line && !line.startsWith('#') }
    def names = lines.first().split('\t') as List
    def groups = lines.drop(1).collect { line -> line.split('\t') as List }
        .findAll { cells -> cells[names.indexOf('list')] == 'panel' }
        .collect { cells -> cells[names.indexOf('group')].toString() }
    def hit = groups.find { name -> name.equalsIgnoreCase(wanted) }
    if( hit == null ) {
        error "Sample '${sampleId}': disease_group is '${wanted}'. Panel ${panel} has: ${groups.join(', ')}. " +
              "Give one of them, or leave the cell empty to open the report on all genes."
    }
    return hit
}

/*
 * The command of a step that lays those tables in the place of the shared
 * ones: `names` as above, each file staged in a folder of its own,
 * panel_tables/<n>/. Nothing for a panel without own tables.
 */
def panelTablesCommand(names) {
    if( !names ) return '# every table of the report is the shared one'
    def given = names.withIndex().collect { name, n -> "--own ${name}=\$(ls panel_tables/${n + 1}/*)" }
    return "panel_report_tables.py --folder report_assets ${given.join(' ')}"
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
 * Launch-time check of every panel block whose files are on this machine.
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
    def notFiles = ['folder', 'variant_source_files', 'disease_scope', 'md5', 'enrichment_beds', 'enrichment_check',
                    'collapse_bnd_mates', 'nanomonsv', 'savana',
                    'small_variant_union', 'copy_number_fit',
                    'event_merge_complete_rows', 'junctions_by_orientation',
                    'support_from_merged_records', 'case_report', 'multiome_outside_classifiers',
                    'multiome_second_alignment_signatures',
                    'duplication_facts']
    def problems = []
    def nFiles = 0
    def nSums = 0
    def absent = params.panels.keySet().findAll { name -> !panelIsHere(name) }
    absent.each { name ->
        log.info "Panel ${name}: its folder is not on this machine (${params.panels[name].folder}); a sample of it would stop the run."
    }
    params.panels.findAll { name, _entry -> !(name in absent) }.each { name, entry ->
        (entry.variant_source_files ?: [:]).each { source, path ->
            if( !file(path.toString()).exists() )
                problems << "panel ${name}, variant_source_files, ${source}: file not found: ${path}"
        }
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
        // A panel with one release of its target BED has nothing to tell
        // apart, and names no enrichment_check.
        def restricted = (entry.enrichment_beds ?: [:]).values().any { bed -> bed.mode == 'restricted' }
        if( entry.enrichment_check || restricted ) {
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

/*
 * The table of the normals' alignments to GRCh38 (params.normals_hg38), checked
 * against params.normals_hg38_md5, or the placeholder where the run names none:
 * nothing is compared with normals then, and the report says so.
 */
def normalsTable() {
    if( !params.normals_hg38 ) return file("${projectDir}/assets/NO_FILE", checkIfExists: true)
    def table = file(params.normals_hg38, checkIfExists: true)
    if( params.normals_hg38_md5 && md5Prefix(table) != params.normals_hg38_md5.toString() )
        error "The table of the normals is not the one of this version: MD5 ${md5Prefix(table)}, declared ${params.normals_hg38_md5}: ${params.normals_hg38}"
    return table
}

/*
 * How the normals were basecalled (params.normals_basecalling), checked in the same way, or the placeholder.
 */
def basecallingOfNormals() {
    if( !params.normals_basecalling ) return file("${projectDir}/assets/NO_FILE", checkIfExists: true)
    def table = file(params.normals_basecalling, checkIfExists: true)
    if( params.normals_basecalling_md5 && md5Prefix(table) != params.normals_basecalling_md5.toString() )
        error "The basecalling of the normals is not the table of this version: MD5 ${md5Prefix(table)}, declared ${params.normals_basecalling_md5}: ${params.normals_basecalling}"
    return table
}

/*
 * A table that lies outside the repository, checked in the same way, or a placeholder where the run names none.
 */
def checkedTable(path, declared, String what) {
    if( !path ) return file("${projectDir}/assets/NO_FILE", checkIfExists: true)
    def table = file(path, checkIfExists: true)
    if( declared && md5Prefix(table) != declared.toString() )
        error "${what} is not the one of this version: MD5 ${md5Prefix(table)}, declared ${declared}: ${path}"
    return table
}

/*
 * A folder of files that lies outside the repository, checked file by file against its MD5SUMS.txt,
 * and that against the first characters of its own MD5, where the parameters give them.
 */
def checkedFolder(path, declared, String what) {
    def folder = file(path, checkIfExists: true, type: 'dir')
    def sums = file("${path}/MD5SUMS.txt", checkIfExists: true)
    if( declared && md5Prefix(sums) != declared.toString() )
        error "${what} are not those of this version: MD5 ${md5Prefix(sums)}, declared ${declared}: ${path}"
    sums.readLines().findAll { line -> line.trim() }.each { line ->
        def (sum, name) = line.trim().split(/\s+/, 2)
        if( !sum.startsWith(md5Prefix(file("${folder}/${name}", checkIfExists: true))) )
            error "${what}: ${name} is not the file MD5SUMS.txt was written for"
    }
    return folder
}

/*
 * The folder of the lists of what the normals carry (params.normal_lists).
 */
def normalLists() {
    return checkedFolder(params.normal_lists, params.normal_lists_md5, 'The lists of the normals')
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
