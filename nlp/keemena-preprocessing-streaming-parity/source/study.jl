# KeemenaPreprocessing.jl v0.1.2 study: Unicode cleaning profiles, multi-level and subword tokenisation,
# two-pass streaming parity with in-RAM preprocessing, JLD2 round trip, upstream tests and determinism.
# Subcommands: prepare, unicode, subword, streaming, tests, aggregate. Outputs go to ./outputs;
# upstream outputs are read from ./inputs. Figures come from render.py.
# The corpus is SYNTHETIC (generated here with seed 42); no external data is downloaded at run time.
using KeemenaPreprocessing, KeemenaSubwords, JLD2, Random, SHA, Printf, Unicode, Pkg

const OUT = "outputs"
mkpath(OUT)
const SEED = 42
const NDOCS = 500
const SEP = "\n<<<KEEMENA-DOC>>>\n"
const CHUNKS = [256, 1024]

function locate(name)
    isfile(joinpath(OUT, name)) && return joinpath(OUT, name)
    if isdir("inputs")
        for (root, _d, files) in walkdir("inputs")
            name in files && return joinpath(root, name)
        end
    end
    error("Missing input " * name)
end

# ---------------------------------------------------------------- tiny JSON writer (flat/nested Dicts, vectors)
js(x::AbstractString) = "\"" * replace(x, "\\" => "\\\\", "\"" => "\\\"", "\n" => "\\n", "\t" => "\\t") * "\""
js(x::Symbol) = js(string(x))
js(x::Bool) = x ? "true" : "false"
js(x::Integer) = string(x)
js(x::AbstractFloat) = isfinite(x) ? @sprintf("%.10g", x) : "null"
js(::Nothing) = "null"
js(x::AbstractVector) = "[" * join(js.(x), ", ") * "]"
js(x::AbstractDict) = "{" * join([js(string(k)) * ": " * js(v) for (k, v) in sort(collect(x); by = p -> string(p[1]))], ", ") * "}"
writejson(name, d) = open(io -> println(io, js(d)), joinpath(OUT, name), "w")
function writecsv(name, header, rows)
    open(joinpath(OUT, name), "w") do io
        println(io, join(header, ","))
        for r in rows
            println(io, join([x isa AbstractFloat ? @sprintf("%.10g", x) : string(x) for x in r], ","))
        end
    end
end
sha(x::AbstractString) = bytes2hex(sha256(x))
sha(v::AbstractVector{<:Integer}) = bytes2hex(sha256(reinterpret(UInt8, Vector{Int64}(v))))
stage(s) = writejson("stage-$s.json", Dict("stage" => s, "status" => "ok"))

# ---------------------------------------------------------------- synthetic multilingual corpus
const WORDS = Dict(
    "pt" => ["ação", "coração", "pão", "água", "você", "família", "época", "científico", "dados", "rio", "floresta", "amazônia", "pesquisa", "análise", "São", "Paulo", "Niterói", "maçã", "avó", "chuva"],
    "en" => ["data", "workflow", "token", "river", "forest", "science", "model", "the", "of", "and", "language", "corpus", "stream", "offset", "London", "Alice", "reproducible", "naïve", "café", "résumé"],
    "de" => ["Straße", "Größe", "über", "Mädchen", "schön", "Wissenschaft", "Daten", "und", "der", "Fluss", "Wald", "Berlin", "Übung", "Bäcker", "Käse", "groß", "Brücke", "Fußball", "Öl", "Tür"],
    "fr" => ["été", "élève", "français", "garçon", "naïf", "cœur", "forêt", "rivière", "données", "Paris", "très", "où", "déjà", "Noël", "hôpital", "fenêtre", "château", "île", "être", "voilà"],
    "es" => ["niño", "señor", "año", "canción", "corazón", "información", "Madrid", "árbol", "más", "también", "aquí", "lluvia", "ciudad", "jamón", "pequeño", "mañana", "pingüino", "río", "selva", "ciencia"])
const LANGS = sort(collect(keys(WORDS)))
const CONTROLS = ['\u0007', '\u0001', '\u200b', '\u200d', '\u00ad']

function make_sentence(rng, counts)
    lang = rand(rng, LANGS)
    n = rand(rng, 6:16)
    toks = String[]
    for i in 1:n
        r = rand(rng)
        if r < 0.03
            push!(toks, "https://example" * string(rand(rng, 1:99)) * ".org/p/" * string(rand(rng, 100:999))); counts["urls"] += 1
        elseif r < 0.05
            push!(toks, "user" * string(rand(rng, 1:999)) * "@mail" * string(rand(rng, 1:9)) * ".com.br"); counts["emails"] += 1
        elseif r < 0.10
            push!(toks, string(rand(rng, 0:99999))); counts["numbers"] += 1
        elseif r < 0.12
            w = rand(rng, WORDS[lang]); k = rand(rng, 1:length(w))
            cs = collect(w); insert!(cs, k, rand(rng, CONTROLS)); push!(toks, String(cs)); counts["controls"] += 1
        else
            push!(toks, rand(rng, WORDS[lang]))
        end
    end
    toks[1] = uppercasefirst(toks[1])
    counts["sentences"] += 1
    return join(toks, " ") * rand(rng, [".", ".", ".", "!", "?"])
end

function make_corpus()
    rng = MersenneTwister(SEED)
    counts = Dict("urls" => 0, "emails" => 0, "numbers" => 0, "controls" => 0, "sentences" => 0, "paragraphs" => 0)
    docs = String[]
    for d in 1:NDOCS
        paras = String[]
        for p in 1:rand(rng, 2:4)
            push!(paras, join([make_sentence(rng, counts) for _ in 1:rand(rng, 2:5)], " "))
            counts["paragraphs"] += 1
        end
        push!(docs, join(paras, "\n\n"))
    end
    return docs, counts
end

# v0.1.2 stats() every in-memory string as a path first and long documents raise ENAMETOOLONG, so each
# document is written to its own file under /tmp and the pipeline receives the ordered file list.
function read_corpus()
    docs = String.(split(read(locate("corpus.txt"), String), SEP))
    dir = mkpath(joinpath(tempdir(), "keemena-docs-" * string(getpid())))
    paths = [joinpath(dir, @sprintf("doc_%04d.txt", i)) for i in eachindex(docs)]
    for (p, d) in zip(paths, docs)
        write(p, d)
    end
    return paths
end

# ---------------------------------------------------------------- helpers on bundles
const ALL_LEVELS = (:byte_offsets, :character_offsets, :word_offsets, :sentence_offsets, :paragraph_offsets, :document_offsets)

function offset_checks(bund, lvl)
    c = get_corpus(bund, lvl)
    n = length(c.token_ids)
    res = Dict{String,Any}()
    for f in ALL_LEVELS
        v = getfield(c, f)
        v === nothing && continue
        ok = !isempty(v) && v[1] == 1 && v[end] == n + 1 && issorted(v)
        res[string(f)] = Dict("n_boundaries" => length(v), "first" => isempty(v) ? 0 : v[1], "last" => isempty(v) ? 0 : v[end],
                              "n_tokens_plus_1" => n + 1, "non_decreasing" => issorted(v), "ok" => ok)
    end
    return res
end

function vocab_token_counts(bund, lvl)
    v = get_vocabulary(bund, lvl)
    ids = get_token_ids(bund, lvl)
    freq = zeros(Int, length(v.id_to_token_strings))
    for i in ids
        freq[i] += 1
    end
    return v, freq
end

function count_tokens(bund, lvl, pred)
    v, freq = vocab_token_counts(bund, lvl)
    s = 0
    for (i, t) in enumerate(v.id_to_token_strings)
        pred(t) && (s += freq[i])
    end
    return s
end

level_of(bund) = haskey(bund.levels, :word) ? :word : first(sort(collect(keys(bund.levels))))

function bundle_fingerprint(bund)
    d = Dict{String,Any}()
    for (lvl, lb) in bund.levels
        c = lb.corpus
        d["$(lvl)_ids"] = sha(c.token_ids)
        for f in ALL_LEVELS
            v = getfield(c, f)
            v === nothing || (d["$(lvl)_$(f)"] = sha(v))
        end
        d["$(lvl)_vocab"] = sha(join(lb.vocabulary.id_to_token_strings, "\u0000"))
    end
    return d
end

full_offsets(; kw...) = PreprocessConfiguration(; record_word_offsets = true, record_sentence_offsets = true, record_paragraph_offsets = true,
    record_document_offsets = true, kw...)

# ---------------------------------------------------------------- activities
function prepare()
    docs, counts = make_corpus()
    text = join(docs, SEP)
    write(joinpath(OUT, "corpus.txt"), text)
    deps = Pkg.dependencies()
    vers = Dict(info.name => string(info.version) for (_u, info) in deps if info.name in ("KeemenaPreprocessing", "KeemenaSubwords", "JLD2", "StatsBase", "CodecZlib", "Glob"))
    nwords = sum(length(split(d)) for d in docs)
    writejson("corpus_manifest.json", Dict("synthetic" => true, "seed" => SEED, "n_documents" => length(docs),
        "n_whitespace_tokens" => nwords, "n_bytes" => sizeof(text), "n_chars" => length(text),
        "sha256" => sha(text), "injected" => counts, "languages" => LANGS,
        "julia_version" => string(VERSION), "packages" => vers))
    println("corpus: ", length(docs), " docs, ", nwords, " whitespace tokens, sha256 ", sha(text))
    stage("prepare")
end

nseg(b, lvl, f) = (v = getfield(get_corpus(b, lvl), f); v === nothing ? 0 : length(v) - 1)

function unicode_branch()
    docs = read_corpus()
    t0 = time()
    cfg_def = full_offsets(tokenizer_name = :unicode, replace_numbers = true)
    bdef = preprocess_corpus(docs, cfg_def)
    t_def = time() - t0
    t2 = time()
    bpkg = preprocess_corpus(docs, full_offsets(tokenizer_name = :unicode))
    t_pkg = time() - t2
    cfg_con = full_offsets(tokenizer_name = :unicode, lowercase = false, strip_accents = false,
        remove_punctuation = false, replace_urls = false, replace_emails = false, replace_numbers = false)
    t1 = time()
    bcon = preprocess_corpus(docs, cfg_con)
    t_con = time() - t1
    rows = Any[]
    prof = Dict{String,Any}()
    for (name, b, dt) in (("default_with_numbers", bdef, t_def), ("package_default", bpkg, t_pkg), ("conservative", bcon, t_con))
        lvl = level_of(b)
        v, _ = vocab_token_counts(b, lvl)
        n = length(get_token_ids(b, lvl))
        st = Dict(
            "level" => string(lvl), "n_tokens" => n, "vocab_size" => length(v.id_to_token_strings), "seconds" => dt,
            # with remove_punctuation=true (package default) the sentinels <URL>/<EMAIL>/<NUM> lose their brackets
            "n_url_sentinel" => count_tokens(b, lvl, t -> t in ("<URL>", "url")), "n_email_sentinel" => count_tokens(b, lvl, t -> t in ("<EMAIL>", "email")),
            "n_number_sentinel" => count_tokens(b, lvl, t -> t in ("<NUM>", "num")),
            "n_glued_sentinel_tokens" => count_tokens(b, lvl, t -> !(t in ("url", "email", "num")) && occursin(r"^(url|email|num)[a-z]", t)),
            "n_uppercase_tokens" => count_tokens(b, lvl, t -> any(isuppercase, t)),
            "n_digit_tokens" => count_tokens(b, lvl, t -> any(isdigit, t) && !startswith(t, "<")),
            "n_accented_tokens" => count_tokens(b, lvl, t -> any(c -> !isascii(c) && isletter(c), t)),
            "n_control_glyph_tokens" => count_tokens(b, lvl, t -> any(c -> c in CONTROLS || iscntrl(c), t)),
            "offsets" => offset_checks(b, lvl),
            "offsets_all_levels" => Dict(string(l) => offset_checks(b, l) for l in keys(b.levels)), "levels" => sort(string.(collect(keys(b.levels)))), "alignments" => sort([string(k[1]) * "->" * string(k[2]) for k in keys(b.alignments)]))
        prof[name] = st
        push!(rows, (name, n, length(v.id_to_token_strings), st["n_url_sentinel"], st["n_email_sentinel"], st["n_number_sentinel"],
                     st["n_glued_sentinel_tokens"], nseg(b, lvl, :sentence_offsets), nseg(b, lvl, :paragraph_offsets), st["n_uppercase_tokens"], st["n_digit_tokens"], st["n_accented_tokens"], st["n_control_glyph_tokens"]))
    end
    writecsv("cleaning_profiles.csv", ["profile", "n_tokens", "vocab_size", "url_sentinels", "email_sentinels", "number_sentinels",
        "glued_sentinel_tokens", "sentences_detected", "paragraphs_detected", "uppercase_tokens", "digit_tokens", "accented_tokens", "control_glyph_tokens"], rows)
    # Offset sample (first sentences of document 1) from the conservative bundle, whose sentence boundaries survive.
    lvl = level_of(bcon)
    c = get_corpus(bcon, lvl)
    align = Dict{String,Any}()
    for (k, cm) in bdef.alignments
        a = cm.alignment
        align[string(k[1]) * "->" * string(k[2])] = Dict("length" => length(a), "non_decreasing" => issorted(a),
            "min" => isempty(a) ? 0 : minimum(a), "max" => isempty(a) ? 0 : maximum(a))
    end
    v = get_vocabulary(bcon, lvl)
    nsample = c.sentence_offsets === nothing ? 40 : min(c.sentence_offsets[min(4, end)] - 1, 60)
    open(joinpath(OUT, "alignment_sample.csv"), "w") do io
        println(io, "word_index,token,sentence_index,paragraph_index")
        for w in 1:nsample
            s = c.sentence_offsets === nothing ? 0 : searchsortedlast(c.sentence_offsets, w)
            p = c.paragraph_offsets === nothing ? 0 : searchsortedlast(c.paragraph_offsets, w)
            tok = replace(v.id_to_token_strings[c.token_ids[w]], "," => "<comma>", "\"" => "")
            println(io, w, ",", tok, ",", s, ",", p)
        end
    end
    # JLD2 round trip
    path = joinpath(OUT, "bundle_unicode.jld2")
    save_preprocess_bundle(bdef, path)
    back = load_preprocess_bundle(path)
    mism = 0
    for (l, lb) in bdef.levels
        lb2 = back.levels[l]
        mism += sum(lb.corpus.token_ids .!= lb2.corpus.token_ids) + abs(length(lb.corpus.token_ids) - length(lb2.corpus.token_ids))
        for f in ALL_LEVELS
            a, b = getfield(lb.corpus, f), getfield(lb2.corpus, f)
            mism += (a == b) ? 0 : 1
        end
        mism += lb.vocabulary.id_to_token_strings == lb2.vocabulary.id_to_token_strings ? 0 : 1
        mism += lb.vocabulary.token_frequencies == lb2.vocabulary.token_frequencies ? 0 : 1
    end
    writejson("unicode_bundle_metrics.json", Dict("profiles" => prof, "alignments" => align,
        "jld2" => Dict("path" => "bundle_unicode.jld2", "bytes" => filesize(path), "sha256" => bytes2hex(open(sha256, path)),
                       "roundtrip_mismatches" => mism), "fingerprint" => bundle_fingerprint(bdef)))
    stage("unicode")
end

function subword_branch()
    docs = read_corpus()
    rows = Any[]
    res = Dict{String,Any}()
    for tk in (:whitespace, :char, :unicode)
        t0 = time()
        b = try
            preprocess_corpus(docs, PreprocessConfiguration(tokenizer_name = tk))
        catch e
            msg = first(sprint(showerror, e), 300)
            res[string(tk)] = Dict("error" => msg, "n_tokens" => 0, "vocab_size" => 0, "seconds" => time() - t0)
            push!(rows, (string(tk), "error", 0, 0, 0, time() - t0))
            println("tokenizer ", tk, " failed: ", msg)
            continue
        end
        dt = time() - t0
        lvl = level_of(b)
        v, _ = vocab_token_counts(b, lvl)
        n = length(get_token_ids(b, lvl))
        unk = get(v.special_tokens, :unk, -1)
        nunk = count(==(unk), get_token_ids(b, lvl))
        res[string(tk)] = Dict("level" => string(lvl), "n_tokens" => n, "vocab_size" => length(v.id_to_token_strings),
            "n_unk" => nunk, "seconds" => dt, "offsets" => offset_checks(b, lvl))
        push!(rows, (string(tk), string(lvl), n, length(v.id_to_token_strings), nunk, dt))
    end
    for mode in (:tokenizer_native, :bundle_reindexed)
        t0 = time()
        cfg = PreprocessConfiguration(cleaning_profile = :subword_cooperative,
            subword = SubwordOptions(source = :core_bpe_en, mode = mode))
        b = preprocess_corpus(docs, cfg)
        dt = time() - t0
        ids = get_token_ids(b, :subword)
        v = get_vocabulary(b, :subword)
        offs = get_subword_offsets(b)
        tt = get_subword_token_type_ids(b)
        # v0.1.2 returns one entry per document (vector of (start, stop) pairs / type ids)
        n_off = offs === nothing ? 0 : sum(x -> x === nothing ? 0 : length(x), offs)
        n_tt = tt === nothing ? 0 : sum(x -> x === nothing ? 0 : length(x), tt)
        offs_ok = offs !== nothing && length(offs) == length(docs) && all(x -> x !== nothing, offs) && n_off == length(ids)
        tt_ok = tt !== nothing && length(tt) == length(docs) && all(x -> x !== nothing, tt) && n_tt == length(ids)
        unk = get(v.special_tokens, :unk, -1)
        nunk = count(==(unk), ids)
        name = "core_bpe_en_" * string(mode)
        res[name] = Dict("level" => "subword", "n_tokens" => length(ids), "vocab_size" => length(v.id_to_token_strings),
            "n_unk" => nunk, "seconds" => dt, "offsets_len" => n_off, "offsets_docs" => offs === nothing ? 0 : length(offs),
            "offsets_valid" => offs_ok, "token_type_ids_len" => n_tt, "token_type_ids_valid" => tt_ok,
            "document_offsets" => offset_checks(b, :subword))
        push!(rows, (name, "subword", length(ids), length(v.id_to_token_strings), nunk, dt))
    end
    writecsv("tokenisation_comparison.csv", ["tokenizer", "level", "n_tokens", "vocab_size", "n_unk", "seconds"], rows)
    writejson("multilevel_subword_metrics.json", res)
    stage("subword")
end

function streaming_branch()
    docs = read_corpus()
    cfg = PreprocessConfiguration(tokenizer_name = :unicode)
    GC.gc()
    t0 = time()
    ram = preprocess_corpus(docs, cfg)
    t_ram = time() - t0
    lvl = level_of(ram)
    ids_ram = get_token_ids(ram, lvl)
    voc_ram = get_vocabulary(ram, lvl).id_to_token_strings
    rows = Any[("in_ram", "all", length(ids_ram), length(voc_ram), 0, 0, 1, t_ram, length(ids_ram))]
    res = Dict{String,Any}("in_ram" => Dict("n_tokens" => length(ids_ram), "vocab_size" => length(voc_ram), "seconds" => t_ram,
                                            "ids_sha256" => sha(ids_ram)))
    for ct in CHUNKS
        nch = 0; maxchunk = 0
        for b in preprocess_corpus_streaming(docs; cfg = cfg, chunk_tokens = ct)
            nch += 1; maxchunk = max(maxchunk, length(get_token_ids(b, level_of(b))))
        end
        t1 = time()
        st = preprocess_corpus_streaming_full(docs; cfg = cfg, chunk_tokens = ct)
        dt = time() - t1
        ids = get_token_ids(st, lvl)
        voc = get_vocabulary(st, lvl).id_to_token_strings
        n = min(length(ids), length(ids_ram))
        mism = count(i -> ids[i] != ids_ram[i], 1:n) + abs(length(ids) - length(ids_ram))
        vmism = voc == voc_ram ? 0 : (count(i -> voc[i] != voc_ram[i], 1:min(length(voc), length(voc_ram))) + abs(length(voc) - length(voc_ram)))
        doc_ok = get_corpus(st, lvl).document_offsets == get_corpus(ram, lvl).document_offsets
        res["chunk_$ct"] = Dict("chunk_tokens" => ct, "n_chunks" => nch, "max_chunk_tokens" => maxchunk, "n_tokens" => length(ids),
            "vocab_size" => length(voc), "token_mismatches" => mism, "vocab_mismatches" => vmism, "document_offsets_equal" => doc_ok,
            "seconds" => dt, "ids_sha256" => sha(ids), "offsets" => offset_checks(st, lvl))
        push!(rows, ("streaming", ct, length(ids), length(voc), mism, vmism, nch, dt, maxchunk))
    end
    writecsv("streaming_parity.csv", ["mode", "chunk_tokens", "n_tokens", "vocab_size", "token_mismatches", "vocab_mismatches", "n_chunks", "seconds", "max_chunk_tokens"], rows)
    writejson("streaming_parity_metrics.json", res)
    stage("streaming")
end

function pipeline_fingerprint(docs)
    b = preprocess_corpus(docs, full_offsets(tokenizer_name = :unicode, replace_numbers = true))
    return bundle_fingerprint(b)
end

function tests_branch()
    docs = read_corpus()
    f1 = pipeline_fingerprint(docs)
    f2 = pipeline_fingerprint(docs)
    diff = count(k -> get(f2, k, "") != f1[k], collect(keys(f1))) + abs(length(f1) - length(f2))
    # upstream test suite shipped with the registered v0.1.2 package (identical to tag v0.1.2), copied to a writable dir
    testdir = joinpath(mktempdir(), "test")
    cp(joinpath(pkgdir(KeemenaPreprocessing), "test"), testdir)
    chmod(testdir, 0o755; recursive = true)
    t0 = time()
    proc = run(pipeline(ignorestatus(Cmd(`julia --startup-file=no --color=no runtests.jl`; dir = testdir)),
                        stdout = joinpath(OUT, "upstream-tests.log"), stderr = joinpath(OUT, "upstream-tests.log"), append = true))
    dt = time() - t0
    log = read(joinpath(OUT, "upstream-tests.log"), String)
    m = collect(eachmatch(r"Test Summary:[^\n]*\n([^\n]*)", log))
    writejson("tests_and_determinism.json", Dict("upstream_tests_exit_code" => proc.exitcode, "upstream_tests_seconds" => dt,
        "upstream_test_summary_lines" => [strip(x.match) for x in m],
        "determinism" => Dict("fingerprint_run1" => f1, "fingerprint_run2" => f2, "diff_count" => diff)))
    println("tests exit ", proc.exitcode, " determinism diff ", diff)
    stage("tests")
end

getj(d, ks...) = (x = d; for k in ks; x = x[k]; end; x)

function aggregate()
    # tiny JSON reader via JLD2-free approach: re-run nothing, parse with Base.Meta? use a minimal parser
    U = parsejson(read(locate("unicode_bundle_metrics.json"), String))
    S = parsejson(read(locate("multilevel_subword_metrics.json"), String))
    P = parsejson(read(locate("streaming_parity_metrics.json"), String))
    T = parsejson(read(locate("tests_and_determinism.json"), String))
    M = parsejson(read(locate("corpus_manifest.json"), String))
    off_ok = all(o["ok"] for prof in values(U["profiles"]) for lv in values(prof["offsets_all_levels"]) for o in values(lv))
    off_ok &= all(o["ok"] for k in ("whitespace", "char", "unicode") if haskey(S[k], "offsets") for o in values(S[k]["offsets"]))
    off_ok &= all(o["ok"] for k in keys(P) if startswith(k, "chunk_") for o in values(P[k]["offsets"]))
    d, c = U["profiles"]["default_with_numbers"], U["profiles"]["conservative"]
    sent_def = d["n_url_sentinel"] + d["n_email_sentinel"] + d["n_number_sentinel"]
    inj = M["injected"]
    c2 = d["n_url_sentinel"] > 0 && d["n_email_sentinel"] > 0 && d["n_number_sentinel"] > 0 && d["n_uppercase_tokens"] == 0 && d["n_control_glyph_tokens"] == 0 && d["n_digit_tokens"] == 0 &&
         c["n_uppercase_tokens"] > 0 && c["n_digit_tokens"] > 0
    c3 = all(P[k]["token_mismatches"] == 0 && P[k]["vocab_mismatches"] == 0 && P[k]["n_tokens"] == P["in_ram"]["n_tokens"] for k in keys(P) if startswith(k, "chunk_"))
    c4 = U["jld2"]["roundtrip_mismatches"] == 0
    sw = [S["core_bpe_en_tokenizer_native"], S["core_bpe_en_bundle_reindexed"]]
    c5 = all(x["n_tokens"] > 0 && x["offsets_valid"] && x["token_type_ids_valid"] for x in sw)
    c6 = T["upstream_tests_exit_code"] == 0 && T["determinism"]["diff_count"] == 0
    crit = [
        ("C1", "offset boundary invariants (first==1, last==n+1, non-decreasing) for every recorded level", off_ok, "all levels checked"),
        ("C2", "default cleaning with number replacement yields URL, email and number sentinels and strips case/control; conservative keeps case and digits", c2,
         "default+numbers: URL $(d["n_url_sentinel"])/$(inj["urls"]) injected, email $(d["n_email_sentinel"])/$(inj["emails"]), number $(d["n_number_sentinel"]), glued $(d["n_glued_sentinel_tokens"]); package default: URL $(U["profiles"]["package_default"]["n_url_sentinel"]), email $(U["profiles"]["package_default"]["n_email_sentinel"]); default uppercase=$(d["n_uppercase_tokens"]), default control=$(d["n_control_glyph_tokens"]); conservative uppercase=$(c["n_uppercase_tokens"]), digits=$(c["n_digit_tokens"])"),
        ("C3", "streaming (chunk 256/1024) equals in-RAM token ids and vocabulary", c3,
         join(["chunk $(P[k]["chunk_tokens"]): token mismatches $(P[k]["token_mismatches"]), vocab mismatches $(P[k]["vocab_mismatches"])" for k in sort([k for k in keys(P) if startswith(k, "chunk_")])], "; ")),
        ("C4", "JLD2 save/load round trip has zero differences", c4, "mismatches=$(U["jld2"]["roundtrip_mismatches"])"),
        ("C5", "subword tokenizer_native and bundle_reindexed produce non-empty streams with offsets and token type ids", c5,
         "native tokens=$(sw[1]["n_tokens"]), reindexed tokens=$(sw[2]["n_tokens"])"),
        ("C6", "upstream tests exit 0 and two pipeline runs give identical fingerprints", c6,
         "tests exit=$(T["upstream_tests_exit_code"]), fingerprint diff=$(T["determinism"]["diff_count"])"),
        ("C7", "1 slot vs 2 slots speedup >= 1.25x", nothing, "not measured: only the 1-slot reference run was executed")]
    open(joinpath(OUT, "summary_metrics.csv"), "w") do io
        println(io, "criterion,description,status,observed")
        for (id, desc, ok, obs) in crit
            st = ok === nothing ? "not_measured" : (ok ? "pass" : "fail")
            println(io, id, ",\"", desc, "\",", st, ",\"", replace(obs, "\"" => "'"), "\"")
        end
    end
    writejson("validation_report.json", Dict("synthetic_corpus" => true, "corpus_sha256" => M["sha256"],
        "criteria" => [Dict("id" => id, "description" => desc, "status" => ok === nothing ? "not_measured" : (ok ? "pass" : "fail"), "observed" => obs) for (id, desc, ok, obs) in crit]))
    for (id, _d, ok, obs) in crit
        println(id, " ", ok === nothing ? "not_measured" : (ok ? "PASS" : "FAIL"), " ", obs)
    end
    stage("aggregate")
end

# ---------------------------------------------------------------- minimal JSON parser for our own files
function parsejson(s::AbstractString)
    pos = Ref(1)
    ws() = while pos[] <= ncodeunits(s) && s[pos[]] in (' ', '\n', '\t', '\r'); pos[] = nextind(s, pos[]); end
    function val()
        ws(); ch = s[pos[]]
        if ch == '{'
            pos[] += 1; d = Dict{String,Any}(); ws()
            s[pos[]] == '}' && (pos[] += 1; return d)
            while true
                ws(); k = val(); ws(); pos[] += 1  # ':'
                d[k] = val(); ws()
                c = s[pos[]]; pos[] += 1
                c == '}' && return d
            end
        elseif ch == '['
            pos[] += 1; a = Any[]; ws()
            s[pos[]] == ']' && (pos[] += 1; return a)
            while true
                push!(a, val()); ws()
                c = s[pos[]]; pos[] += 1
                c == ']' && return a
            end
        elseif ch == '"'
            pos[] += 1; io = IOBuffer()
            while s[pos[]] != '"'
                c = s[pos[]]
                if c == '\\'
                    pos[] += 1; e = s[pos[]]
                    write(io, e == 'n' ? '\n' : e == 't' ? '\t' : e)
                else
                    write(io, c)
                end
                pos[] = nextind(s, pos[])
            end
            pos[] += 1; return String(take!(io))
        elseif startswith(SubString(s, pos[]), "true"); pos[] += 4; return true
        elseif startswith(SubString(s, pos[]), "false"); pos[] += 5; return false
        elseif startswith(SubString(s, pos[]), "null"); pos[] += 4; return nothing
        else
            st = pos[]
            while pos[] <= ncodeunits(s) && (s[pos[]] in "+-.eE" || isdigit(s[pos[]])); pos[] += 1; end
            t = s[st:pos[]-1]
            return occursin(r"[.eE]", t) ? parse(Float64, t) : parse(Int, t)
        end
    end
    return val()
end

cmd = isempty(ARGS) ? "" : ARGS[1]
cmd == "prepare" ? prepare() :
cmd == "unicode" ? unicode_branch() :
cmd == "subword" ? subword_branch() :
cmd == "streaming" ? streaming_branch() :
cmd == "tests" ? tests_branch() :
cmd == "aggregate" ? aggregate() : error("unknown subcommand: " * cmd)
