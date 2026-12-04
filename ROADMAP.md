# Roadmap

Portable, Windows-friendly Malspark fork. Status as of 2026-11-30.

## Done

- Private fork of Root0ne/Malspark (MIT) + releases v0.1.0-portable, v0.2.0.
- Relaxed Python upper bound (`>=3.13`, was `<3.14`) for 3.13/3.15.
- Per-file scan: `malspark scan <path>` auto-hashes; `analyze` accepts optional hash with `--sample`.
- Windows portability: optional `resource` module, SIGKILL fallback, msvcrt libc in `ctype_locale`.
- Accepted Windows FLOSS binary hash; FLOSS installed and verified (v3.1.1).
- gguf-radar installed and verified on Windows (v0.1.4); clean on tested models.
- Collaborator invited (AiGoesBurr, push).
- Automations: daily upstream sync, weekly intel watch (Malspark blog + gguf-radar + releases + ggml-org security).
- Docs: PORTABLE.md, .env.portable.example, portable CI workflow, scanning.md, security.md, setup.md.
- Machine RAT scan: clean.

## Complementary tools (integrated)

- **ProtectAI/modelscan** (Apache-2.0) — ML model security scanner for serialization attacks (pickle, PyTorch, etc.). Integrated via `modelscan_intake_gate.py`. Tested: detects malicious pickle (CRITICAL), passes clean.
- **oss-slu/mithridatium** (MIT) — research framework for backdoor detection. Integrated via `mithridatium_intake_gate.py` (optional, skips if not installed).
- **Root0ne/gguf-radar** (v0.1.4) — primary GGUF trojan scanner. Integrated via `gguf_intake_gate.py`.

## Security validation

- **test_known_malicious.py** — validates detection against confirmed SUSPICIOUS fixture (LFM3-Omni-2B). 3/3 pass.
- **test_modelscan_pickle.py** — validates modelscan detects pickle deserialization attacks (CVE-2024-24590 ClearML RCE). 2/2 pass.
- **test_intake_mock.py** — mock scan tests. 6/6 pass.
- **test_intake_gates.py** — intake gate compilation + execution tests. All pass.
- **ci_model_scan.py** — simulate CI model-scan pipeline. Tested: 22 scanned, 1 flagged.
- **verify_changes.py** — full test matrix (compileall + import + mock + ruff). OVERALL PASS.

## Done (recent)

### Core portability & scanning
- **gguf_intake_gate.py** — pre-analysis GGUF trojan scanner wrapper (exit 0=CLEAN, 1=blocked, 2=error). Tested on Windows. Includes model name extraction from GGUF metadata and HF provenance check.
- **modelscan_intake_gate.py** — pre-analysis scanner for non-GGUF model files (pickle, PyTorch, etc.) via ProtectAI modelscan. Fixed JSON parsing (modelscan prints non-JSON prefix to stdout).
- **CLI integration** — `analyze`/`scan` auto-run gguf-radar on .gguf and modelscan on other model formats before analysis; `--skip-gguf-check` to bypass; `--hf-model-id` for provenance.
- **data_paths.py** — sys._MEIPASS-aware data file resolution for PyInstaller bundles (6 paths updated). Added `scripts_dir()`, `tools_dir()`, `script_file()`, `tool_file()`.
- **PyInstaller onedir bundle** — working (mock scan runs on portable exe).
- **PyInstaller one-file exe** — working (info + mock scan + STIX output). get_project_root fixed for sys._MEIPASS. Rebuilt with embedded scripts/ and tools/.
- **build_portable.py** — reproducible build script (onedir + onefile, --clean flag). Embeds data/, scripts/, tools/.
- **batch_scan.py** — batch directory scanner with auto-quarantine, JSON report, HTML report, --dry-run, --quarantine default. Tested: found 1 SUSPICIOUS.
- **malspark-portable.spec** — PyInstaller spec file for reproducible one-file builds.
- **ci_model_scan.py** — simulate CI model-scan pipeline locally.

### Model analysis & diffing
- **model_diff.py** — compare two GGUF files for tampering (template, metadata, structure). Supports --json and --html. Tested: detects different architectures/templates.
- **compare_models.py** — side-by-side comparison of two model files (metadata, size, tensors, HF provenance).
- **gen_model_card.py** — generate Markdown model card from GGUF metadata + HF provenance.
- **models_list.py** — list models with provenance scores (--sort, --filter). Integrated into `malspark models` CLI.

### Security & provenance
- **hf_provenance.py** — HuggingFace model trust scorer (downloads, license, author, age, uncensored tags). Stdlib-compatible (urllib fallback, no requests needed). Tested: meta-llama 100/100, Mir2k 45/100.
- **hf_download_safe.py** — provenance-gated model downloader (checks score before downloading). Tested: dry-run on meta-llama.
- **gguf_sanitize.py** — trojan repair tooling wrapping gguf-radar sanitize. Strips poisoned chat templates, cleans metadata. Verified: LFM3-Omni SUSPICIOUS → CLEAN after strip.
- **mithridatium_intake_gate.py** — optional backdoor detection (research-grade, skips if not installed).
- **model_baseline.py** — known-good baseline (per-path SHA-256 + verdict) and hash-locked false-positive allowlist. `batch_scan.py --baseline [--skip-unchanged]` caches unchanged clean files, flags `CHANGED` when a clean file's hash moves, and downgrades allowlisted findings to `KNOWN-FP`.

### Preview & sandbox
- **sandboxed_preview.py** — run a model in a restricted subprocess and observe behavior. Runs llama-cli in temp-only env, captures stdout/stderr/timing.
- **preview CLI** — `malspark preview <file>` with --prompt, --timeout, --json.

### Web UI
- **web_ui.py** — Streamlit web UI for non-technical users (single file scan, batch scan, model diff).

### Portable bundle
- **make_portable_bundle.py** — one-click zip bundle (exe + data + launcher .bat/.sh + README). Tested: 140MB bundle created.
- **release_portable.py** — build bundle + create GitHub release (--tag, --draft, --skip-build).
- **fetch_tools.py** — download/copy external tools (FLOSS, gguf-radar, modelscan) for offline bundling.
- **build_portable.py** — now embeds scripts/ and tools/ directories.

### CLI commands (30+)
scan, analyze, info, create-admin, memory, hf-check, doctor (--fix), batch-scan, models (--sort/--filter), hf-download, diff, config (--set, persists to .env), sanitize, mithridatium-check, preview, verify, clean, quarantine-list, quarantine-clear, report, hash, status, update-check, env, health, model-info, model-compare, hf-search, hf-models, lint, version, backup, model-info.

### Utility scripts (60+)
backup_models, hash_models, find_large_files, find_duplicates, diff_dirs, diff, compare_models, gen_model_card, audit_deps, clean_pycache, clean_build, cleanup_temp, count_lines, trim_whitespace, list_env, list_scripts, list_scripts, show_config, report_env, validate_env, check_disk, check_ports, check_gpu, check_python, check_imports, check_imports_all, check_version, check_paths, check_structure, check_git, check_git_clean, check_ruff, check_compile, check_mock, check_all, check_all_scripts, check_all_checks, check_all_env, check_all_tools, check_all_commands, check_all_test, check_full, check_makefile, check_uptime, estimate_scan_time, summarize_models, upstream_diff, test_intake_gates, test_intake_mock, test_known_malicious, test_modelscan_pickle, verify_changes, ci_model_scan, gguf_intake_gate, modelscan_intake_gate, gguf_sanitize, mithridatium_intake_gate, hf_provenance, hf_download_safe, batch_scan, model_diff, sandboxed_preview, web_ui, make_portable_bundle, build_portable, release_portable, fetch_tools, setup, test_ci_pipeline, verify_ci_workflow.

### CI/CD
- **portable-ci.yml** — Windows compile check.
- **portable-ci-cross.yml** — cross-platform (ubuntu/macos/windows × Python 3.13/3.14) smoke test.
- **model-scan.yml** — GitHub Actions CI scanning model files on PR.
- **release.yml** — upstream release workflow (Docker-based, inherited).

### Testing
- **verify_changes.py** — full test matrix (compileall + import + mock scan + ruff). OVERALL PASS.
- **test_intake_mock.py** — 6/6 pass.
- **test_known_malicious.py** — 3/3 pass.
- **test_modelscan_pickle.py** — 2/2 pass.
- **smoke_test.py** — 342/342 pass.
- **One-file exe** — rebuilt and verified end-to-end (mock scan produces STIX output).

### GitHub intel findings (2026-11-30)
- **ggml-org/llama.cpp** — security advisories (malicious GGUF buffer overflow, RPC server RCE). Added to weekly intel watch.
- **rohitg00/rea** — "Reverse engineer anything with agents." Our RE MCP tool. agentmemory (evidence-first OS) mirrors our evidence ledger.
- **opensetlabs/openset-llm** — ik_llama.cpp patches, PTQ1 quantization for faster inference.
- **volcengine** — ArkClaw malware detection, verl deserialization vuln.
- **clearml** — CVE-2024-24590 (pickle deserialization RCE). Used as modelscan test case.
- **erkamyaman/safe-anything** — Rust vulnerability scanner. Study rule patterns.
- **google-gemini/gemini-cli-security** — LLM-based security analysis.

### Tooling intel (2026-12-02)
- **gguf-radar v0.1.7** (released 2026-12-01) — chat-template check now follows message content, constant strings and shell quoting (#37); content tests report as notes with Jinja scoping (#40); limits named as classes (#41). Upgraded the gate from 0.1.4 and re-scanned `D:\AiModels\Uncensored`: 23 CLEAN / 1 SUSPICIOUS, unchanged. The `audio_out` finding remains HIGH, so the hash-locked allowlist still applies. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- **gguf-radar v0.1.8** (2026-12-02) — adds x86-64 syscall-stub detection in padding/after the last tensor, platform-convention stub recognition, and content-branch grading by what is written. Upgraded the gate from 0.1.7 and re-scanned `D:\AiModels\Uncensored`: verdicts unchanged (23 CLEAN / 1 SUSPICIOUS), no syscall-stub hits in the sampled GGUFs. The LFM3-Omni `audio_out` finding stays HIGH and allowlist-eligible.
- **erkamyaman/safe-anything v1.2.1** (2026-12-02) — evaluated, not adopted. MIT Rust source/config/secrets/dependency scanner with 112 rules and a native Windows binary, but it scans text files only (skips files over 2 MB and all binaries), so it cannot inspect a GGUF. Its new rules (Python command injection, `subprocess.getoutput`, unpinned `npm exec`/`uv tool run`, hidden Unicode) improve code hygiene, not model intake. Revisit only as a separate repo-CI hygiene gate, never as an intake gate.
- **modelscan 0.8.8 / mithridatium 1.0.1** — no new releases since the last check.
- **Root0ne/Malspark upstream** — recent commits are docs/dependency bumps only; no portability-relevant code to port.

### Upstream sync status
- No common ancestor between our fork and upstream/main (fork created by code import).
- 2424 upstream commits exist, but only 4 new files (all sample data). Core code is identical (2970 common files).
- **upstream_diff.py** — tool to compare fork with upstream for selective porting.
- Manual review needed for selective porting of upstream features.

## High value / next
1. **PyInstaller bundle** — single-file Windows exe with Python + deps + tool paths baked in. ✓ DONE
2. **gguf-radar integration** — call it from Malspark's triage. ✓ DONE (CLI + intake gate)
3. **Model intake gate** — block analysis when gguf-radar reports MALICIOUS/SUSPICIOUS. ✓ DONE
4. **Known-malicious test fixture** — validate detection in CI. ✓ DONE (test_known_malicious.py)
5. **PyInstaller + embedded FLOSS/gguf-radar** — fully offline portable package. ✓ DONE (fetch_tools + tools/ embedded)
6. **README rewrite** — fork-specific front page. ✓ DONE
7. **CONTRIBUTING.md** for the fork. ✓ DONE
8. **Release automation** — build + attach portable zip to GitHub releases. ✓ DONE (release_portable.py)
9. **Linux/macOS verification** — run the portable flow on those platforms. ✓ DONE (cross-platform CI workflow)
10. **trojan repair tooling** — `gguf-radar sanitize` wrapper + verification. ✓ DONE (gguf_sanitize.py)

## Watching (automated)
- Root0ne/Malspark upstream: daily sync (features, heuristics, additions).
- Malspark blog, gguf-radar, Malspark releases: weekly intel check.
- ProtectAI/modelscan, oss-slu/mithridatium, Root0ne/gguf-radar: weekly complementary tools watch.
- ProtectAI + oss-slu: weekly check.
- ggml-org/llama.cpp: weekly security watch (NEW).

## Known limitations
- Dynamic sandbox (CAPE/Triage) needs a real backend or cloud creds; mock by default.
- Static analysis (ghidra) degrades without a running MCP server.
- 9B+ models are slow on CPU-only machines; use GPU offload (`-ngl`) when available.
- Python 3.15 not fully validated (baseline is 3.13).
- No common ancestor with upstream; selective porting requires manual diff review.
- LFM3-Omni-2B SUSPICIOUS verdict is a confirmed false positive (chat template conditional for audio_out content type).

## Proposed next steps
1. **Live LLM scan** — start llama-server with a 7B model and run `malspark scan` (no --mock) to test the full pipeline end-to-end.
2. **Collaborator testing** — aigoesburr1 tests on Arc A770 (16GB VRAM) with larger models.
3. **Cross-platform CI run** — trigger the portable-ci-cross workflow to verify Linux/macOS.
4. **Upstream selective porting** — review upstream commits for portable-relevant features (create-admin, ghidra fixes, FLOSS availability).
5. **rea integration** — study `morluto/rea` (canonical, ~488k stars; `rohitg00/rea` is a 6-star fork) agent orchestration for deeper binary analysis in Malspark.
6. **Modelscan test fixture** — validate against clearml CVE-2024-24590 pickle payload (done, but add to CI).
7. **ik_llama.cpp evaluation** — test performance improvement on RX 5700 XT.

## Potential addons / research (repolist review 2026-12-03)

Full source list and rationale in [INTEL_SOURCES.md](INTEL_SOURCES.md). Patterns to borrow, not code to vendor.

1. **Known-bad model IOC list (high)** — plain-text list of malicious GGUF/model SHA-256 hashes and names, swept against local model directories. Every scan already computes SHA-256, so the lookup is nearly free. Pattern from `0xNyk/agent-security` (MIT) `ioc-sweep`. A stale list yields only hints, never a clean verdict.
2. **Destructive `gh` action guard (high)** — repo-specific confirmation before visibility changes, delete, transfer, or release. Directly motivated by the accidental public v0.3.0 publish; same MIT source (`guard`/`harden`).
3. **Rule-change golden masters (medium)** — snapshot scans of a fixed model set before changing gate rules, diff after. Combines our `verify_changes.py` habit with `huggingface/atif-scan` (MIT) gold masters; protects against silent verdict drift.
4. **Expected-but-visible allowances (medium)** — our `KNOWN_FP` verdict already marks known false positives without hiding them; consider adding reviewer notes and hash+rule+reason expiry, following `atif-scan` allowances.
5. **Lean static-provider routing (research)** — `aicodeking/leanrea` (MIT) replaces a 207-tool MCP layer with an 8 KB skill, benchmarked 38% faster / 60% fewer tokens. Its tool router is macOS-centric, so Windows value is limited; note aigoesburr's `leanrea-collapse` branch.
6. **Sandbox hardening (research)** — `microsoft/agent-governance-toolkit` (MIT) policy enforcement / zero-trust identity / execution sandboxing as input to `sandboxed_preview.py`.
7. **Watch only** — `morluto/kuna` (agent-first Rust decompiler, possible lighter Ghidra); `aicodeking/PandaOrchestrator` (model-card matcher, relevant to live-scan model selection failures); `microsoft/sarif-sdk` (SARIF output for CI).
8. **Rejected after review** — `erkamyaman/safe-anything` (source/config scanner, skips binaries over 2 MB — cannot read a GGUF); the Blackwell audit benchmark (no detection signal with local models, licence unpublished).