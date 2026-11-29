# Security notes

- Never run commands a model suggests; poisoned chat templates can emit malicious
  commands with high success rates across engines.
- Scan GGUF files with gguf-radar before loading them.
- The trojanized models identified by Malspark (Mir2k repos) are disabled on
  Hugging Face; do not seek them out.
- Test suspicious files in an isolated VM/sandbox; keep the test machine
  off the production network.
- If a RAT executes: kill the process, remove persistence (Run keys, tasks,
  startup), delete dropped files, rotate credentials, scan with EDR.
