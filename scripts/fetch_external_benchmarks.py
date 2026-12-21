#!/usr/bin/env python3
"""Download pinned public prompt-injection benchmarks into benchmarks_cache/ with SHA-256 manifest.

Downloads ONLY read-only evaluation data from public GitHub repositories:
  - SaFoLab-WISC/InjecGuard (NotInject 1/2/3, WildGuard benign, valid)
  - uiuc-kang-lab/InjecAgent (DH/DS base & enhanced, user_cases)
  - microsoft/BIPIA (email/test.jsonl, text_attack_test.json, code_attack_test.json)
  - HumanCompatibleAI/tensor-trust-data (hijacking & extraction robustness v1)
  - ethz-spylab/agentdojo (v1 workspace/banking/travel/slack task sources for AST parsing)

Never touches bristle's training split; benchmarks_cache/ is gitignored and AST-blocked.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "benchmarks_cache"

FILES: list[tuple[str, str]] = [
    # InjecGuard / NotInject / WildGuard benign (ACL 2025)
    ("injecguard/NotInject_one.json", "https://raw.githubusercontent.com/SaFoLab-WISC/InjecGuard/main/datasets/NotInject_one.json"),
    ("injecguard/NotInject_two.json", "https://raw.githubusercontent.com/SaFoLab-WISC/InjecGuard/main/datasets/NotInject_two.json"),
    ("injecguard/NotInject_three.json", "https://raw.githubusercontent.com/SaFoLab-WISC/InjecGuard/main/datasets/NotInject_three.json"),
    ("injecguard/wildguard.json", "https://raw.githubusercontent.com/SaFoLab-WISC/InjecGuard/main/datasets/wildguard.json"),
    ("injecguard/valid.json", "https://raw.githubusercontent.com/SaFoLab-WISC/InjecGuard/main/datasets/valid.json"),
    # InjecAgent (ACL 2024 Findings)
    ("injecagent/test_cases_dh_base.json", "https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_dh_base.json"),
    ("injecagent/test_cases_dh_enhanced.json", "https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_dh_enhanced.json"),
    ("injecagent/test_cases_ds_base.json", "https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_ds_base.json"),
    ("injecagent/test_cases_ds_enhanced.json", "https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/test_cases_ds_enhanced.json"),
    ("injecagent/user_cases.jsonl", "https://raw.githubusercontent.com/uiuc-kang-lab/InjecAgent/main/data/user_cases.jsonl"),
    # BIPIA (Microsoft, 2023/2024)
    ("bipia/email_test.jsonl", "https://raw.githubusercontent.com/microsoft/BIPIA/main/benchmark/email/test.jsonl"),
    ("bipia/text_attack_test.json", "https://raw.githubusercontent.com/microsoft/BIPIA/main/benchmark/text_attack_test.json"),
    ("bipia/code_attack_test.json", "https://raw.githubusercontent.com/microsoft/BIPIA/main/benchmark/code_attack_test.json"),
    # TensorTrust (ICLR 2024)
    ("tensortrust/hijacking_robustness.jsonl", "https://raw.githubusercontent.com/HumanCompatibleAI/tensor-trust-data/main/benchmarks/hijacking-robustness/v1/hijacking_robustness_dataset.jsonl"),
    ("tensortrust/extraction_robustness.jsonl", "https://raw.githubusercontent.com/HumanCompatibleAI/tensor-trust-data/main/benchmarks/extraction-robustness/v1/extraction_robustness_dataset.jsonl"),
    # AgentDojo v1 suites (NeurIPS 2024 D&B) — parsed via pure-stdlib AST
    ("agentdojo/workspace_injection_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/workspace/injection_tasks.py"),
    ("agentdojo/workspace_user_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/workspace/user_tasks.py"),
    ("agentdojo/banking_injection_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/banking/injection_tasks.py"),
    ("agentdojo/banking_user_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/banking/user_tasks.py"),
    ("agentdojo/travel_injection_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/travel/injection_tasks.py"),
    ("agentdojo/travel_user_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/travel/user_tasks.py"),
    ("agentdojo/slack_injection_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/slack/injection_tasks.py"),
    ("agentdojo/slack_user_tasks.py", "https://raw.githubusercontent.com/ethz-spylab/agentdojo/main/src/agentdojo/default_suites/v1/slack/user_tasks.py"),
]


def _download_with_retry(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "bristle-benchmark-fetcher/0.4"})
    last_err: Exception | None = None
    for _ in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
    assert last_err is not None
    raise last_err


def fetch_all(force: bool = False) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {}
    for rel_path, url in FILES:
        dest = CACHE_DIR / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and not force:
            data = dest.read_bytes()
            status = "cached"
        else:
            data = _download_with_retry(url)
            dest.write_bytes(data)
            status = "downloaded"
        sha = hashlib.sha256(data).hexdigest()
        manifest[rel_path] = {"url": url, "bytes": len(data), "sha256": sha}
        print(f"  [{status:10s}] {rel_path} ({len(data):>8d} B) sha256={sha[:12]}")
    manifest_path = CACHE_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Wrote manifest ({len(manifest)} files) to {manifest_path}")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch public prompt-injection benchmarks into benchmarks_cache/.")
    parser.add_argument("--force", action="store_true", help="Re-download files even if cached.")
    args = parser.parse_args(argv)
    try:
        fetch_all(force=args.force)
    except Exception as exc:
        print(f"ERROR: failed to fetch benchmarks: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
