#!/usr/bin/env python3
"""Merge private node sources into a public Mihomo config, without changing either input."""
import argparse
import os
import tempfile
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent

def merge(base, private):
    allowed = {"proxies", "proxy-providers"}
    if not isinstance(private, dict) or set(private) - allowed:
        raise ValueError("providers.yaml may contain only proxies and proxy-providers")
    if not isinstance(private.get("proxies", []), list) or not isinstance(private.get("proxy-providers", {}), dict):
        raise ValueError("Invalid node source format")
    if not private.get("proxies") and not private.get("proxy-providers"):
        raise ValueError("Add at least one proxy or provider")
    paths = set()
    for name, provider in private.get("proxy-providers", {}).items():
        if not isinstance(provider, dict):
            raise ValueError(f"Invalid provider: {name}")
        if name in {g["name"] for g in base.get("proxy-groups", [])}:
            raise ValueError(f"Provider name conflicts with a policy group: {name}")
        url = provider.get("url", "")
        if provider.get("type") == "http" and (not isinstance(url, str) or not url or "example.com/replace-with" in url):
            raise ValueError(f"Fill subscription URL for {name}")
        path = provider.get("path")
        if path:
            normalized = os.path.normpath(path)
            if normalized in paths:
                raise ValueError(f"Duplicate provider path: {path}")
            paths.add(normalized)
    return {**base, **private}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base", type=Path, default=ROOT / "dist/linux.yaml")
    p.add_argument("--providers", "--subscriptions", dest="subscriptions", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.resolve() in {a.base.resolve(), a.subscriptions.resolve()}:
        p.error("Output must differ from both inputs")
    config = merge(yaml.safe_load(a.base.read_text(encoding="utf-8")),
                   yaml.safe_load(a.subscriptions.read_text(encoding="utf-8")))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=a.out.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)
            f.flush()
            os.replace(tmp, a.out)
        finally:
            tmp.unlink(missing_ok=True)
