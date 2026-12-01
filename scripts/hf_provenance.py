"""HuggingFace model provenance scorer.

Checks a HuggingFace model's trustworthiness before downloading.

Usage:
    python scripts/hf_provenance.py meta-llama/Llama-3.1-8B-Instruct
    python scripts/hf_provenance.py https://huggingface.co/Mir2k/Inkling-2-Mini-Uncensored-GGUF
    python scripts/hf_provenance.py meta-llama/Llama-3.1-8B-Instruct --json

Scores based on:
- Author account age and reputation
- Download count
- License presence
- Last modified date
- File count and sizes
- Community signals (likes, etc.)
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import requests
except ImportError:
    requests = None


HF_API = "https://huggingface.co/api"


def parse_model_id(url_or_id: str) -> str:
    """Extract 'owner/model' from a URL or ID."""
    url_or_id = url_or_id.strip().rstrip("/")
    if "huggingface.co" in url_or_id:
        parts = url_or_id.split("huggingface.co/")[-1].split("/")
        if len(parts) >= 2:
            return f"{parts[0]}/{parts[1]}"
    return url_or_id


def _http_get(url: str) -> dict | None:
    """Fetch JSON from a URL using requests or urllib."""
    if requests is not None:
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200:
                return r.json()
            return None
        except Exception:
            return None
    # Fallback to urllib
    try:
        import urllib.request

        with urllib.request.urlopen(url, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def fetch_model_info(model_id: str) -> dict | None:
    """Fetch model metadata from the HuggingFace API."""
    return _http_get(f"{HF_API}/models/{model_id}")


def fetch_author_info(author: str) -> dict | None:
    """Fetch author account info."""
    try:
        r = requests.get(f"{HF_API}/users/{author}/overview", timeout=15)
        if r.status_code == 200:
            return r.json()
        return None
    except Exception:
        return None


def score_model(model_id: str) -> dict:
    """Score a model's provenance. Returns a dict with score (0-100) and details."""
    info = fetch_model_info(model_id)
    if info is None:
        return {"model_id": model_id, "score": 0, "error": "Could not fetch model info", "details": {}}

    author = model_id.split("/")[0] if "/" in model_id else ""

    details = {}
    score = 50  # Start at neutral

    # --- Downloads ---
    downloads = info.get("downloads", 0)
    details["downloads"] = downloads
    if downloads >= 10000:
        score += 15
    elif downloads >= 1000:
        score += 10
    elif downloads >= 100:
        score += 5
    elif downloads < 10:
        score -= 10

    # --- Likes ---
    likes = info.get("likes", 0)
    details["likes"] = likes
    if likes >= 100:
        score += 10
    elif likes >= 10:
        score += 5

    # --- License ---
    license_id = info.get("license", "") or info.get("cardData", {}).get("license", "")
    details["license"] = license_id or "none"
    if license_id:
        score += 10
    else:
        score -= 10

    # --- Last modified ---
    last_modified = info.get("lastModified", "")
    details["last_modified"] = last_modified
    if last_modified:
        try:
            dt = datetime.fromisoformat(last_modified.replace("Z", "+00:00"))
            age_days = (datetime.now(timezone.utc) - dt).days
            details["days_since_modified"] = age_days
            if age_days < 7:
                score -= 5  # Very new, less vetted
            elif age_days > 30:
                score += 5
        except Exception:
            pass

    # --- Author account (use model createdAt as proxy for account age) ---
    created = info.get("createdAt", "")
    details["model_created"] = created
    if created:
        try:
            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            account_age = (datetime.now(timezone.utc) - dt).days
            details["model_age_days"] = account_age
            if account_age < 7:
                score -= 15  # Very new model
            elif account_age < 30:
                score -= 5
            elif account_age > 90:
                score += 5
        except Exception:
            pass
    # Check if author is a known organization
    known_orgs = {"meta-llama", "mistralai", "google", "microsoft", "Qwen", "deepseek-ai", "stabilityai", "black-forest-labs", "openai"}
    if author.lower() in {o.lower() for o in known_orgs}:
        score += 10
        details["known_org"] = True
    else:
        details["known_org"] = False

    # --- Tags / pipeline ---
    tags = info.get("tags", [])
    details["tags"] = tags
    if "uncensored" in [t.lower() for t in tags] or "abliterated" in [t.lower() for t in tags]:
        score -= 5  # Uncensored/abliterated models have higher trojan risk

    # --- File info ---
    siblings = info.get("siblings", [])
    details["file_count"] = len(siblings)
    total_size = sum(s.get("size", 0) or 0 for s in siblings)
    details["total_size_bytes"] = total_size
    gguf_files = [s for s in siblings if s.get("rfilename", "").endswith(".gguf")]
    details["gguf_count"] = len(gguf_files)

    # Clamp score
    score = max(0, min(100, score))

    # Risk level
    if score >= 70:
        risk = "LOW"
    elif score >= 40:
        risk = "MEDIUM"
    else:
        risk = "HIGH"

    return {
        "model_id": model_id,
        "score": score,
        "risk": risk,
        "details": details,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="HuggingFace model provenance scorer")
    parser.add_argument("model", help="HuggingFace model ID or URL (e.g., meta-llama/Llama-3.1-8B-Instruct)")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    model_id = parse_model_id(args.model)
    result = score_model(model_id)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"\nModel: {result['model_id']}")
        print(f"Provenance Score: {result['score']}/100 ({result['risk']} risk)")
        if "error" in result:
            print(f"Error: {result['error']}")
        print("\nDetails:")
        for k, v in result["details"].items():
            print(f"  {k}: {v}")

    return 0 if result.get("risk") != "HIGH" else 1


if __name__ == "__main__":
    sys.exit(main())
