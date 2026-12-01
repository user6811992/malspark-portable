# Roadmap

Portable, Windows-friendly Malspark fork. Status as of 2026-11-29.

## Done

- Private fork of Root0ne/Malspark (MIT) + release v0.1.0-portable.
- Relaxed Python upper bound (`>=3.13`, was `<3.14`) for 3.13/3.15.
- Per-file scan: `malspark scan <path>` auto-hashes; `analyze` accepts optional hash with `--sample`.
- Windows portability: optional `resource` module, SIGKILL fallback, msvcrt libc in `ctype_locale`.
- Accepted Windows FLOSS binary hash; FLOSS installed and verified (v3.1.1).
- gguf-radar installed and verified on Windows (v0.1.4); clean on tested models.
- Collaborator invited (AiGoesBurr, push).
- Automations: daily upstream sync, weekly intel watch (Malspark blog + gguf-radar + releases).
- Docs: PORTABLE.md, .env.portable.example, portable CI workflow.
- Machine RAT scan: clean.

## Complementary tools (to integrate / watch)

- **ProtectAI/modelscan** (Apache-2.0, 802★) — ML model security scanner for
  serialization attacks (pickle, PyTorch, etc.). Complements our GGUF focus:
  covers non-GGUF model formats. Candidate intake scanner alongside gguf-radar.
  Feasibility: high (pip-installable, Python 3.9+). License compatible (Apache-2.0).
- **oss-slu/mithridatium** (MIT) — research framework for detecting backdoors and
  data poisoning in pretrained models (MMBD, FreeEagle, etc.). Conceptually
  relevant for model-integrity checks beyond file-level trojans; heavier
  (needs PyTorch + training). Feasibility: medium (research-grade, not a
  drop-in scanner). License compatible (MIT).
- **Root0ne/gguf-radar** (see ROADMAP high-value) — primary GGUF trojan scanner.

## GitHub intel findings (2026-11-30)

### High value
- **ggml-org/llama.cpp** — Our runtime. Security advisories: malicious GGUF buffer
  overflow via vocab (GHSA-8wwf-w4qm-gpqr), RPC server RCE (CVE-2026-137567).
  Windows Defender false positives on binaries. → Add to intel watch. Our
  gguf-radar scan should also flag llama.cpp version compat.
- **rohitg00/rea** — "Reverse engineer anything with agents." This IS our
  reverse-engineering MCP tool. agentmemory (evidence-first OS for agents) and
  agentbrain also relevant. → Study agent orchestration for Malspark's
  multi-agent analysis pipeline.
- **opensetlabs/openset-llm** — Patches for ik_llama.cpp, PTQ1 quantization,
  kernel optimizations. → Monitor for performance patches to speed up 9B+
  model scanning.

### Medium value
- **volcengine (ByteDance)** — ArkClaw malware detection, AI security. verl had
  deserialization vuln (CVE-2025-50461). → Watch for new detection techniques.
- **clearml** — Had CVE-2024-24590 (pickle deserialization RCE). → Use as test
  case for modelscan gate validation.
- **erkamyaman/safe-anything** — Rust vulnerability scanner (XSS, SQLi, secrets,
  CVEs, AI agent setups). → Study rule patterns for static analysis.
- **google-gemini/gemini-cli-security** — LLM-based security analysis extension.
  → Watch for new techniques.

### Low / not relevant
- netflix, seldonio, feast-dev, quixiai, flyteorg, copilotkit, mvanhorn — not
  directly relevant to malware analysis or model security.

## Done (recent)

- **gguf_intake_gate.py** — pre-analysis GGUF trojan scanner wrapper (exit 0=CLEAN, 1=blocked, 2=error). Tested on Windows.
- **modelscan_intake_gate.py** — pre-analysis scanner for non-GGUF model files (pickle, PyTorch, etc.) via ProtectAI modelscan.
- **CLI integration** — `analyze`/`scan` auto-run gguf-radar on .gguf and modelscan on other model formats before analysis; `--skip-gguf-check` to bypass.
- **data_paths.py** — sys._MEIPASS-aware data file resolution for PyInstaller bundles.
- **PyInstaller onedir bundle** — working (mock scan runs on portable exe).
- **PyInstaller one-file exe** — working (info + mock scan + STIX output). get_project_root fixed for sys._MEIPASS.
- **build_portable.py** — reproducible build script (onedir + onefile, --clean flag).
- **batch_scan.py** — batch directory scanner with auto-quarantine and JSON report. Tested: found 1 SUSPICIOUS (LFM3-Omni-2B-Q8_0.gguf, chat template logic bomb).
- **batch_scan.py HTML report** — added --html flag for HTML summary report.
- **malspark-portable.spec** — PyInstaller spec file for reproducible one-file builds.
- **test_intake_gates.py** — intake gate test script (compiles + runs gates on clean files). All pass.
- **test_modelscan_pickle.py** — validates modelscan detects pickle deserialization attacks (CVE-2024-24590 ClearML RCE). Malicious pickle blocked, clean passes.
- **data_paths.py** — sys._MEIPASS-aware data resolution (6 paths updated).
- **ci_model_scan.py** — simulate CI model-scan pipeline locally (gguf-radar + modelscan). Tested: 22 scanned, 1 flagged (LFM3-Omni).
- **model_diff.py** — compare two GGUF files for tampering (template, metadata, structure). Tested: detects different architectures/templates.
- **preview CLI command** — sandboxed model preview via `malspark preview <file>`. Runs in restricted subprocess.
- **sandboxed_preview.py** — run a model in a restricted subprocess and observe behavior. Tested: runs llama-cli in temp-only env, captures stdout/stderr/timing.
- **hf_provenance.py** — HuggingFace model trust scorer (downloads, license, author, age, uncensored tags). Tested: meta-llama 100/100, Mir2k 45/100.
- **hf_download_safe.py** — provenance-gated model downloader (checks score before downloading). Tested: dry-run on meta-llama.
- **hf-check CLI** — `malspark hf-check <model_id>` for provenance scoring.
- **hf-download CLI** — `malspark hf-download <model_id>` for provenance-gated download.
- **hf_download_safe.py** — provenance-gated model downloader (checks score before downloading). Tested: dry-run on meta-llama (100/100, passed).
- **web_ui.py** — Streamlit web UI for non-technical users (single file scan, batch scan, model diff).
- **make_portable_bundle.py** — one-click zip bundle (exe + data + launcher .bat/.sh + README). Tested: 140MB bundle created.
- **model-scan.yml** — GitHub Actions CI workflow scanning model files on PR (gguf-radar + modelscan).

## High value / next

1. **PyInstaller bundle** — single-file Windows exe with Python + deps + tool paths baked in.
2. **gguf-radar integration** — call it from Malspark's triage (or a `malspark gguf-scan` subcommand) so trojan detection is automatic.
3. **Model intake gate** — block analysis when gguf-radar reports MALICIOUS/SUSPICIOUS.
4. **Known-malicious test fixture** — validate detection in CI using gguf-radar's test corpus (not real malware).
5. **PyInstaller + embedded FLOSS/gguf-radar** — fully offline portable package.
6. **README rewrite** — fork-specific front page while keeping upstream content reachable.
7. **CONTRIBUTING.md** for the fork (dev setup, PR flow, portability rules).
8. **Release automation** — build + attach portable zip to GitHub releases.
9. **Linux/macOS verification** — run the portable flow on those platforms.
10. **trojan repair tooling** — `gguf-radar sanitize` wrapper + verification.

## Watching (automated)

- Root0ne/Malspark upstream: daily sync (features, heuristics, additions).
- Malspark blog, gguf-radar, Malspark releases: weekly intel check.

## Known limitations

- Dynamic sandbox (CAPE/Triage) needs a real backend or cloud creds; mock by default.
- Static analysis (ghidra) degrades without a running MCP server.
- 9B+ models are slow on CPU-only machines; use GPU offload (`-ngl`) when available.
- Python 3.15 not fully validated (baseline is 3.13).
