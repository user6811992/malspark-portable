# Third-party notices

This fork wraps external security tools. Those tools are **not** redistributed in
this repository or in the portable bundle; scripts in `scripts/` invoke an
installed copy and discover it through `*_PATH` environment variables or `PATH`.
Their licences are recorded here for attribution.

| Tool | Upstream | Licence | Tested version | Used by |
| --- | --- | --- | --- | --- |
| Malspark | [Root0ne/Malspark](https://github.com/Root0ne/Malspark) | MIT | upstream `main` (2026-11-15) | fork origin, core analysis pipeline |
| gguf-radar | [Root0ne/gguf-radar](https://github.com/Root0ne/gguf-radar) | MIT, Copyright (c) 2026 @Root0ne | 0.1.8 (previously 0.1.4/0.1.7) | `gguf_intake_gate.py`, `batch_scan.py` |
| modelscan | [ProtectAI/modelscan](https://github.com/protectai/modelscan) | Apache-2.0, Copyright 2023 Protect AI | 0.8.8 | `modelscan_intake_gate.py`, `batch_scan.py` |
| mithridatium | [oss-slu/mithridatium](https://github.com/oss-slu/mithridatium) | MIT-style permissive | 1.0.1 | `mithridatium_intake_gate.py` (optional) |

gguf-radar 0.1.7 (released 2026-12-01) changed the chat-template check: content
tests are now reported as notes with Jinja scoping, and shell quoting is
followed. Version 0.1.8 (2026-12-02) added x86-64 syscall-stub detection in
padding and after the last tensor, plus content-branch grading by what is
written. Re-scanned `D:\AiModels\Uncensored` with 0.1.8: verdicts unchanged
(23 CLEAN / 1 SUSPICIOUS) and no syscall-stub findings in the sampled GGUFs.
The LFM3-Omni-2B `audio_out` finding is still reported at HIGH, so the
hash-locked allowlist in `model_baseline.py` still applies.

Licence texts live in the upstream repositories. Nothing here changes the
licence terms of those projects; this fork remains MIT, see [LICENSE](LICENSE).
