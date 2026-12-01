"""Streamlit web UI for Malspark portable.

Run with:
    streamlit run scripts/web_ui.py

Provides a simple interface for non-technical users to:
- Upload/scan a model file
- View GGUF trojan check results
- View Malspark analysis results
- Batch scan a directory
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import streamlit as st
except ImportError:
    print("Streamlit not installed. Install with: uv pip install streamlit")
    sys.exit(1)


def find_tool(name: str, env_var: str) -> str | None:
    env = os.environ.get(env_var)
    if env and Path(env).is_file():
        return env
    import shutil

    return shutil.which(name)


def run_gguf_gate(path: Path) -> tuple[str, str]:
    radar = find_tool("gguf-radar", "GGUF_RADAR_PATH")
    if not radar:
        return "SKIP", "gguf-radar not found"
    try:
        r = subprocess.run([radar, "scan", str(path)], capture_output=True, text=True, timeout=300)
        output = (r.stdout or "") + (r.stderr or "")
        import re

        verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
        if verdicts:
            if "MALICIOUS" in [v.upper() for v in verdicts]:
                return "MALICIOUS", output
            if "SUSPICIOUS" in [v.upper() for v in verdicts]:
                return "SUSPICIOUS", output
            return "CLEAN", output
        return "ERROR", output
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)


def run_modelscan(path: Path) -> tuple[str, str]:
    scanner = find_tool("modelscan", "MODELSCAN_PATH")
    if not scanner:
        return "SKIP", "modelscan not found"
    try:
        r = subprocess.run(
            [scanner, "-p", str(path), "--reporting-format", "json"],
            capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace",
        )
        output = (r.stdout or "") + (r.stderr or "")
        try:
            data = json.loads(r.stdout or "{}")
            total = data.get("summary", {}).get("total_issues", 0)
            issues = data.get("issues", [])
            if total > 0 or issues:
                return "ISSUES", output
            return "CLEAN", output
        except json.JSONDecodeError:
            return "ERROR", output
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)


def run_malspark_scan(path: Path, mock: bool = True) -> str:
    malspark = shutil.which("malspark") or str(Path(sys.executable).parent / "malspark")
    # Try the portable exe first, then the venv script
    for candidate in [Path("dist/malspark-portable.exe"), Path(".venv/Scripts/malspark.exe")]:
        if candidate.is_file():
            malspark = str(candidate)
            break
    cmd = [malspark, "scan", str(path)]
    if mock:
        cmd.append("--mock")
    cmd += ["--output", "web_ui_output.json"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)


# --- Streamlit UI ---

st.set_page_config(page_title="Malspark Portable", page_icon="🛡️", layout="wide")

st.title("🛡️ Malspark Portable — Model Security Scanner")
st.caption("Scan AI/ML model files for trojans, backdoors, and malicious payloads.")

tab1, tab2, tab3 = st.tabs(["Single File Scan", "Batch Scan", "Model Diff"])

with tab1:
    st.header("Scan a single model file")
    uploaded = st.file_uploader(
        "Upload a model file",
        type=["gguf", "pkl", "pt", "pth", "h5", "onnx", "safetensors", "bin"],
    )
    file_path = st.text_input("Or enter a local file path")

    target = None
    if uploaded:
        tmp = Path("tmp_upload") / uploaded.name
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_bytes(uploaded.read())
        target = tmp
    elif file_path:
        target = Path(file_path)

    scan_target = str(target) if target and target.is_file() else ""
    if st.session_state.get("scan_target") != scan_target:
        st.session_state["scan_target"] = scan_target
        st.session_state.pop("scan_verdict", None)
        st.session_state.pop("scan_detail", None)
        st.session_state.pop("full_output", None)

    if target and target.is_file():
        st.write(f"**File:** {target.name} ({target.stat().st_size / (1024**2):.1f} MB)")

        if st.button("Scan", key="scan_single"):
            with st.spinner("Running intake checks..."):
                if target.suffix.lower() == ".gguf":
                    verdict, detail = run_gguf_gate(target)
                else:
                    verdict, detail = run_modelscan(target)
            st.session_state["scan_verdict"] = verdict
            st.session_state["scan_detail"] = detail
            st.session_state.pop("full_output", None)

        verdict = st.session_state.get("scan_verdict")
        detail = st.session_state.get("scan_detail")
        if verdict:
            color = {
                "CLEAN": "green",
                "MALICIOUS": "red",
                "SUSPICIOUS": "orange",
                "ISSUES": "orange",
                "ERROR": "gray",
                "SKIP": "gray",
            }.get(verdict, "gray")
            st.markdown(f"### Intake check: :{color}[{verdict}]")
            with st.expander("Details"):
                st.code(detail[:3000])

            if verdict in ("MALICIOUS", "ISSUES"):
                st.error("This file is flagged as malicious. Do NOT load it.")
            elif verdict == "SUSPICIOUS":
                st.warning("This file is suspicious. Review before loading.")
            else:
                st.success("Intake check passed.")

            if st.button("Run full Malspark analysis", key="full_analysis"):
                with st.spinner("Running Malspark analysis (this may take a while)..."):
                    st.session_state["full_output"] = run_malspark_scan(target, mock=True)

            if st.session_state.get("full_output"):
                st.code(st.session_state["full_output"][-3000:])

with tab2:
    st.header("Batch scan a directory")
    dir_path = st.text_input("Directory path", value="D:\\AiModels")
    quarantine = st.checkbox("Move flagged files to quarantine", value=False)
    if st.button("Scan directory", key="batch"):
        with st.spinner("Scanning..."):
            import subprocess as sp

            cmd = [sys.executable, "scripts/batch_scan.py", dir_path, "--json", "batch_report.json"]
            if not quarantine:
                cmd.append("--no-quarantine")
            r = sp.run(cmd, capture_output=True, text=True, timeout=600)
            output = (r.stdout or "") + (r.stderr or "")
        st.code(output[-5000:])
        report = Path("batch_report.json")
        if report.is_file():
            data = json.loads(report.read_text())
            st.dataframe(data)

with tab3:
    st.header("Compare two model files")
    col1, col2 = st.columns(2)
    with col1:
        path_a = st.text_input("Model A path")
    with col2:
        path_b = st.text_input("Model B path")
    if st.button("Compare", key="diff"):
        if Path(path_a).is_file() and Path(path_b).is_file():
            with st.spinner("Comparing..."):
                import subprocess as sp

                r = sp.run(
                    [
                        sys.executable,
                        "scripts/model_diff.py",
                        path_a,
                        path_b,
                        "--json",
                        "diff_report.json",
                    ],
                    capture_output=True, text=True, timeout=300,
                )
                output = (r.stdout or "") + (r.stderr or "")
            st.code(output[-5000:])
        else:
            st.error("Both files must exist.")
