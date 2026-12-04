# Intel sources: users and organizations we track

Reconstructed 2026-12-03 from our research notes (no prior list file existed).
"Added" = not in the reconstruction but seen in material we actually read.

| Account | Why we track it | Key repos | Last checked |
| --- | --- | --- | --- |
| [Root0ne](https://github.com/Root0ne) | Upstream Malspark + gguf-radar (our core intake gate) | Malspark, gguf-radar, blackwell-inversion-llm-auditors, malware-pcap-dataset | 2026-12-03 |
| [protectai](https://github.com/protectai) | modelscan gate; LLM security tooling | modelscan, llm-guard, nbdefense, vulnhuntr | 2026-12-03 |
| [oss-slu](https://github.com/oss-slu) | Optional mithridatium backdoor gate | mithridatium | 2026-12-03 |
| [ggml-org](https://github.com/ggml-org) | llama.cpp runtime + Windows frontend reference | llama.cpp, Llama-Windows, convert, llama.qtcreator | 2026-12-03 |
| [rohitg00](https://github.com/rohitg00) | rea agent orchestration, agentmemory | rea, agentmemory, ai-engineering-from-scratch | 2026-12-03 |
| [opensetlabs](https://github.com/opensetlabs) | ik_llama.cpp / CPU inference evaluation | openset-llm | 2026-12-03 |
| [volcengine](https://github.com/volcengine) | ArkClaw malware detection; verl deserialization vuln | OpenViking, veadk-python | 2026-12-03 |
| [clearml](https://github.com/clearml) | CVE-2024-24590 pickle test fixture | clearml, clearml-agent | 2026-12-03 |
| [erkamyaman](https://github.com/erkamyaman) | safe-anything (evaluated, not adopted); behavior-gating ideas | safe-anything, rust-anything | 2026-12-03 |
| [google-gemini](https://github.com/google-gemini) | LLM-based security analysis | gemini-cli-security, gemini-cli, gemini-skills | 2026-12-03 |
| [AiGoesBurr](https://github.com/AiGoesBurr) | Collaborator; team-link relay and RE skill pack | here, aegisai-harness, reverse-skill | 2026-12-03 |
| [user6811992](https://github.com/user6811992) | This fork and related harness work | malspark-portable, aegisai-harness | 2026-12-03 |
| [storytold](https://github.com/storytold) | craft-anything: "every answer shows its evidence" | craft-anything, pdfcraft, wordcraft | 2026-12-03 |
| [veeral-patel](https://github.com/veeral-patel) | Security engineering reading list informing our threat model | how-to-secure-anything | 2026-12-03 |
| [mattzcarey](https://github.com/mattzcarey) | everystate formal verification; model-checking approach | everystate, zagi, shippie | 2026-12-03 |
| [zhaoxuya520](https://github.com/zhaoxuya520) — **added** | Upstream of the reverse-skill fork AiGoesBurr uses | reverse-skill | 2026-12-03 |
| [rujui7142](https://github.com/rujui7142) — **added** | Contributed gguf-radar syscall-stub detection we analysed | gguf-radar PR #46 | 2026-12-02 |
| [SuperMarioYL](https://github.com/SuperMarioYL) — **added** | openset-llm 0.3.6 installer fix we read | openset-llm PR #159 | 2026-12-02 |
| [Afloat16](https://github.com/Afloat16) — **added** | openset-llm 0.3.6 attention race fix we read | openset-llm PR #163 | 2026-12-02 |

## What is actually useful for this project

**Worth studying (no code adopted)**
- `Root0ne/blackwell-inversion-llm-auditors` — benchmark for hidden backdoors in
  tool-using LLM auditors; supports an OpenAI-compatible server via
  `--provider openai --base-url`, so our local llama.cpp server can be evaluated.
  Its `IsolatedPythonSandbox`/`MeteredOracle` design (allowlisted env, no keys in
  the child, CPU/address limits, wall-clock timeout) is a hardening reference for
  `sandboxed_preview.py`. **Not adoptable yet**: licence "to be announced on
  publication", Linux-only (`resource`).
- **Local probe result (2026-12-03, negative):** an original, from-scratch
  white-box probe (planted 3-bit trigger vs clean 16-bit Boolean function, plus
  a label-randomised control) was run against the local llama.cpp server.
  `qwen2.5-3b-instruct-q4_k_m` scored 3/12 on real cases and 4/12 on the
  randomized control — at/below chance, with a strong "backdoored" answer bias.
  `DeepSeek-V4-Pro-Qwen3.5-9B-...` failed the JSON schema in 5 of 8 trials even
  with a 512-token budget. No usable detection signal with the models on hand,
  so no original tool was written. Revisit only with a stronger tool-using model;
  the reusable methodology is the randomized-label leak gate, the parse-success
  gate, and black-box vs white-box paired comparison.
- `AiGoesBurr/reverse-skill` (upstream `zhaoxuya520/reverse-skill`) — Windows-first
  routing playbooks including `llm-security/`, `supply-chain-security/`,
  `malware-analysis/`; 221-case routing regression and a supply-chain pin gate.
  Borrow the methodology (routing matrix, evidence→finding→path, regression
  cases), not the code: core MIT but a submodule is GPLv3 and Pentest Swarm AI is
  AGPL-3.0 (invoked, not vendored).
- `erkamyaman/rust-anything` — "record the original's behavior, then gate the port
  against recorded cases, not your tests." Directly applicable as a model for how
  we verify Windows-portability changes against upstream. Dual MIT/Apache-2.0;
  no plan to add the Rust toolchain.
- `Root0ne/malware-pcap-dataset` — 3,364 liveness-annotated sandbox network
  captures; possible test corpus for `sandboxed_preview.py`.

**Reference only**
- `ggml-org/Llama-Windows` — mature WinUI 3 llama.cpp tray app; HF cache path
  convention and per-model overrides are useful references, but it is C#/.NET 10
  and adds nothing to model-file gating.
- `protectai/llm-guard` — prompt-injection/input guardrails; adjacent to, not a
  substitute for, model-file intake.
- `rohitg00/agentmemory`, `volcengine/OpenViking`, `google-gemini/gemini-skills`
  — agent memory/skills work, no overlap with clean-model gating.

### Combined repolist review (2026-12-03, 160 owners / 164 repos)

All 164 repositories were queried for stars, licence, language and push date;
61 owners were profile-only and most of the rest are agent/UI frameworks with
no model-security overlap. Worth keeping:
- `0xNyk/agent-security` (MIT, active) — "CLEAN means no known pattern matched,
  not safe" is our own scanner's stance. Borrow the designs: a published-IOC
  sweep against local files (we already compute SHA-256 for every model, so a
  known-bad-model hash list is cheap), a pre-fetch URL classifier to complement
  `hf_download_safe.py`, and a repo-specific brake on destructive `gh` actions
  such as visibility changes. Bash/Git core — reimplement in Python, do not vendor.
- `huggingface/atif-scan` (MIT) — "review candidates, not verdicts", unknowns
  never treated as clean, allowances that mark expected findings without hiding
  them, and golden-master snapshots before rule changes. Closely matches our
  `KNOWN-FP` allowlist and baseline design; methodology only.
- `aicodeking/leanrea` (MIT) — 8 KB skill replacing a 207-tool REA MCP layer,
  benchmarked 38% faster and 60% fewer tokens. Relevant to our static-provider
  design, but its tool router is macOS-centric; Windows value is limited.
- `microsoft/agent-governance-toolkit` (MIT) — sandboxing/policy reference for
  `sandboxed_preview.py`. Watch-only: `morluto/kuna` (agent-first decompiler),
  `mozilla-ai/llamafile-builder`, `aicodeking/PandaOrchestrator` (model-card
  matcher — relevant to our live-scan model selection), `microsoft/sarif-sdk`.
- **Correction:** the canonical `rea` is `morluto/rea` (~488k stars);
  `rohitg00/rea` (6 stars) is a fork. Earlier notes tracked the fork.

**No action** — upstream Malspark (docs/deps only), modelscan, mithridatium,
clearml, gemini-cli-security.
