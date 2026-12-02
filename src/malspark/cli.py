"""Typer CLI - thin wrapper over MalsparkApp.

The CLI only parses arguments and delegates to the application layer.
It does not mutate global settings or know about internal architecture.
"""

import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import typer

from malspark.analysis.run_summary import NOT_APPLICABLE_SENTENCE
from malspark.app import MalsparkApp
from malspark.core.config import Settings
from malspark.core.data_paths import scripts_dir
from malspark.core.logger import logger
from malspark.core.plugins import id_refusal, install_allow_list, load_allowed, shipped_ids
from malspark.memory.long_term_memory import MemoryStore

app = typer.Typer(
    name="malspark",
    help="Multi-Agent Malware Analysis Pipeline powered by LangGraph.",
    no_args_is_help=True,
)


def _settings() -> Settings:
    """The command line's settings, read after the plugins their allow-list names are loaded.

    As the worker does: the list is read, its plugins loaded, and the settings
    read again, so a plugin's own block is read with its model.
    """
    allowed = Settings().plugins.allowed
    install_allow_list(allowed)
    load_allowed(allowed)
    return Settings()


def _gguf_radar_path() -> str | None:
    env = os.environ.get("GGUF_RADAR_PATH")
    if env and Path(env).is_file():
        return env
    return shutil.which("gguf-radar")


def _modelscan_path() -> str | None:
    env = os.environ.get("MODELSCAN_PATH")
    if env and Path(env).is_file():
        return env
    return shutil.which("modelscan")


def _find_script(name: str, env_var: str) -> Path | None:
    """Locate a script by name, checking bundled scripts dir first."""
    env = os.environ.get(env_var)
    if env and Path(env).is_file():
        return Path(env)
    bundled = scripts_dir() / name
    if bundled.is_file():
        return bundled
    local = Path("scripts") / name
    if local.is_file():
        return local
    # Legacy hardcoded fallback (source checkout)
    legacy = Path(__file__).resolve().parent.parent.parent / "scripts" / name
    if legacy.is_file():
        return legacy
    return None


def _run_script(script: Path, args: list[str], **kwargs) -> int:
    """Run a script, handling PyInstaller bundle mode."""
    import sys as _sys

    meipass = getattr(_sys, "_MEIPASS", None)
    if meipass:
        # In bundle mode, import and call main() directly
        import importlib.util

        spec = importlib.util.spec_from_file_location(script.stem, str(script))
        if spec is None or spec.loader is None:
            return 1
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if hasattr(mod, "main"):
            # Temporarily set sys.argv for argparse
            old_argv = _sys.argv
            _sys.argv = [str(script)] + args
            try:
                return mod.main()
            finally:
                _sys.argv = old_argv
        return 1
    else:
        # Dev mode: use subprocess
        import subprocess as _sp

        cmd = [_sys.executable, str(script)] + args
        result = _sp.run(cmd, **kwargs)
        return result.returncode


_MODEL_EXTENSIONS = {".gguf"}
_MODELSCAN_EXTENSIONS = {
    ".pkl", ".pickle", ".pt", ".pth", ".h5", ".keras",
    ".joblib", ".onnx", ".safetensors", ".bin",
}


def _modelscan_precheck(sample_path: str) -> bool:
    """Run modelscan on a non-GGUF model file. Returns True if safe to proceed."""
    p = Path(sample_path)
    if p.suffix.lower() not in _MODELSCAN_EXTENSIONS:
        return True
    scanner = _modelscan_path()
    if scanner is None:
        logger.warning("modelscan not found; skipping model scan.")
        return True
    try:
        result = subprocess.run(
            [scanner, "-p", str(p), "--reporting-format", "json"],
            capture_output=True,
            text=True,
            timeout=300,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning(f"modelscan failed: {exc}; skipping check.")
        return True
    output = (result.stdout or "") + (result.stderr or "")
    try:
        data = json.loads(result.stdout or "{}")
        issues = data.get("issues", [])
        total = data.get("summary", {}).get("total_issues", len(issues))
        if total and total > 0:
            typer.echo(f"\n[BLOCKED] modelscan found {total} issue(s): {p.name}", err=True)
            typer.echo(output, err=True)
            return False
        if issues:
            typer.echo(f"\n[BLOCKED] modelscan found issues: {p.name}", err=True)
            typer.echo(output, err=True)
            return False
    except json.JSONDecodeError:
        pass
    typer.echo(f"[CLEAN] modelscan: {p.name}")
    return True


def _gguf_precheck(sample_path: str) -> bool:
    """Run gguf-radar on a .gguf file. Returns True if safe to proceed."""
    p = Path(sample_path)
    if p.suffix.lower() != ".gguf":
        return True
    radar = _gguf_radar_path()
    if radar is None:
        logger.warning("gguf-radar not found; skipping GGUF trojan check.")
        return True
    try:
        result = subprocess.run(
            [radar, "scan", str(p)],
            capture_output=True,
            text=True,
            timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning(f"gguf-radar failed: {exc}; skipping check.")
        return True
    output = (result.stdout or "") + (result.stderr or "")
    verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
    if not verdicts:
        logger.warning("gguf-radar: no verdict parsed; proceeding.")
        return True
    if "MALICIOUS" in [v.upper() for v in verdicts]:
        typer.echo(f"\n[BLOCKED] gguf-radar reports MALICIOUS: {p.name}", err=True)
        typer.echo(output, err=True)
        return False
    if "SUSPICIOUS" in [v.upper() for v in verdicts]:
        typer.echo(f"\n[WARNING] gguf-radar reports SUSPICIOUS: {p.name}", err=True)
        typer.echo(output, err=True)
        if not typer.confirm("Proceed anyway?", default=False):
            return False
    else:
        typer.echo(f"[CLEAN] gguf-radar: {p.name}")
    return True


@app.command()
def analyze(
    file_hash: str | None = typer.Argument(
        None,
        help="Sample identifier (hash). Omit when passing --sample to scan a file directly.",
    ),
    file_name: str | None = typer.Option(
        None, "--name", "-n", help="Optional human-readable filename."
    ),
    sample_path: str | None = typer.Option(
        None, "--sample", "-s", help="Path to the malware sample file for sandbox submission."
    ),
    provider: str | None = typer.Option(
        None,
        "--provider",
        "-p",
        help="A registered LLM provider's name (default: the configured one).",
    ),
    max_iterations: int | None = typer.Option(
        None,
        "--max-iterations",
        "-i",
        min=1,
        help="Maximum negotiation rounds (default: the configured number).",
    ),
    mock: bool = typer.Option(
        False, "--mock", "-m", help="Run in mock mode without real LLM calls."
    ),
    output: str | None = typer.Option(
        None, "--output", "-o", help="Path to write STIX JSON output file."
    ),
    report: str | None = typer.Option(
        None,
        "--report",
        "-r",
        help="Path to write the Markdown analysis report (e.g. report.md).",
    ),
    ignore_earlier_runs: bool = typer.Option(
        False,
        "--ignore-earlier-runs",
        help="Start without an earlier run's memory of this sample: no earlier-run block "
        "in any prompt. Nothing stored is read; the run still stores its own case on completion.",
    ),
    skip_gguf_check: bool = typer.Option(
        False,
        "--skip-gguf-check",
        help="Skip the gguf-radar trojan check on .gguf samples.",
    ),
    hf_model_id: str | None = typer.Option(
        None,
        "--hf-model-id",
        help="HuggingFace model ID for provenance check before analysis.",
    ),
) -> None:
    """Run the full malware analysis pipeline on a sample."""

    # Build config at construction time — no post-init mutation
    # Per-file scan: when no hash is given, hash the supplied sample file and
    # use its basename, so a single file can be analysed without pre-staging.
    if file_hash is None:
        if not sample_path:
            raise typer.BadParameter("provide a sample hash or pass --sample <path>")
        sample_file = Path(sample_path)
        if not sample_file.is_file():
            raise typer.BadParameter(f"sample not found: {sample_path}")
        file_hash = hashlib.sha256(sample_file.read_bytes()).hexdigest()
        if file_name is None:
            file_name = sample_file.name

    # GGUF trojan check before analysis.
    if sample_path and not skip_gguf_check:
        if not _gguf_precheck(sample_path):
            raise typer.Exit(code=1)

    # Non-GGUF model scan (ProtectAI modelscan).
    if sample_path and not skip_gguf_check:
        if not _modelscan_precheck(sample_path):
            raise typer.Exit(code=1)

    # HuggingFace provenance check.
    if hf_model_id:
        typer.echo(f"Checking HuggingFace provenance for {hf_model_id}...")
        import subprocess as _sp

        script = _find_script("hf_provenance.py", "HF_PROVENANCE_SCRIPT")
        if script is not None and script.is_file():
            try:
                result = _sp.run(
                    [sys.executable, str(script), hf_model_id, "--json"],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                data = json.loads(result.stdout or "{}")
                score = data.get("score", 0)
                risk = data.get("risk", "UNKNOWN")
                typer.echo(f"  Provenance score: {score}/100 ({risk} risk)")
                if score < 40:
                    typer.echo(f"\n[BLOCKED] Provenance score {score} < 40 (HIGH risk).", err=True)
                    raise typer.Exit(code=1)
                elif score < 60:
                    typer.echo(f"\n[WARNING] Low provenance score ({score}). Proceed with caution.")
                    if not typer.confirm("Proceed anyway?", default=False):
                        raise typer.Exit(code=1)
            except (json.JSONDecodeError, OSError, _sp.TimeoutExpired) as exc:
                typer.echo(f"Provenance check failed: {exc}; skipping.", err=True)
        else:
            typer.echo("hf_provenance.py not found; skipping provenance check.")

    config = _settings()
    if provider is not None and not mock:
        # Only an option the operator gave replaces the configured value; a
        # default of the command's own would silently overwrite their settings.
        # The same judgement a save and a job make: a shipped id, or an
        # installed plugin these settings' allow-list names.
        refused = id_refusal("llm", provider, config.plugins.allowed)
        if refused:
            known = ", ".join(shipped_ids("llm"))
            raise typer.BadParameter(f"provider must be one of {known}; {refused}")
        config.llm.provider = cast(Any, provider)
    if max_iterations is not None:
        config.negotiation.max_iterations = max_iterations

    # Create and run. The ``finally`` covers the whole of it — a completed
    # run, a failed one and an interrupted one alike — because what the run
    # staged is live malware and there is no worker behind this to take it
    # away: the tool servers it opened and the directory they staged in belong
    # to this run and end with it (``MalsparkApp.aclose``). Everything below the
    # block only reads ``result``.
    malspark_app: MalsparkApp | None = None
    try:
        malspark_app = MalsparkApp(
            config=config, mock=mock, ignore_earlier_runs=ignore_earlier_runs
        )
        result = malspark_app.run(file_hash=file_hash, file_name=file_name, sample_path=sample_path)
        # The run completed: the case its judge built may now teach the next.
        malspark_app.remember_the_run()
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        raise typer.Exit(code=1) from None
    finally:
        _release(malspark_app)

    # Core verdict
    decision = result.get("final_decision", "Unknown")
    iterations = result.get("iteration_count", 0)
    consensus = result.get("is_consensus", False)

    typer.echo(f"\n--- VERDICT: {decision} ---")
    typer.echo(f"Negotiation rounds: {iterations}")
    typer.echo(
        NOT_APPLICABLE_SENTENCE
        if result.get("consensus_applicable") is False
        else f"Consensus reached: {consensus}"
    )

    # RunSummary — inline Markdown preview (first section only)
    run_summary_dict = result.get("run_summary")
    if run_summary_dict:
        _print_run_summary_inline(run_summary_dict)

    # Write full Markdown report to disk
    if report:
        _write_markdown_report(result, report)

    # Judge report
    judge_report = result.get("judge_report", "")
    if judge_report:
        typer.echo(f"\nJudge Report: {judge_report}")

    # STIX output — prefer the rich Bundle from ``report_node`` (54+ SDOs:
    # Identity / Indicator / ObservedData / Note / Report) over the minimal
    # judge fallback. ``stix_output`` remains the fallback for runs where the
    # MalwareReport pipeline was disabled.
    stix = result.get("stix_bundle_extended") or result.get("stix_output", {})
    if stix:
        stix_json = json.dumps(stix, indent=2, default=str)
        typer.echo(f"\nSTIX 2.1 Bundle:\n{stix_json}")
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(stix_json)
            typer.echo(f"\nSTIX output written to: {output}")
    else:
        typer.echo("\nNo STIX output generated.")


@app.command()
def scan(
    path: str = typer.Argument(help="Path to a single file to scan."),
    provider: str | None = typer.Option(None, "--provider", "-p", help="LLM provider name."),
    max_iterations: int | None = typer.Option(None, "--max-iterations", "-i", min=1),
    mock: bool = typer.Option(False, "--mock", "-m", help="Mock mode (no LLM calls)."),
    output: str | None = typer.Option(None, "--output", "-o", help="Write STIX JSON output."),
    report: str | None = typer.Option(None, "--report", "-r", help="Write Markdown report."),
    skip_gguf_check: bool = typer.Option(False, "--skip-gguf-check", help="Skip gguf-radar check."),
    hf_model_id: str | None = typer.Option(None, "--hf-model-id", help="HuggingFace model ID."),
) -> None:
    """Scan a single file end-to-end (hashes it, then runs the full pipeline)."""
    analyze(
        file_hash=None,
        file_name=None,
        sample_path=path,
        provider=provider,
        max_iterations=max_iterations,
        mock=mock,
        output=output,
        report=report,
        ignore_earlier_runs=False,
        skip_gguf_check=skip_gguf_check,
        hf_model_id=hf_model_id,
    )


@app.command("hf-check")
def hf_check(
    model_id: str = typer.Argument(help="HuggingFace model ID."),
    min_score: int = typer.Option(50, "--min-score", help="Minimum provenance score to pass."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
) -> None:
    """Check a HuggingFace model's provenance score before downloading."""
    import subprocess as _sp

    script = None
    env = os.environ.get("HF_PROVENANCE_SCRIPT")
    if env and Path(env).is_file():
        script = Path(env)
    if script is None:
        _root = Path(__file__).resolve().parent.parent.parent
        candidate = _root / "scripts" / "hf_provenance.py"
        if candidate.is_file():
            script = candidate
    if script is None:
        candidate = Path("scripts/hf_provenance.py")
        if candidate.is_file():
            script = candidate
    if script is None:
        for candidate in [
            Path("C:/Users/poonjab/AppData/Local/Temp/opencode/malspark-portable/scripts/hf_provenance.py"),
        ]:
            if candidate.is_file():
                script = candidate
                break
    if script is None or not script.is_file():
        typer.echo("hf_provenance.py not found. Set HF_PROVENANCE_SCRIPT env var.", err=True)
        raise typer.Exit(code=1)

    cmd = [sys.executable, str(script), model_id]
    if json_output:
        cmd.append("--json")
    try:
        result = _sp.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    typer.echo(result.stdout)
    if result.stderr:
        typer.echo(result.stderr, err=True)

    # Parse score from output or JSON
    if json_output:
        try:
            data = json.loads(result.stdout)
            score = data.get("score", 0)
            if score < min_score:
                typer.echo(f"\nBLOCKED: score {score} < minimum {min_score}", err=True)
                raise typer.Exit(code=1)
        except json.JSONDecodeError:
            pass
    else:
        # Parse from text output
        for line in result.stdout.splitlines():
            if "Provenance Score:" in line:
                try:
                    score = int(line.split(":")[1].split("/")[0].strip())
                    if score < min_score:
                        typer.echo(f"\nBLOCKED: score {score} < minimum {min_score}", err=True)
                        raise typer.Exit(code=1)
                except (ValueError, IndexError):
                    pass

    raise typer.Exit(code=0)


@app.command()
def doctor(
    fix: bool = typer.Option(False, "--fix", help="Auto-detect tools and print export commands."),
) -> None:
    """Check the environment and report what's available for portable use."""
    typer.echo("Malspark Portable — Environment Check\n")
    typer.echo(f"Python: {sys.version.split()[0]}")

    # Check tools
    tools = {
        "llama-cli": ("LLAMA_CLI_PATH", "llama-cli"),
        "llama-server": (None, "llama-server"),
        "gguf-radar": ("GGUF_RADAR_PATH", "gguf-radar"),
        "modelscan": ("MODELSCAN_PATH", "modelscan"),
        "FLOSS": ("MALSPARK_FLOSS_PATH", "floss"),
        "ruff": (None, "ruff"),
    }
    typer.echo("\nTools:")
    for name, (env_var, binary) in tools.items():
        path = None
        if env_var:
            env = os.environ.get(env_var)
            if env and Path(env).is_file():
                path = env
        if path is None:
            path = shutil.which(binary)
        status = f"  {name:16s} {'OK' if path else 'MISSING'}"
        if path:
            status += f"  ({path})"
        typer.echo(status)

    # Check llama-server health
    typer.echo("\nLLM Server:")
    try:
        import urllib.request

        req = urllib.request.urlopen("http://localhost:8080/health", timeout=3)
        typer.echo(f"  localhost:8080  OK ({req.read().decode()[:50]})")
    except Exception:
        typer.echo("  localhost:8080  not reachable")

    # Check data directory
    typer.echo("\nData:")
    try:
        from malspark.core.paths import get_project_root

        root = get_project_root()
        typer.echo(f"  Project root: {root}")
        data = root / "data"
        if data.is_dir():
            typer.echo(f"  Data dir:     {data} ({len(list(data.glob('*')))} files)")
        else:
            typer.echo(f"  Data dir:     MISSING ({data})")
    except Exception as exc:
        typer.echo(f"  Project root: error ({exc})")

    # Check bundled dirs (MEIPASS-aware)
    try:
        from malspark.core.data_paths import scripts_dir, tools_dir

        sd = scripts_dir()
        typer.echo("\nBundled:")
        typer.echo(f"  Scripts dir:  {sd} ({'OK' if sd.is_dir() else 'MISSING'})")
        td = tools_dir()
        typer.echo(f"  Tools dir:    {td} ({'OK' if td.is_dir() else 'MISSING'})")
    except Exception as exc:
        typer.echo(f"  Bundled: error ({exc})")

    # Check config
    typer.echo("\nConfig:")
    typer.echo(f"  LLM__PROVIDER: {os.environ.get('LLM__PROVIDER', '(not set)')}")
    typer.echo(f"  SANDBOX__PROVIDER: {os.environ.get('SANDBOX__PROVIDER', '(not set)')}")
    typer.echo(f"  STATIC__PROVIDER: {os.environ.get('STATIC__PROVIDER', '(not set)')}")
    typer.echo(f"  GGUF_RADAR_PATH: {os.environ.get('GGUF_RADAR_PATH', '(not set)')}")
    typer.echo(f"  MALSPARK_FLOSS_PATH: {os.environ.get('MALSPARK_FLOSS_PATH', '(not set)')}")

    if fix:
        typer.echo("\nAuto-detect (add to .env or shell profile):")
        tool_checks = [
            ("GGUF_RADAR_PATH", "gguf-radar", "GGUF_RADAR_PATH"),
            ("MODELSCAN_PATH", "modelscan", "MODELSCAN_PATH"),
            ("MALSPARK_FLOSS_PATH", "floss", "MALSPARK_FLOSS_PATH"),
        ]
        for env_var, binary, _ in tool_checks:
            if os.environ.get(env_var):
                continue
            found = shutil.which(binary)
            if found:
                typer.echo(f"  export {env_var}={found}")

    typer.echo("\nDone.")


@app.command("batch-scan")
def batch_scan_cmd(
    directory: str = typer.Argument(help="Directory to scan for model files."),
    quarantine: str | None = typer.Option(None, "--quarantine", "-q", help="Quarantine directory."),
    no_quarantine: bool = typer.Option(False, "--no-quarantine", help="Disable auto-quarantine."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be quarantined."),
    json_output: str | None = typer.Option(None, "--json", "-j", help="Write JSON report to file."),
    html_output: str | None = typer.Option(None, "--html", help="Write HTML report to file."),
    skip_gguf_check: bool = typer.Option(False, "--skip-gguf-check", help="Skip gguf-radar check."),
    baseline: str | None = typer.Option(
        None, "--baseline", help="Track hashes/verdicts in a JSON baseline at this path."
    ),
    skip_unchanged: bool = typer.Option(
        False, "--skip-unchanged", help="Do not rescan files unchanged since a clean scan."
    ),
) -> None:
    """Batch scan a directory of model files with intake gates."""
    script = _find_script("batch_scan.py", "BATCH_SCAN_SCRIPT")
    if script is None:
        typer.echo("batch_scan.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [directory]
    if quarantine:
        args += ["--quarantine", quarantine]
    if no_quarantine:
        args.append("--no-quarantine")
    if dry_run:
        args.append("--dry-run")
    if json_output:
        args += ["--json", json_output]
    if html_output:
        args += ["--html", html_output]
    if baseline:
        args += ["--baseline", baseline]
    if skip_unchanged:
        args.append("--skip-unchanged")

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        import subprocess as _sp

        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=600)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        typer.echo(result.stdout)
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    raise typer.Exit(code=rc)


@app.command()
def models(
    directory: str = typer.Argument(help="Directory to list models from."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
    sort_by: str = typer.Option("name", "--sort", help="Sort by: name or size."),
    filter_ext: str | None = typer.Option(None, "--filter", help="Filter by ext."),
) -> None:
    """List available models in a directory with provenance scores."""
    import subprocess as _sp

    script = _find_script("models_list.py", "MODELS_LIST_SCRIPT")
    if script is None:
        typer.echo("models_list.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [directory, "--sort", sort_by]
    if json_output:
        args.append("--json")
    if filter_ext:
        args += ["--filter", filter_ext]

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=300)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        typer.echo(result.stdout)
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    raise typer.Exit(code=rc)


@app.command("hf-download")
def hf_download(
    model_id: str = typer.Argument(help="HuggingFace model ID to download safely."),
    min_score: int = typer.Option(50, "--min-score", help="Minimum provenance score."),
    output: str = typer.Option(".", "--output", "-o", help="Output directory."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Check provenance only, don't download."),
    all_files: bool = typer.Option(False, "--all", help="Download all files, not just .gguf."),
    pattern: str = typer.Option("*.gguf", "--pattern", help="File pattern to download."),
) -> None:
    """Download a model from HuggingFace with provenance check."""
    import subprocess as _sp

    script = _find_script("hf_download_safe.py", "HF_DOWNLOAD_SAFE_SCRIPT")
    if script is None:
        typer.echo("hf_download_safe.py not found.", err=True)
        raise typer.Exit(code=1) from None

    cmd = [sys.executable, str(script), model_id, "--min-score", str(min_score), "--output", output]
    if dry_run:
        cmd.append("--dry-run")
    if all_files:
        cmd.append("--all")
    if pattern != "*.gguf":
        cmd += ["--pattern", pattern]
    try:
        result = _sp.run(cmd, capture_output=True, text=True, timeout=300)
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    typer.echo(result.stdout)
    if result.stderr:
        typer.echo(result.stderr, err=True)
    raise typer.Exit(code=result.returncode)


@app.command("diff")
def diff_cmd(
    file_a: str = typer.Argument(help="First GGUF model file."),
    file_b: str = typer.Argument(help="Second GGUF model file."),
    json_output: str | None = typer.Option(None, "--json", "-j", help="Write JSON diff to file."),
    html_output: str | None = typer.Option(None, "--html", help="Write HTML diff report to file."),
) -> None:
    """Compare two GGUF model files for tampering."""
    import subprocess as _sp

    script = _find_script("model_diff.py", "MODEL_DIFF_SCRIPT")
    if script is None:
        typer.echo("model_diff.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [file_a, file_b]
    if json_output:
        args += ["--json", json_output]
    if html_output:
        args += ["--html", html_output]

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=300)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        typer.echo(result.stdout)
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    raise typer.Exit(code=rc)


@app.command()
def config(
    show: bool = typer.Option(True, "--show", help="Show current configuration."),
    set_key: str | None = typer.Option(None, "--set", help="Set a config key (KEY=VALUE)."),
) -> None:
    """Show or set Malspark configuration."""
    import os

    if set_key:
        if "=" not in set_key:
            typer.echo("Use format KEY=VALUE (e.g., LLM__PROVIDER=openai)", err=True)
            raise typer.Exit(code=1)
        key, value = set_key.split("=", 1)
        os.environ[key] = value
        # Persist to .env if it exists
        env_path = Path(".env")
        lines = []
        if env_path.is_file():
            lines = env_path.read_text(encoding="utf-8").splitlines()
        updated = False
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                lines[i] = f"{key}={value}"
                updated = True
                break
        if not updated:
            lines.append(f"{key}={value}")
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        typer.echo(f"Set {key}={value} (persisted to .env)")
        raise typer.Exit(code=0)

    typer.echo("Malspark Configuration\n")
    typer.echo("Environment variables (MALSPARK_* and LLM__*):")
    for key in sorted(os.environ):
        if key.startswith(("MALSPARK_", "LLM__", "SANDBOX__", "STATIC__")):
            val = os.environ[key]
            if "KEY" in key or "SECRET" in key or "PASSWORD" in key:
                val = "***" if val else "(not set)"
            typer.echo(f"  {key}={val}")

    typer.echo("\nTo persist, add to .env file or set in your shell profile.")


@app.command("sanitize")
def sanitize_cmd(
    path: str = typer.Argument(help="Path to a GGUF model file to sanitize."),
    output: str = typer.Option(..., "--output", "-o", help="Output path for clean copy."),
    strip_template: bool = typer.Option(False, "--strip-template", help="Strip template."),
    replace_template: str | None = typer.Option(None, "--replace-template", help="Replace."),
    keep_last_duplicate: bool = typer.Option(False, "--keep-last-duplicate", help="Keep dup."),
    verify: bool = typer.Option(False, "--verify", help="Verify."),
    json_output: bool = typer.Option(False, "--json", help="Print JSON output."),
) -> None:
    """Sanitize a GGUF model file (strip poisoned templates, clean metadata)."""
    import subprocess as _sp

    script = _find_script("gguf_sanitize.py", "GGUF_SANITIZE_SCRIPT")
    if script is None:
        typer.echo("gguf_sanitize.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [path, "-o", output]
    if strip_template:
        args.append("--strip-template")
    if replace_template:
        args += ["--replace-template", replace_template]
    if keep_last_duplicate:
        args.append("--keep-last-duplicate")
    if verify:
        args.append("--verify")
    if json_output:
        args.append("--json")

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=600)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        typer.echo(result.stdout)
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    raise typer.Exit(code=rc)


@app.command("mithridatium-check")
def mithridatium_check_cmd(
    path: str = typer.Argument(help="Path to a model file to check for backdoors."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
) -> None:
    """Check a model for backdoors using Mithridatium (optional, research-grade)."""
    import subprocess as _sp

    script = _find_script("mithridatium_intake_gate.py", "MITHRIDATIUM_SCRIPT")
    if script is None:
        typer.echo("mithridatium_intake_gate.py not found.", err=True)
        raise typer.Exit(code=1)

    cmd = [sys.executable, str(script), path]
    if json_output:
        cmd.append("--json")
    try:
        result = _sp.run(cmd, capture_output=True, text=True, timeout=600)
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    typer.echo(result.stdout)
    if result.stderr:
        typer.echo(result.stderr, err=True)
    raise typer.Exit(code=result.returncode)


@app.command("verify")
def verify_cmd(
    skip_ruff: bool = typer.Option(False, "--skip-ruff", help="Skip ruff check."),
    skip_mock: bool = typer.Option(False, "--skip-mock", help="Skip mock scan."),
) -> None:
    """Run the full test matrix (compileall + import + mock scan + ruff)."""
    import subprocess as _sp

    script = _find_script("verify_changes.py", "VERIFY_CHANGES_SCRIPT")
    if script is None:
        typer.echo("verify_changes.py not found.", err=True)
        raise typer.Exit(code=1)

    cmd = [sys.executable, str(script)]
    if skip_ruff:
        cmd.append("--skip-ruff")
    if skip_mock:
        cmd.append("--skip-mock")
    try:
        result = _sp.run(cmd, capture_output=False, text=True, timeout=600, cwd=Path.cwd())
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    raise typer.Exit(code=result.returncode)


@app.command()
def preview(
    path: str = typer.Argument(help="Path to a model file to preview in a restricted environment."),
    prompt: str = typer.Option("Hello", "--prompt", "-p", help="Test prompt."),
    timeout: int = typer.Option(60, "--timeout", "-t", help="Timeout in seconds."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
) -> None:
    """Run a model in a restricted subprocess and observe its behavior."""
    import subprocess as _sp

    script = _find_script("sandboxed_preview.py", "SANDBOXED_PREVIEW_SCRIPT")
    if script is None:
        typer.echo("sandboxed_preview.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [path, "--prompt", prompt, "--timeout", str(timeout)]
    if json_output:
        args.append("--json")

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=timeout + 30)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        typer.echo(result.stdout)
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    raise typer.Exit(code=rc)


def _print_run_summary_inline(run_summary_dict: dict) -> None:
    """Print a compact inline summary from the run_summary dict."""
    neg = run_summary_dict.get("negotiation", {})
    corroboration = run_summary_dict.get("corroboration") or {}
    validation = run_summary_dict.get("validation") or {}
    agent_stats = run_summary_dict.get("agent_stats", [])

    typer.echo("\n--- Analysis Summary ---")
    final = neg.get("final_confidence")
    if final is not None:
        shown = f"{final:.3f}"
    elif neg.get("termination_reason", "unknown") == "unknown":
        shown = "not recorded"
    else:
        shown = "not applicable"
    typer.echo(
        f"Termination: {neg.get('termination_reason', 'unknown')} | Final confidence: {shown}"
    )
    if neg.get("sycophancy_events", 0):
        typer.echo(f"Sycophancy events: {neg['sycophancy_events']} (forced dissent applied)")

    if agent_stats:
        typer.echo("\nAgents:")
        for s in agent_stats:
            ttps = ", ".join(s.get("technique_ids", [])) or "—"
            note = f"  [{s['status']}]" if s.get("status") else ""
            typer.echo(
                f"  {s['agent_id']:12s}  claims={s['claim_count']}  "
                f"conf={s['mean_confidence']:.2f}  TTPs=[{ttps}]{note}"
            )

    if corroboration:
        from malspark.pipeline.validation import corroboration_sources

        multi = sum(1 for row in corroboration.values() if len(corroboration_sources(row)) > 1)
        # Every id any producer named, claimed or asserted by a rule, and not
        # the published count: the line says "named" for that reason.
        typer.echo(
            f"\nCorroboration: {len(corroboration)} technique(s) named | "
            f"{multi} named by more than one source"
        )
        # Most sources first, which is the order a reader wants and the same
        # order the judge was shown them in. Rows are read in either shape.
        ranked = sorted(
            corroboration.items(),
            key=lambda item: (-len(corroboration_sources(item[1])), item[0]),
        )
        for tid, row in ranked[:3]:
            typer.echo(f"  {tid:14s} {', '.join(corroboration_sources(row))}")

    if validation:
        from malspark.pipeline.validation import unresolved_total

        unresolved = validation.get("unresolved") or []
        typer.echo(
            f"\nValidation: {validation.get('retries', 0)} feedback retr"
            f"{'y' if validation.get('retries', 0) == 1 else 'ies'} | "
            f"{unresolved_total(unresolved)} unresolved"
        )
        for row in unresolved[:3]:
            typer.echo(
                f"  {row.get('agent', '?')}/{row.get('code', '?')}: {row.get('message', '')}"
            )


def _write_report_products(result: dict, report_path: Path) -> bool:
    """The report and its evidence bundle, rendered from the result's report document.

    ``False`` when the result holds no report document that validates, or a
    file could not be written; the caller then writes what the pipeline left.
    """
    document = result.get("malware_report")
    if not isinstance(document, dict):
        return False
    from malspark.reporting.models import MalwareReport, key_ordered
    from malspark.reporting.renderers import HtmlRenderer, MarkdownRenderer
    from malspark.reporting.renderers.bundle import bundle_json
    from malspark.reporting.renderers.layout import BUNDLE, BUNDLE_HTML, BUNDLE_JSON, report_layout

    try:
        report = MalwareReport.model_validate(key_ordered(document))
        written = {
            report_path: MarkdownRenderer(layout=report_layout()).render(report),
            report_path.parent / BUNDLE_HTML: HtmlRenderer(layout=BUNDLE).render(report),
            report_path.parent / BUNDLE_JSON: bundle_json(report),
        }
        for path, text in written.items():
            if path != report_path and path.exists():
                typer.echo(f"Overwriting the existing {path}.", err=True)
            path.write_text(text, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 — the pipeline's own Markdown is written instead
        logger.warning(f"Failed to write the report and its evidence bundle: {exc}")
        return False
    typer.echo(
        f"\nMalwareReport markdown written to: {report_path} "
        f"(evidence bundle beside it: {BUNDLE_HTML}, {BUNDLE_JSON})"
    )
    return True


def _write_markdown_report(result: dict, report_path: str) -> None:
    """Write the Markdown report to disk.

    Prefers the comprehensive ``MalwareReport`` rendering that the
    ``report`` pipeline node leaves in ``result["malware_report_markdown"]``
    (added by the reporting refactor).

    Where the report document is in the result, the Markdown is rendered from
    it in the layout the served report prints (``reporting.full_report_in_one_file``),
    and the evidence bundle the analyst report links to is written beside it
    (``evidence-bundle.html``, ``evidence-bundle.json``).

    Falls back to the legacy ``RunSummary.to_markdown()`` when the new
    payload is absent — happens when ``MALSPARK_REPORTING__ENABLED=false``
    flips the pipeline back to the legacy ``judge → END`` edge.
    """
    if _write_report_products(result, Path(report_path)):
        return
    new_markdown = result.get("malware_report_markdown")
    if isinstance(new_markdown, str) and new_markdown.strip():
        try:
            Path(report_path).write_text(new_markdown, encoding="utf-8")
            typer.echo(f"\nMalwareReport markdown written to: {report_path}")
            return
        except OSError as exc:
            logger.warning(f"Failed to write malware_report_markdown: {exc}")

    run_summary_dict = result.get("run_summary")
    if not run_summary_dict:
        typer.echo("\nNo run summary available to write.")
        return

    try:
        from malspark.analysis.run_summary import (
            ISRAgentStats,
            NegotiationMetrics,
            RunSummary,
            ValidationMetrics,
        )

        n_data = run_summary_dict.get("negotiation", {})
        negotiation = NegotiationMetrics(
            rounds_completed=n_data.get("rounds_completed", 0),
            max_rounds=n_data.get("max_rounds", 0),
            termination_reason=n_data.get("termination_reason", "unknown"),
            sycophancy_events=n_data.get("sycophancy_events", 0),
            confidence_history=n_data.get("confidence_history", []),
            # Absent when no agreement was measured; ``None`` then, not 0.0.
            final_confidence=n_data.get("final_confidence"),
        )

        agent_stats = [
            ISRAgentStats(
                agent_id=s["agent_id"],
                domain=s["domain"],
                revision_round=s["revision_round"],
                claim_count=s["claim_count"],
                mean_confidence=s["mean_confidence"],
                technique_ids=s["technique_ids"],
                has_dissent=s["has_dissent"],
                # Both say why an analyst has no claims, and a summary read
                # back without them cannot tell an analyst with nothing to
                # read from one whose model never answered.
                no_data=bool(s.get("no_data", False)),
                status=str(s.get("status", "") or ""),
            )
            for s in run_summary_dict.get("agent_stats", [])
        ]

        v_data = run_summary_dict.get("validation")
        validation = (
            ValidationMetrics(
                retries=v_data.get("retries", 0),
                by_code=dict(v_data.get("by_code") or {}),
                unresolved=[dict(row) for row in v_data.get("unresolved") or []],
            )
            if v_data
            else None
        )

        summary = RunSummary(
            file_hash=run_summary_dict.get("file_hash", ""),
            file_name=run_summary_dict.get("file_name"),
            final_decision=run_summary_dict.get("final_decision", "Unknown"),
            stix_object_count=run_summary_dict.get("stix_object_count", 0),
            judge_stix_object_count=run_summary_dict.get("judge_stix_object_count", 0),
            negotiation=negotiation,
            agent_stats=agent_stats,
            validation=validation,
            elapsed_seconds=run_summary_dict.get("elapsed_seconds", 0.0),
            corroboration=dict(run_summary_dict.get("corroboration") or {}),
            timestamp=run_summary_dict.get("timestamp", 0.0),
            degraded_mode=bool(run_summary_dict.get("degraded_mode", False)),
            degradation_reasons=[str(r) for r in run_summary_dict.get("degradation_reasons") or []],
            operator_choices=[str(r) for r in run_summary_dict.get("operator_choices") or []],
            earlier_runs_ignored=run_summary_dict.get("earlier_runs_ignored") is True,
        )

        Path(report_path).write_text(summary.to_markdown(), encoding="utf-8")
        typer.echo(f"\nLegacy run-summary report written to: {report_path}")

    except Exception as e:
        logger.warning(f"Failed to write report: {e}")


def _release(malspark_app: MalsparkApp | None) -> None:
    """Close a run's tool servers and take away what it staged. Never raises.

    The command line has no worker teardown behind it, so this is the only
    place a run's sidecars are released and the only place its staging
    directory, carved payloads and sandbox capture go away. A failure here
    costs the caller nothing it can act on — the analysis is already done or
    already lost — so it is logged and swallowed, and the staging sweep takes
    whatever is left.
    """
    if malspark_app is None:
        return
    try:
        asyncio.run(malspark_app.aclose())
    except Exception as exc:  # noqa: BLE001 — a cleanup never fails a finished run
        logger.warning("Releasing this run failed (non-fatal): %s", exc)


@app.command()
def clean(
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be removed."),
) -> None:
    """Clean build artifacts and __pycache__ directories."""
    import subprocess as _sp

    script = _find_script("clean_pycache.py", "CLEAN_PYCACHE_SCRIPT")
    if script is None:
        typer.echo("clean_pycache.py not found.", err=True)
        raise typer.Exit(code=1)

    cmd = [sys.executable, str(script)]
    if dry_run:
        cmd.append("--dry-run")
    try:
        result = _sp.run(cmd, capture_output=False, text=True, timeout=120, cwd=Path.cwd())
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    raise typer.Exit(code=result.returncode)


@app.command("quarantine-list")
def quarantine_list_cmd(
    quarantine_dir: str = typer.Option("quarantine", "--dir", "-d", help="Quarantine directory."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
) -> None:
    """List quarantined files with their verdicts."""
    import json as _json

    qdir = Path(quarantine_dir)
    log_path = qdir / "quarantine_log.json"
    if not log_path.is_file():
        typer.echo(f"No quarantine log found at {log_path}")
        raise typer.Exit(code=0)

    try:
        entries = _json.loads(log_path.read_text(encoding="utf-8"))
    except _json.JSONDecodeError:
        typer.echo("Invalid quarantine log.", err=True)
        raise typer.Exit(code=1) from None

    if json_output:
        out = _json.dumps(entries, indent=2)
        typer.echo(out)
        raise typer.Exit(code=0)

    typer.echo(f"Quarantined files ({len(entries)}):")
    for e in entries:
        name = Path(e.get("file", "?")).name
        verdict = e.get("verdict", "?")
        ts = e.get("timestamp", "")[:19]
        typer.echo(f"  {name:40s} {verdict:12s} {ts}")
    raise typer.Exit(code=0)


@app.command("model-info")
def model_info_cmd(
    path: str = typer.Argument(help="Path to a model file."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
) -> None:
    """Show detailed info about a model file."""
    import json as _json

    p = Path(path)
    if not p.is_file():
        typer.echo(f"File not found: {path}", err=True)
        raise typer.Exit(code=1)

    info = {"file": str(p), "size_mb": round(p.stat().st_size / (1024 * 1024), 1)}

    # GGUF metadata
    if p.suffix.lower() == ".gguf":
        try:
            import struct

            with open(p, "rb") as f:
                if f.read(4) == b"GGUF":
                    struct.unpack("<I", f.read(4))
                    n_tensors = struct.unpack("<Q", f.read(8))[0]
                    n_kv = struct.unpack("<Q", f.read(8))[0]
                    info["tensors"] = n_tensors
                    info["metadata_keys"] = n_kv

                    def rs():
                        n = struct.unpack("<Q", f.read(8))[0]
                        return f.read(n).decode("utf-8", "replace")

                    def sv(vt):
                        if vt in (0, 1):
                            f.read(1)
                        elif vt in (2, 3):
                            f.read(2)
                        elif vt in (4, 5, 6):
                            f.read(4)
                        elif vt == 7:
                            f.read(1)
                        elif vt == 8:
                            rs()
                        elif vt in (10, 11, 12):
                            f.read(8)
                        elif vt == 9:
                            at = struct.unpack("<I", f.read(4))[0]
                            c = struct.unpack("<Q", f.read(8))[0]
                            for _ in range(c):
                                sv(at)

                    for _ in range(n_kv):
                        key = rs()
                        vt = struct.unpack("<I", f.read(4))[0]
                        if vt == 8:
                            val = rs()
                            allowed_keys = (
                                "general.name", "general.architecture",
                                "general.license", "general.author",
                            )
                            if key in allowed_keys:
                                info[key.split(".")[-1]] = val
                        else:
                            sv(vt)
        except Exception as exc:
            info["error"] = str(exc)

    if json_output:
        typer.echo(_json.dumps(info, indent=2))
    else:
        for k, v in info.items():
            typer.echo(f"  {k:20s} {v}")
    raise typer.Exit(code=0)


@app.command("quarantine-clear")
def quarantine_clear_cmd(
    quarantine_dir: str = typer.Option("quarantine", "--dir", "-d", help="Quarantine directory."),
    older_than: int = typer.Option(30, "--older-than", help="Remove entries older than N days."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be removed."),
) -> None:
    """Clear old quarantined files."""
    import json as _json
    from datetime import datetime, timedelta

    qdir = Path(quarantine_dir)
    log_path = qdir / "quarantine_log.json"
    if not log_path.is_file():
        typer.echo("No quarantine log found.")
        raise typer.Exit(code=0)

    try:
        entries = _json.loads(log_path.read_text(encoding="utf-8"))
    except _json.JSONDecodeError:
        typer.echo("Invalid quarantine log.", err=True)
        raise typer.Exit(code=1) from None

    cutoff = datetime.now() - timedelta(days=older_than)
    to_remove = []
    to_keep = []
    for e in entries:
        ts_str = e.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts_str)
        except ValueError:
            to_keep.append(e)
            continue
        if ts < cutoff:
            to_remove.append(e)
        else:
            to_keep.append(e)

    if not to_remove:
        typer.echo(f"No entries older than {older_than} days.")
        raise typer.Exit(code=0)

    typer.echo(f"Entries to remove: {len(to_remove)}")
    for e in to_remove:
        typer.echo(f"  {Path(e.get('file', '?')).name}")

    if not dry_run:
        for e in to_remove:
            quarantined = Path(e.get("quarantined_to", ""))
            if quarantined.is_file():
                quarantined.unlink(missing_ok=True)
        log_path.write_text(_json.dumps(to_keep, indent=2), encoding="utf-8")
        typer.echo(f"Removed {len(to_remove)} entries. {len(to_keep)} remaining.")
    else:
        typer.echo("[DRY RUN] No files removed.")

    raise typer.Exit(code=0)


@app.command("report")
def report_cmd(
    directory: str = typer.Argument(help="Directory to generate report for."),
    output: str = typer.Option("report.md", "--output", "-o", help="Output file."),
    format: str = typer.Option("markdown", "--format", "-f", help="Format: markdown or json."),
) -> None:
    """Generate a summary report of model files in a directory."""
    import subprocess as _sp

    script = _find_script("summarize_models.py", "SUMMARIZE_MODELS_SCRIPT")
    if script is None:
        typer.echo("summarize_models.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [directory]
    if format == "json":
        args += ["--json", output]

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=300)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        typer.echo(result.stdout)
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    raise typer.Exit(code=rc)


@app.command("hash")
def hash_cmd(
    path: str = typer.Argument(help="Path to a file to hash."),
) -> None:
    """Compute SHA256 hash of a file."""
    import hashlib

    p = Path(path)
    if not p.is_file():
        typer.echo(f"File not found: {path}", err=True)
        raise typer.Exit(code=1)

    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    typer.echo(f"{h.hexdigest()}  {p.name}")
    raise typer.Exit(code=0)


@app.command()
def status() -> None:
    """Show current system status (tools, LLM server, disk)."""
    import shutil

    typer.echo("Malspark Status\n")
    typer.echo(f"Python: {sys.version.split()[0]}")

    # Tools
    typer.echo("\nTools:")
    tools_list = [
        ("gguf-radar", "GGUF_RADAR_PATH", "gguf-radar"),
        ("modelscan", "MODELSCAN_PATH", "modelscan"),
        ("floss", "MALSPARK_FLOSS_PATH", "floss"),
    ]
    for name, env_var, binary in tools_list:
        path = os.environ.get(env_var) if env_var else None
        if not path or not Path(path).is_file():
            path = shutil.which(binary)
        typer.echo(f"  {name:16s} {'OK' if path else 'MISSING'}")

    # LLM server
    typer.echo("\nLLM Server:")
    try:
        import urllib.request

        urllib.request.urlopen("http://localhost:8080/health", timeout=3)
        typer.echo("  localhost:8080  OK")
    except Exception:
        typer.echo("  localhost:8080  not reachable")

    # Disk
    typer.echo("\nDisk:")
    try:
        usage = shutil.disk_usage(".")
        free_gb = usage.free / (1024 ** 3)
        typer.echo(f"  Free: {free_gb:.1f} GB")
    except Exception:
        typer.echo("  (unable to check)")

    # Config
    typer.echo("\nConfig:")
    typer.echo(f"  LLM__PROVIDER: {os.environ.get('LLM__PROVIDER', '(not set)')}")
    typer.echo(f"  SANDBOX__PROVIDER: {os.environ.get('SANDBOX__PROVIDER', '(not set)')}")
    typer.echo(f"  STATIC__PROVIDER: {os.environ.get('STATIC__PROVIDER', '(not set)')}")

    raise typer.Exit(code=0)


@app.command("update-check")
def update_check_cmd() -> None:
    """Check for upstream updates."""
    import subprocess as _sp

    try:
        cwd = Path.cwd()
        _sp.run(["git", "fetch", "upstream"], capture_output=True, text=True, timeout=30, cwd=cwd)
    except (OSError, _sp.TimeoutExpired):
        typer.echo("Could not fetch upstream.", err=True)
        raise typer.Exit(code=1) from None

    result = _sp.run(
        ["git", "log", "--oneline", "HEAD..upstream/main"],
        capture_output=True, text=True, timeout=30, cwd=Path.cwd(),
    )
    commits = [c for c in result.stdout.strip().splitlines() if c]
    if not commits:
        typer.echo("No upstream changes. You are up to date.")
    else:
        typer.echo(f"{len(commits)} new upstream commit(s):")
        for c in commits[:10]:
            typer.echo(f"  {c}")
        if len(commits) > 10:
            typer.echo(f"  ... and {len(commits) - 10} more")
    raise typer.Exit(code=0)


@app.command("env")
def env_cmd(
    all_vars: bool = typer.Option(False, "--all", help="Show all environment variables."),
) -> None:
    """Show Malspark-relevant environment variables."""
    if all_vars:
        for key in sorted(os.environ):
            typer.echo(f"  {key}={os.environ[key]}")
        raise typer.Exit(code=0)

    vars_list = [
        "LLM__PROVIDER", "LLM__MODEL", "LLM__API_KEY", "LLM__BASE_URL",
        "SANDBOX__PROVIDER", "STATIC__PROVIDER",
        "GGUF_RADAR_PATH", "MODELSCAN_PATH", "MALSPARK_FLOSS_PATH",
        "LLAMA_CLI_PATH", "LLAMA_SERVER_PATH",
        "HF_TOKEN",
    ]
    for var in vars_list:
        val = os.environ.get(var, "(not set)")
        if "KEY" in var or "TOKEN" in var or "SECRET" in var:
            val = "***" if val != "(not set)" else val
        typer.echo(f"  {var:28s} = {val}")
    raise typer.Exit(code=0)


@app.command()
def health() -> None:
    """Check overall system health."""
    import shutil

    typer.echo("Malspark Health Check\n")
    ok = True

    # Python
    typer.echo(f"Python: {sys.version.split()[0]} OK")

    # Core imports
    try:
        import malspark  # noqa: F401

        typer.echo("Core imports: OK")
    except Exception as exc:
        typer.echo(f"Core imports: FAIL ({exc})")
        ok = False

    # Tools
    health_tools = [
        ("gguf-radar", "GGUF_RADAR_PATH", "gguf-radar"),
        ("modelscan", "MODELSCAN_PATH", "modelscan"),
    ]
    for name, env_var, binary in health_tools:
        path = os.environ.get(env_var) if env_var else None
        if not path or not Path(path).is_file():
            path = shutil.which(binary)
        if path:
            typer.echo(f"{name}: OK")
        else:
            typer.echo(f"{name}: MISSING (optional)")

    # LLM server
    try:
        import urllib.request

        urllib.request.urlopen("http://localhost:8080/health", timeout=3)
        typer.echo("LLM server: OK")
    except Exception:
        typer.echo("LLM server: not reachable (optional)")

    # Disk
    try:
        usage = shutil.disk_usage(".")
        free_gb = usage.free / (1024 ** 3)
        if free_gb < 1:
            typer.echo(f"Disk: LOW ({free_gb:.1f} GB free)")
            ok = False
        else:
            typer.echo(f"Disk: OK ({free_gb:.1f} GB free)")
    except Exception:
        typer.echo("Disk: unknown")

    typer.echo(f"\nOverall: {'HEALTHY' if ok else 'ISSUES FOUND'}")
    raise typer.Exit(code=0 if ok else 1)


@app.command("model-compare")
def model_compare_cmd(
    file_a: str = typer.Argument(help="First model file."),
    file_b: str = typer.Argument(help="Second model file."),
    hf_a: str | None = typer.Option(None, "--hf-a", help="HF model ID for file A."),
    hf_b: str | None = typer.Option(None, "--hf-b", help="HF model ID for file B."),
) -> None:
    """Compare two model files (metadata, size, provenance)."""
    import subprocess as _sp

    script = _find_script("compare_models.py", "COMPARE_MODELS_SCRIPT")
    if script is None:
        typer.echo("compare_models.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [file_a, file_b]
    if hf_a:
        args += ["--hf-a", hf_a]
    if hf_b:
        args += ["--hf-b", hf_b]

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        rc = _run_script(script, args)
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=False, text=True, timeout=300, cwd=Path.cwd())
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        rc = result.returncode

    raise typer.Exit(code=rc)


@app.command("backup")
def backup_cmd(
    source: str = typer.Argument(help="Source directory."),
    dest: str = typer.Argument(help="Destination directory."),
    verify: bool = typer.Option(False, "--verify", help="Verify checksums after copy."),
) -> None:
    """Backup model files with SHA256 checksums."""
    import subprocess as _sp

    script = _find_script("backup_models.py", "BACKUP_MODELS_SCRIPT")
    if script is None:
        typer.echo("backup_models.py not found.", err=True)
        raise typer.Exit(code=1)

    cmd = [sys.executable, str(script), source, dest]
    if verify:
        cmd.append("--verify")
    try:
        result = _sp.run(cmd, capture_output=False, text=True, timeout=600, cwd=Path.cwd())
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    raise typer.Exit(code=result.returncode)


@app.command("lint")
def lint_cmd(
    fix: bool = typer.Option(False, "--fix", help="Auto-fix issues."),
) -> None:
    """Run ruff linter on the codebase."""
    import subprocess as _sp

    script = _find_script("check_ruff.py", "CHECK_RUFF_SCRIPT")
    if script is None:
        typer.echo("check_ruff.py not found.", err=True)
        raise typer.Exit(code=1)

    cmd = [sys.executable, str(script)]
    if fix:
        cmd.append("--fix")
    try:
        result = _sp.run(cmd, capture_output=False, text=True, timeout=300, cwd=Path.cwd())
    except (OSError, _sp.TimeoutExpired) as exc:
        typer.echo(f"Failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    raise typer.Exit(code=result.returncode)


@app.command("hf-search")
def hf_search_cmd(
    query: str = typer.Argument(help="Search query for HuggingFace models."),
    limit: int = typer.Option(10, "--limit", "-l", help="Number of results."),
    json_output: bool = typer.Option(False, "--json", help="Output JSON."),
) -> None:
    """Search HuggingFace for models and show provenance scores."""
    import json as _json
    import urllib.request

    url = f"https://huggingface.co/api/models?search={query}&limit={limit}&sort=downloads&direction=-1"
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = _json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        typer.echo(f"Search failed: {exc}", err=True)
        raise typer.Exit(code=1) from None

    results = []
    for m in data:
        model_id = m.get("id", "?")
        downloads = m.get("downloads", 0)
        likes = m.get("likes", 0)
        results.append({"id": model_id, "downloads": downloads, "likes": likes})

    if json_output:
        typer.echo(_json.dumps(results, indent=2))
        raise typer.Exit(code=0)

    typer.echo(f"{'Model ID':<50} {'Downloads':>12} {'Likes':>8}")
    typer.echo("-" * 72)
    for r in results:
        typer.echo(f"{r['id']:<50} {r['downloads']:>12} {r['likes']:>8}")
    typer.echo(f"\n{len(results)} results for '{query}'")
    raise typer.Exit(code=0)


@app.command("hf-models")
def hf_models_cmd(
    directory: str = typer.Argument(help="Directory to scan for models."),
    min_score: int = typer.Option(0, "--min-score", help="Minimum provenance score."),
) -> None:
    """List models with HuggingFace provenance scores."""
    import json as _json
    import subprocess as _sp

    script = _find_script("models_list.py", "MODELS_LIST_SCRIPT")
    if script is None:
        typer.echo("models_list.py not found.", err=True)
        raise typer.Exit(code=1)

    args = [directory, "--json"]

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            _run_script(script, args)
        output = buf.getvalue()
        rc = 0
    else:
        cmd = [sys.executable, str(script)] + args
        try:
            result = _sp.run(cmd, capture_output=True, text=True, timeout=300)
        except (OSError, _sp.TimeoutExpired) as exc:
            typer.echo(f"Failed: {exc}", err=True)
            raise typer.Exit(code=1) from None
        output = result.stdout
        if result.stderr:
            typer.echo(result.stderr, err=True)
        rc = result.returncode

    try:
        data = _json.loads(output or "[]")
    except _json.JSONDecodeError:
        typer.echo(output)
        raise typer.Exit(code=rc) from None

    typer.echo(f"{'File':<50} {'Size (MB)':>10} {'Verdict':>12}")
    typer.echo("-" * 75)
    for r in data:
        name = r.get("name", "?")
        size = r.get("size_mb", 0)
        verdict = r.get("verdict", "?")
        typer.echo(f"{name:<50} {size:>10} {verdict:>12}")
    typer.echo(f"\n{len(data)} model(s)")
    raise typer.Exit(code=0)


@app.command()
def version() -> None:
    """Show version information."""
    import malspark

    typer.echo("Malspark Portable")
    typer.echo(f"Python: {sys.version.split()[0]}")
    try:
        if hasattr(malspark, "__version__"):
            typer.echo(f"Package: {malspark.__version__}")
        else:
            typer.echo("Package: (dev)")
    except Exception:
        typer.echo("Package: (dev)")


@app.command()
def info() -> None:
    """Show current configuration and registered components."""
    from malspark.core.container import ServiceContainer
    from malspark.parsers.registry import ParserRegistry

    config = _settings()
    container = ServiceContainer(config, mock=True)
    parser_reg = ParserRegistry()

    typer.echo("Malspark Configuration:")
    typer.echo(f"  LLM Provider: {config.llm.provider}")
    typer.echo(f"  Expert Model: {config.llm.expert_model}")
    typer.echo(f"  Judge Model: {config.llm.judge_model}")
    typer.echo(f"  Max Iterations: {config.negotiation.max_iterations}")
    typer.echo(f"  Max Token Limit: {config.max_token_limit or 'derived from the window'}")
    typer.echo(f"\nActive profile: {container.config.agents.profile}")
    typer.echo(f"Analysts: {container.analyst_keys()}")
    typer.echo(f"Registered Parsers: {parser_reg.list_parsers()}")


@app.command("create-admin")
def create_admin(
    email: str = typer.Argument(help="The account's e-mail address, the one it signs in with."),
    full_name: str = typer.Option(
        "Administrator", "--full-name", help="The name of an account the command creates."
    ),
    password_stdin: bool = typer.Option(
        False,
        "--password-stdin",
        help="Read a new account's password from standard input instead of asking for it.",
    ),
) -> None:
    """Create an admin account, or promote an existing one, in the API's database.

    Reads DATABASE_URL as the API does. A new account's password is asked for
    on the terminal (or read from standard input), never taken from an argument.
    """
    try:
        from app.services.admin_account import AdminAccountRefused
        from app.services.admin_account import create_admin as grant
    except ModuleNotFoundError as exc:
        if not (exc.name or "").startswith("app"):
            raise
        typer.echo(
            "create-admin needs the API package: install it with `uv sync --all-packages`, "
            "or run the command in the backend-api container.",
            err=True,
        )
        raise typer.Exit(2) from None
    from pydantic import SecretStr

    def read_password() -> SecretStr:
        import getpass
        import sys

        if password_stdin:
            if sys.stdin.isatty():
                # Typed rather than piped: read without echoing it.
                return SecretStr(getpass.getpass("Password: "))
            return SecretStr(sys.stdin.readline().rstrip("\r\n"))
        if not sys.stdin.isatty():
            raise AdminAccountRefused(
                "There is no terminal to ask for the password on; pass --password-stdin "
                "and write it to standard input."
            )
        return SecretStr(typer.prompt("Password", hide_input=True, confirmation_prompt=True))

    async def run() -> Any:
        # The audit row goes through the API's own engine; the grant opens its own.
        from app.database import async_engine

        try:
            return await grant(email=email, full_name=full_name, password=read_password)
        finally:
            await async_engine.dispose()

    import click

    try:
        result = asyncio.run(run())
    except AdminAccountRefused as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from None
    except (click.exceptions.Abort, KeyboardInterrupt, EOFError):
        typer.echo("Aborted.", err=True)
        raise typer.Exit(1) from None
    except Exception as exc:  # noqa: BLE001 — a driver's text may carry the DSN or the hash
        typer.echo(f"create-admin failed ({type(exc).__name__}).", err=True)
        raise typer.Exit(1) from None
    if result.outcome == "already_admin":
        typer.echo(f"{result.email} is already an admin; nothing changed.")
    elif result.outcome == "promoted":
        typer.echo(
            f"{result.email} is now an admin. Sign out and back in to see it in the console."
        )
    else:
        typer.echo(f"Created the admin account {result.email}.")
    if not result.is_active:
        typer.echo(f"{result.email} is deactivated and cannot sign in until it is reactivated.")


memory_app = typer.Typer(
    name="memory",
    help="Inspect and maintain the long-term case memory store.",
    no_args_is_help=True,
)
app.add_typer(memory_app, name="memory")


def _build_memory_store_cli() -> MemoryStore:
    """The configured MemoryStore, from the factory the API and the workers use.

    Lives here so the CLI works without requiring the API service to be running.
    """
    from malspark.memory.store_factory import build_memory_store

    return build_memory_store(_settings())


@memory_app.command("stats")
def memory_stats() -> None:
    """Show the configured backend and current case count."""
    store = _build_memory_store_cli()
    typer.echo(f"Backend: {type(store).__name__}")
    typer.echo(f"Cases:   {store.count()}")


@memory_app.command("purge-low-quality")
def memory_purge_low_quality(
    max_total_techniques: int = typer.Option(
        1,
        "--max-techniques",
        help=(
            "Purge cases whose total_techniques is <= this value (set -1 to "
            "disable the technique-count branch)."
        ),
    ),
    require_uncorroborated: bool = typer.Option(
        True,
        "--require-uncorroborated/--allow-corroborated",
        help="Also require corroborated_count == 0 before purging.",
    ),
    include_analyst_errors: bool = typer.Option(
        True,
        "--include-errors/--skip-errors",
        help="Also purge cases recorded with any analyst [ERROR] output.",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show how many cases would be removed without deleting."
    ),
) -> None:
    """Retroactively purge low-quality LTM entries per the write-time gate.

    Older cases stored before the quality gate landed are still in the
    store and would otherwise keep biasing new analyses via the few-shot
    retrieval prior.
    """
    store = _build_memory_store_cli()
    backend = type(store).__name__
    n = store.purge_low_quality(
        max_total_techniques=max_total_techniques,
        require_uncorroborated=require_uncorroborated,
        include_analyst_errors=include_analyst_errors,
        dry_run=dry_run,
    )
    if dry_run:
        typer.echo(f"[dry-run] backend={backend} would remove {n} of {store.count()} cases.")
        return
    typer.echo(f"backend={backend} removed={n}")


def main() -> None:
    """Application entrypoint."""
    # Before any command runs, and so before any thread or the YARA engine
    # loads: C code folds case by LC_CTYPE (``core.ctype_locale``).
    from malspark.core.ctype_locale import pin_character_classification

    pin_character_classification()
    app()


if __name__ == "__main__":
    main()
