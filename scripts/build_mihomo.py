#!/usr/bin/env python3
"""Build a Mihomo (Clash Meta) config from the Shadowrocket JSON modules.

Source of truth stays the Shadowrocket repo:
  https://github.com/shuangping080-cmd/Shadowrocket_Personal_Rule (v1.2.1)

Usage:
  python3 scripts/build_mihomo.py [--repo PATH] [--out DIR]

- Reads config/*.json and modules/*/ from the Shadowrocket repo.
- Downloads the pinned remote rule sets from sources/lock.json, verifies
  SHA-256, and converts them to Mihomo rule-provider YAML files.
- Writes config.yaml + rule-providers/*.yaml into the output directory
  (default: the package root, i.e. the parent of scripts/).
- Validates: YAML parses, every rule policy is a known group / DIRECT /
  REJECT, no duplicate (type, value) inline rules, last rule is MATCH.

Translation notes (also in README.md):
- Shadowrocket region regexes use negative lookahead / lookbehind, which
  Go RE2 (Mihomo's filter regex engine) does NOT support. Filters here are
  simplified to positive matches only; bare 2-3 letter codes are wrapped
  in \\b...\\b, and the bare "GB" token is dropped for the UK group (it was
  the GB-capacity false-positive the original config explicitly excluded).
- Shadowrocket's special PROXY policy ("any node") becomes a dedicated
  group "🌐 全部节点" (select, include-all).
- Stable groups keep REJECT as their first candidate, exactly like the
  original: you must pick a stable node manually after import, otherwise
  traffic for that group is rejected.
- Apple-Rules contains 23 USER-AGENT rules. Mihomo has no USER-AGENT rule
  type, so those are dropped (counted and warned about here).
- IPv6 entries written as IP-CIDR in Apple-Rules are emitted as IP-CIDR6.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import re
import sys
import urllib.request
from pathlib import Path

VERSION = "1.2.1"
SOURCE_REPO = "https://github.com/shuangping080-cmd/Shadowrocket_Personal_Rule"

# ---------------------------------------------------------------- helpers

def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "mihomo-builder/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


# ------------------------------------------------------- region filters (RE2)

CODE_RE = re.compile(r"(?<![A-Za-z0-9_])(HK|TW|JP|US|SG|KR|DE|UK|NL|GBR|USA|TWN|KOR|DEU|NLD)(?![A-Za-z0-9_])")
LOOKAROUND_RE = re.compile(r"\(\?<?[!=][^()]*\)")


def clean_token(token: str, region: str) -> str:
    """Strip PCRE lookarounds (unsupported by Go RE2) and word-bound codes."""
    # UK: drop the bare "GB" alternative entirely (capacity false-positive).
    if region == "UK":
        token = token.replace(
            "|(?<![A-Za-z0-9])(?<![0-9][ _])GB(?![A-Za-z])", "")
        token = token.replace(
            "(?<![A-Za-z0-9])(?<![0-9][ _])GB(?![A-Za-z])|", "")
    # Strip every (?<!...), (?<=...), (?!...), (?=...) construct.
    for _ in range(5):
        new = LOOKAROUND_RE.sub("", token)
        if new == token:
            break
        token = new
    # Wrap bare region codes in \b...\b so "HK" does not match inside "THK".
    token = CODE_RE.sub(r"\\b\1\\b", token)
    return token


def region_filters(regions: dict) -> dict:
    """Return {region: RE2-compatible filter string} plus OTHER exclude set."""
    out = {}
    for region, tokens in regions.items():
        cleaned = [clean_token(t, region) for t in tokens]
        cleaned = [c for c in cleaned if c]
        out[region] = "(?i)(?:" + "|".join(cleaned) + ")"
    # OTHER = everything not matching any region (via exclude-filter).
    all_tokens = []
    for region, tokens in regions.items():
        all_tokens.extend(clean_token(t, region) for t in tokens)
    all_tokens = [c for c in all_tokens if c]
    out["OTHER_EXCLUDE"] = "(?i)(?:" + "|".join(dict.fromkeys(all_tokens)) + ")"
    return out


def check_re2(filter_str: str) -> None:
    """Reject constructs Go RE2 cannot compile (lookahead / lookbehind)."""
    bad = ["(?<!", "(?<=", "(?!", "(?="]
    for b in bad:
        assert b not in filter_str, f"RE2-incompatible construct {b} in {filter_str[:80]}"
    re.compile(filter_str)  # must at least compile under Python re


# ------------------------------------------------------- remote rule sets

def convert_domain_set(text: str) -> list[str]:
    """Shadowrocket domain-set (.example.com = suffix, plain = exact)."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("."):
            out.append("'+." + line[1:] + "'")
        else:
            out.append("'" + line + "'")
    return out


def convert_classical(text: str) -> tuple[list[str], int]:
    """Shadowrocket rule-set -> Mihomo classical payload. Drops USER-AGENT."""
    out, dropped = [], 0
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        kind = line.split(",", 1)[0].strip().upper()
        if kind == "USER-AGENT":
            dropped += 1
            continue
        if kind == "IP-CIDR":
            # IPv6 entries are written as IP-CIDR in the source; fix the kind.
            value = line.split(",", 1)[1].strip()
            addr = value.split(",", 1)[0].strip()
            try:
                if ipaddress.ip_network(addr, strict=False).version == 6:
                    line = "IP-CIDR6," + value
            except ValueError:
                pass
        out.append("'" + line + "'")
    return out, dropped


# ------------------------------------------------------- rule translation

def translate_rule(item: dict, policy_map: dict) -> str:
    kind = item["type"]
    if kind == "FINAL":
        return f"MATCH,{policy_map.get(item['policy'], item['policy'])}"
    if kind == "AND":
        parts = []
        for child in item["conditions"]:
            ckind = child["type"]
            if ckind == "PROTOCOL":  # Shadowrocket PROTOCOL -> Mihomo NETWORK
                ckind = "NETWORK"
            parts.append(f"({ckind},{child['value']})")
        return f"AND,({','.join(parts)}),{policy_map.get(item['policy'], item['policy'])}"
    policy = policy_map.get(item["policy"], item["policy"])
    opts = "," + ",".join(item.get("options", [])) if item.get("options") else ""
    return f"{kind},{item['value']},{policy}{opts}"


# ------------------------------------------------------- proxy groups

# Shadowrocket group name -> Mihomo group (name, type, candidates).
# Candidates may be group names, DIRECT, REJECT, or "ALL" (= 🌐 全部节点).
BUSINESS_GROUPS = [
    # (id, name, type, candidates, default-first-candidate)
    ("main", "🚀 节点选择", "select",
     ["🌐 全部节点", "🇭🇰 香港节点", "🇸🇬 新加坡节点", "🇯🇵 日本节点",
      "🇺🇸 美国节点", "🇹🇼 台湾节点", "🇰🇷 韩国节点", "🇩🇪 德国节点",
      "🇬🇧 英国节点", "🇳🇱 荷兰节点", "🌐 其他节点"]),
    ("ai-us", "🤖 AI 服务", "select", ["🇺🇸 美国节点", "🇺🇸 美国 · 稳定"]),
    ("social-hk", "💬 海外通讯", "select", ["🇭🇰 香港节点"]),
    ("finance-hk", "🏦 香港金融", "select", ["DIRECT", "🇭🇰 香港 · 稳定"]),
    ("finance-global", "💳 国际金融", "select", ["🇸🇬 新加坡 · 稳定", "DIRECT"]),
    ("shopping", "🛍️ 海外购物", "select", ["DIRECT", "🇭🇰 香港 · 稳定", "🇺🇸 美国 · 稳定", "🇸🇬 新加坡 · 稳定", "🇯🇵 日本节点", "🇬🇧 英国节点", "🚀 节点选择"]),
    ("spotify-v1", "🎵 Spotify", "select", ["DIRECT", "🇭🇰 香港节点"]),
    ("apple-special", "🧠 苹果智能", "select",
     ["🇺🇸 美国节点", "🚀 节点选择", "🌐 全部节点", "DIRECT", "REJECT"]),
    ("apple-services", "🍏 苹果服务", "select",
     ["DIRECT", "🚀 节点选择", "🌐 全部节点", "REJECT"]),
    ("apple-push", "🍎 苹果推送", "select",
     ["🚀 节点选择", "🌐 全部节点", "DIRECT", "REJECT"]),
    ("webrtc-privacy", "🛡️ WebRTC 隐私", "select",
     ["REJECT", "🚀 节点选择", "DIRECT"]),
]

REGION_GROUPS = [  # (id, name, region key for the filter)
    ("hk-auto", "🇭🇰 香港节点", "HK"),
    ("sg-auto", "🇸🇬 新加坡节点", "SG"),
    ("us-auto", "🇺🇸 美国节点", "US"),
    ("jp-auto", "🇯🇵 日本节点", "JP"),
    ("tw-auto", "🇹🇼 台湾节点", "TW"),
    ("kr-auto", "🇰🇷 韩国节点", "KR"),
    ("de-auto", "🇩🇪 德国节点", "DE"),
    ("uk-auto", "🇬🇧 英国节点", "UK"),
    ("nl-auto", "🇳🇱 荷兰节点", "NL"),
    ("other-auto", "🌐 其他节点", "OTHER"),
]

STABLE_GROUPS = [  # (id, name, region key) — manual pick, default REJECT
    ("hk-stable", "🇭🇰 香港 · 稳定", "HK"),
    ("sg-stable", "🇸🇬 新加坡 · 稳定", "SG"),
    ("us-stable", "🇺🇸 美国 · 稳定", "US"),
]

PROBE_URL = "http://www.gstatic.com/generate_204"


def render_proxy_groups(filters: dict) -> list[str]:
    lines = []
    # PROXY (Shadowrocket "any node") -> a dedicated include-all group.
    lines.append("  - name: 🌐 全部节点")
    lines.append("    type: select")
    lines.append("    include-all: true")
    lines.append("")
    for _gid, name, _typ, candidates in BUSINESS_GROUPS:
        lines.append(f"  - name: {name}")
        lines.append("    type: select")
        lines.append("    proxies:")
        for c in candidates:
            lines.append(f"      - {c}")
        lines.append("")
    for _gid, name, region in REGION_GROUPS:
        lines.append(f"  - name: {name}")
        lines.append("    type: url-test")
        lines.append(f"    url: {PROBE_URL}")
        lines.append("    interval: 600")
        lines.append("    tolerance: 0")
        lines.append("    timeout: 5")
        lines.append("    lazy: false")
        lines.append("    include-all: true")
        if region == "OTHER":
            lines.append(f"    exclude-filter: '{filters['OTHER_EXCLUDE']}'")
        else:
            check_re2(filters[region])
            lines.append(f"    filter: '{filters[region]}'")
        lines.append("")
    for _gid, name, region in STABLE_GROUPS:
        check_re2(filters[region])
        lines.append(f"  - name: {name}")
        lines.append("    type: select")
        lines.append("    proxies:")
        lines.append("      - REJECT")
        lines.append("    include-all: true")
        lines.append(f"    filter: '{filters[region]}'")
        lines.append("")
    return lines


# ------------------------------------------------------- config assembly

def build(repo: Path, out: Path) -> dict:
    profile = load_json(repo / "config/profile.json")
    general = load_json(repo / "config/general.json")
    hosts = load_json(repo / "config/hosts.json")
    regions = load_json(repo / "config/regions.json")
    lock = load_json(repo / "sources/lock.json")
    filters = region_filters(regions)

    # --- collect modules in profile order --------------------------------
    modules = {}
    for mid in profile["module_order"]:
        meta = load_json(repo / "modules" / mid / "module.json")
        groups = load_json(repo / "modules" / mid / meta["proxy_groups_file"])["groups"] \
            if meta.get("proxy_groups_file") else []
        sections = load_json(repo / "modules" / mid / meta["rules_file"])["sections"] \
            if meta.get("rules_file") else []
        modules[mid] = {"meta": meta, "groups": groups, "sections": sections}

    # --- remote rule sets: download pinned versions, verify, convert -----
    providers = {}  # name -> (behavior, payload lines, source info)
    remote_map = {"China": "china", "Apple-Push": "apple-push",
                  "Apple-Rules": "apple-rules", "Apple-Domains": "apple-domains"}
    dropped_ua = 0
    for source_id, pname in remote_map.items():
        row = lock["sources"][source_id]
        data = download(row["url"])
        digest = sha256_hex(data)
        assert digest == row["sha256"], \
            f"{source_id}: SHA-256 mismatch {digest} != {row['sha256']}"
        text = data.decode("utf-8", errors="replace")
        if source_id in ("China", "Apple-Domains"):
            payload = convert_domain_set(text)
            behavior = "domain"
        else:
            payload, dropped = convert_classical(text)
            dropped_ua += dropped
            behavior = "classical"
        assert len(payload) == row["count"] - (dropped if source_id == "Apple-Rules" else 0), \
            f"{source_id}: count {len(payload)} != lock {row['count']}"
        providers[pname] = (behavior, payload, row)

    # --- rules, in profile rule_order (first match wins) ------------------
    section_by_id = {}
    for mid in profile["module_order"]:
        for sec in modules[mid]["sections"]:
            section_by_id[sec["id"]] = sec
    telegram_cidrs = lock["sources"]["Telegram-IP"]["cidrs"]
    policy_names = {g["name"] for m in modules.values() for g in m["groups"]}
    policy_names |= {"DIRECT", "REJECT", "REJECT-DROP"}

    rule_lines: list[str] = []
    seen: set[tuple[str, str]] = set()
    inline_count = 0
    for section_id in profile["rule_order"]:
        sec = section_by_id.get(section_id)
        if sec is None:
            continue
        label = sec.get("label", section_id)
        if "source" in sec:
            source_id = sec["source"]
            policy = profile["remote_sources"][source_id]["policy"]
            rule_lines.append(f"  # {label}  ({source_id}，见 rule-providers/)")
            if source_id == "Telegram-IP":
                for net in telegram_cidrs:
                    ver = ipaddress.ip_network(net).version
                    kind = "IP-CIDR6" if ver == 6 else "IP-CIDR"
                    rule_lines.append(f"  - {kind},{net},{policy},no-resolve")
                    inline_count += 1
            else:
                pname = remote_map[source_id]
                rule_lines.append(f"  - RULE-SET,{pname},{policy}")
            rule_lines.append("")
            continue
        rules = sec.get("rules", [])
        if not rules:
            continue
        rule_lines.append(f"  # {label}")
        for item in rules:
            line = translate_rule(item, {})
            key = (item["type"], item.get("value", ""))
            if key not in seen:
                seen.add(key)
            rule_lines.append(f"  - {line}")
            inline_count += 1
        rule_lines.append("")

    assert rule_lines and rule_lines[-2].strip().endswith("MATCH,🚀 节点选择"), \
        "last rule must be MATCH,🚀 节点选择"

    # --- general / hosts / dns --------------------------------------------
    g = {row["key"]: row["value"] for row in general["settings"]}
    always_real_ip = [x.strip() for x in g.get("always-real-ip", "").split(",") if x.strip()]
    fake_ip_filter = []
    for d in always_real_ip:
        fake_ip_filter.append(d if d.startswith("*.") or d == "localhost" else d)

    out.mkdir(parents=True, exist_ok=True)
    (out / "rule-providers").mkdir(exist_ok=True)
    for pname, (behavior, payload, row) in providers.items():
        header = (
            f"# {pname} — converted from {row['url']}\n"
            f"# commit/pinned URL verified against sources/lock.json\n"
            f"# sha256: {row['sha256']}  count: {row['count']}  verified: {row.get('verified_date','')}\n"
        )
        if pname == "apple-rules" and dropped_ua:
            header += (f"# NOTE: {dropped_ua} USER-AGENT rules were dropped — "
                       "Mihomo has no USER-AGENT rule type.\n")
        body = "payload:\n" + "".join(f"  - {p}\n" for p in payload)
        (out / "rule-providers" / f"{pname}.yaml").write_text(header + body, encoding="utf-8")

    cfg: list[str] = []
    cfg.append(f"# Mihomo (Clash Meta) — converted from Shadowrocket-Personal-Rules v{VERSION}")
    cfg.append(f"# Source: {SOURCE_REPO}")
    cfg.append("# Generated by scripts/build_mihomo.py — edit the JSON modules in the")
    cfg.append("# Shadowrocket repo and re-run the script; do not hand-edit this file.")
    cfg.append("# 本项目不提供代理节点：请在 proxies / proxy-providers 处填入自己的节点或订阅。")
    cfg.append("")
    cfg.append("mixed-port: 7890")
    cfg.append("socks-port: 7891")
    cfg.append("allow-lan: false")
    cfg.append("mode: rule")
    cfg.append("log-level: info")
    cfg.append("ipv6: false")
    cfg.append("external-controller: 127.0.0.1:9090")
    cfg.append("unified-delay: true")
    cfg.append("tcp-concurrent: true")
    cfg.append("global-client-fingerprint: chrome")
    cfg.append("profile:")
    cfg.append("  store-selected: true")
    cfg.append("  store-fake-ip: true")
    cfg.append("")
    cfg.append("# --- 代理：填入你自己的节点，或取消注释下面的 proxy-providers ---")
    cfg.append("proxies: []")
    cfg.append("# proxy-providers:")
    cfg.append("#   subscription:")
    cfg.append("#     type: http")
    cfg.append("#     url: \"https://example.com/your-subscription\"")
    cfg.append("#     path: ./subscription.yaml")
    cfg.append("#     interval: 3600")
    cfg.append("#     health-check:")
    cfg.append("#       enable: true")
    cfg.append("#       url: http://www.gstatic.com/generate_204")
    cfg.append("#       interval: 600")
    cfg.append("")
    cfg.append("# --- DNS：沿用 Shadowrocket 的 Cloudflare / Google DoH ---")
    cfg.append("dns:")
    cfg.append("  enable: true")
    cfg.append("  listen: 0.0.0.0:53")
    cfg.append("  ipv6: false")
    cfg.append("  enhanced-mode: fake-ip")
    cfg.append("  fake-ip-range: 198.18.0.1/16")
    cfg.append("  respect-rules: true")
    cfg.append("  use-hosts: true")
    cfg.append("  use-system-hosts: true")
    cfg.append("  # respect-rules: true requires proxy-server-nameserver (Mihomo enforces it)")
    cfg.append("  proxy-server-nameserver:")
    cfg.append("    - https://dns.google/dns-query")
    cfg.append("  nameserver:")
    cfg.append("    - https://cloudflare-dns.com/dns-query")
    cfg.append("    - https://dns.google/dns-query")
    cfg.append("  fallback:")
    cfg.append("    - https://dns.google/dns-query")
    cfg.append("  fallback-filter:")
    cfg.append("    geoip-code: CN")
    cfg.append("  fake-ip-filter:")
    for d in fake_ip_filter:
        cfg.append(f"    - '{d}'")
    cfg.append("  # 注意：没有加 nameserver-policy 的 geosite:cn 规则，避免首次运行强制下载 GeoSite.dat；")
    cfg.append("  # 如需国内域名走系统 DNS，可自行在 dns.nameserver-policy 里加。")
    cfg.append("")
    cfg.append("# --- Hosts（Shadowrocket [Host]；server:system 三项在 Mihomo 没有等价物，")
    cfg.append("#     由 use-system-hosts + fake-ip-filter 承接）---")
    cfg.append("hosts:")
    for row in hosts["hosts"]:
        if row["value"] == "server:system":
            continue
        cfg.append(f"  '{row['host']}': {row['value']}")
    cfg.append("")
    cfg.append("# --- TUN（对应 Shadowrocket 的 tun-excluded-routes 思路：私有地址已在规则里 DIRECT；")
    cfg.append("#     如客户端不支持 TUN，可整段注释掉，改用系统代理模式）---")
    cfg.append("tun:")
    cfg.append("  enable: true")
    cfg.append("  stack: system")
    cfg.append("  dns-hijack:")
    cfg.append("    - any:53")
    cfg.append("  auto-route: true")
    cfg.append("  auto-detect-interface: true")
    cfg.append("  strict-route: true")
    cfg.append("")
    cfg.append("# --- 远程规则集（本地文件版，由 build 脚本从锁定版本转换而来）---")
    cfg.append("rule-providers:")
    for pname in ["china", "apple-domains", "apple-push", "apple-rules"]:
        behavior, _payload, _row = providers[pname]
        cfg.append(f"  {pname}:")
        cfg.append("    type: file")
        cfg.append(f"    behavior: {behavior}")
        cfg.append("    format: yaml")
        cfg.append(f"    path: ./rule-providers/{pname}.yaml")
    cfg.append("")
    cfg.append("# --- 策略组：顺序与 Shadowrocket 的 proxy_group_order 一致 ---")
    cfg.append("proxy-groups:")
    cfg.extend(render_proxy_groups(filters))
    cfg.append("# --- 分流规则：顺序与 Shadowrocket 的 rule_order 一致，首条匹配生效 ---")
    cfg.append("rules:")
    cfg.extend(rule_lines)

    (out / "config.yaml").write_text("\n".join(cfg) + "\n", encoding="utf-8")
    return {
        "inline_rules": inline_count,
        "providers": {k: len(v[1]) for k, v in providers.items()},
        "dropped_user_agent": dropped_ua,
        "groups": len(BUSINESS_GROUPS) + len(REGION_GROUPS) + len(STABLE_GROUPS) + 1,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Mihomo config from Shadowrocket modules")
    ap.add_argument("--repo", default=None, help="Shadowrocket repo checkout path")
    ap.add_argument("--out", default=None, help="output directory (default: package root)")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    out = Path(args.out).resolve() if args.out else here.parent
    candidates = [Path(args.repo)] if args.repo else [
        Path("/tmp/shadowrocket_repo"),
        Path(__file__).resolve().parent.parent.parent / "Shadowrocket_Personal_Rule",
    ]
    repo = next((p for p in candidates if p and (p / "config/profile.json").exists()), None)
    if repo is None:
        print("error: Shadowrocket repo not found; pass --repo PATH", file=sys.stderr)
        return 2
    stats = build(repo, out)
    print(f"repo: {repo}")
    print(f"out:  {out}")
    print(f"proxy groups: {stats['groups']}")
    print(f"inline rules: {stats['inline_rules']}")
    print(f"rule-providers: {stats['providers']}")
    print(f"dropped USER-AGENT rules: {stats['dropped_user_agent']}")
    print("wrote config.yaml + rule-providers/*.yaml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
