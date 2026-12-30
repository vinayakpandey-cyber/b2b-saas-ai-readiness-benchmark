#!/usr/bin/env python3
"""Standalone, zero-dependency B2B SaaS AI Search Readiness auditor.

Checks a domain without JavaScript execution for:
  1. Homepage HTTP status and raw HTML word count
  2. Valid non-HTML /llms.txt deployment (rejects SPA HTML soft-404 fallbacks)
  3. Strict robots.txt User-agent parsing for major AI crawlers
  4. Contradiction detection (/llms.txt present while root AI bots are disallowed)
  5. JSON-LD extraction (@type inventory, SoftwareApplication, Organization, FAQPage, sameAs)

Usage:
  python audit_domain.py https://example.com
  python audit_domain.py https://example.com --json
  python audit_domain.py --csv domains.csv --out results.csv
  python audit_domain.py --self-test
"""

import argparse
import csv
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

TRACKED_AI_BOTS = [
    "gptbot",
    "oai-searchbot",
    "chatgpt-user",
    "claudebot",
    "anthropic-ai",
    "perplexitybot",
    "google-extended",
    "ccbot",
]

USER_AGENT = "Mozilla/5.0 (compatible; SaaSAIReadinessAuditor/1.0; +https://github.com/)"
JSONLD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


class TextExtractor(HTMLParser):
    """Extracts visible raw HTML words while skipping script, style, and noscript."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag.lower() in ("script", "style", "noscript", "svg"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("script", "style", "noscript", "svg") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            text = data.strip()
            if text:
                self.parts.append(text)


def normalize_origin(raw: str) -> Tuple[str, str]:
    cleaned = raw.strip()
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "https://" + cleaned
    parsed = urlparse(cleaned)
    domain = parsed.netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    scheme = parsed.scheme or "https"
    return domain, f"{scheme}://{parsed.netloc}"


def fetch_url(url: str, timeout: int = 12) -> Tuple[int, str, str]:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            status = int(resp.getcode() or 200)
            content_type = (resp.headers.get("Content-Type") or "").lower()
            body = resp.read(2_500_000).decode("utf-8", errors="ignore")
            return status, content_type, body
    except urllib.error.HTTPError as err:
        content_type = (err.headers.get("Content-Type") or "").lower() if err.headers else ""
        return int(err.code), content_type, ""
    except Exception:
        return 0, "", ""


def is_valid_llms_txt(status: int, content_type: str, body: str) -> bool:
    if status != 200:
        return False
    if "html" in content_type:
        return False
    trimmed = body.strip()
    if len(trimmed) < 40:
        return False
    head = trimmed[:300].lower()
    if head.startswith("<!doctype html") or head.startswith("<html") or "<head>" in head:
        return False
    return True


def parse_robots_txt(status: int, content_type: str, body: str) -> Dict[str, Any]:
    if status != 200 or "html" in content_type or not body.strip():
        return {
            "robots_valid": False,
            "robots_has_sitemap": False,
            "blocked_ai_bots": [],
        }

    head = body.strip()[:200].lower()
    if head.startswith("<!doctype html") or head.startswith("<html"):
        return {
            "robots_valid": False,
            "robots_has_sitemap": False,
            "blocked_ai_bots": [],
        }

    has_sitemap = False
    rules: Dict[str, List[str]] = {}
    current_agents: List[str] = []
    saw_directive = False

    for raw_line in body.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = [p.strip() for p in line.split(":", 1)]
        kl = key.lower()
        if kl == "sitemap":
            if val:
                has_sitemap = True
        elif kl == "user-agent":
            agent = val.lower()
            if saw_directive:
                current_agents = [agent]
                saw_directive = False
            else:
                current_agents.append(agent)
            rules.setdefault(agent, [])
        elif kl == "disallow":
            saw_directive = True
            for agent in current_agents:
                rules.setdefault(agent, []).append(val)
        elif kl == "allow":
            saw_directive = True

    blocked: List[str] = []
    for bot in TRACKED_AI_BOTS:
        if bot in rules:
            if any(d.strip() == "/" for d in rules[bot]):
                blocked.append(bot)
        elif "*" in rules:
            # Count wildcard root block only if bot is not explicitly allowed elsewhere
            if any(d.strip() == "/" for d in rules["*"]):
                blocked.append(bot)

    return {
        "robots_valid": True,
        "robots_has_sitemap": has_sitemap,
        "blocked_ai_bots": sorted(set(blocked)),
    }


def _walk_jsonld(node: Any, types: Set[str], same_as: Set[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _walk_jsonld(item, types, same_as)
        return
    if not isinstance(node, dict):
        return

    raw_type = node.get("@type")
    if isinstance(raw_type, str):
        types.add(raw_type)
    elif isinstance(raw_type, list):
        for t in raw_type:
            if isinstance(t, str):
                types.add(t)

    sa = node.get("sameAs")
    if isinstance(sa, str) and sa.strip():
        same_as.add(sa.strip())
    elif isinstance(sa, list):
        for s in sa:
            if isinstance(s, str) and s.strip():
                same_as.add(s.strip())

    for v in node.values():
        if isinstance(v, (dict, list)):
            _walk_jsonld(v, types, same_as)


def parse_homepage_html(html: str) -> Dict[str, Any]:
    if not html:
        return {
            "raw_html_words": 0,
            "jsonld_blocks": 0,
            "jsonld_types": [],
            "has_software_app_schema": False,
            "has_org_schema": False,
            "has_faq_schema": False,
            "same_as_count": 0,
        }

    extractor = TextExtractor()
    try:
        extractor.feed(html)
    except Exception:
        pass
    words = re.findall(r"\b\w+\b", " ".join(extractor.parts))

    valid_blocks = 0
    types: Set[str] = set()
    same_as: Set[str] = set()

    for match in JSONLD_RE.findall(html):
        raw = match.strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        valid_blocks += 1
        _walk_jsonld(data, types, same_as)

    types_lower = {t.lower() for t in types}
    return {
        "raw_html_words": len(words),
        "jsonld_blocks": valid_blocks,
        "jsonld_types": sorted(types),
        "has_software_app_schema": bool(
            types_lower & {"softwareapplication", "webapplication"}
        ),
        "has_org_schema": bool(
            types_lower & {"organization", "corporation", "professionalservice"}
        ),
        "has_faq_schema": "faqpage" in types_lower,
        "same_as_count": len(same_as),
    }


def audit_domain(raw_url: str, timeout: int = 12) -> Dict[str, Any]:
    domain, origin = normalize_origin(raw_url)
    h_status, _, h_body = fetch_url(origin + "/", timeout=timeout)
    r_status, r_ctype, r_body = fetch_url(origin + "/robots.txt", timeout=timeout)
    l_status, l_ctype, l_body = fetch_url(origin + "/llms.txt", timeout=timeout)

    robots = parse_robots_txt(r_status, r_ctype, r_body)
    llms_ok = is_valid_llms_txt(l_status, l_ctype, l_body)
    hp = parse_homepage_html(h_body if h_status == 200 else "")
    contradiction = bool(llms_ok and robots["blocked_ai_bots"])

    return {
        "domain": domain,
        "homepage_status": h_status,
        "robots_status": r_status,
        "robots_valid": robots["robots_valid"],
        "robots_has_sitemap": robots["robots_has_sitemap"],
        "blocked_ai_bots": ",".join(robots["blocked_ai_bots"]),
        "blocks_any_ai_bot": bool(robots["blocked_ai_bots"]),
        "has_llms_txt": llms_ok,
        "llms_robots_contradiction": contradiction,
        "jsonld_blocks": hp["jsonld_blocks"],
        "jsonld_types": ",".join(hp["jsonld_types"]),
        "has_software_app_schema": hp["has_software_app_schema"],
        "has_org_schema": hp["has_org_schema"],
        "has_faq_schema": hp["has_faq_schema"],
        "same_as_count": hp["same_as_count"],
        "raw_html_words": hp["raw_html_words"],
    }


def format_report(res: Dict[str, Any]) -> str:
    lines = [
        f"Domain: {res['domain']}",
        f"  Homepage HTTP status: {res['homepage_status']} (raw non-JS words: {res['raw_html_words']})",
        f"  robots.txt: HTTP {res['robots_status']} | valid={res['robots_valid']} | sitemap={res['robots_has_sitemap']}",
        f"  Blocked AI bots (root): {res['blocked_ai_bots'] or 'none'}",
        f"  Valid non-HTML /llms.txt: {res['has_llms_txt']}",
        f"  Contradiction (/llms.txt + blocked bots): {res['llms_robots_contradiction']}",
        f"  JSON-LD blocks: {res['jsonld_blocks']} | types={res['jsonld_types'] or 'none'}",
        f"  Organization={res['has_org_schema']} | SoftwareApp={res['has_software_app_schema']} | FAQPage={res['has_faq_schema']} | sameAs={res['same_as_count']}",
    ]
    return "\n".join(lines)


def run_self_test() -> int:
    # 1. Soft-404 SPA HTML returned at /llms.txt must be rejected
    spa_html = "<!DOCTYPE html><html><head><title>App</title></head><body>Root</body></html>"
    assert is_valid_llms_txt(200, "text/html; charset=utf-8", spa_html) is False
    assert is_valid_llms_txt(200, "text/plain", spa_html) is False
    valid_md = "# Acme\n\n> Cloud billing platform for mid-market SaaS teams.\n\n- [Docs](https://acme.example/docs)\n"
    assert is_valid_llms_txt(200, "text/plain; charset=utf-8", valid_md) is True

    # 2. Strict robots.txt User-agent block parsing
    robots_sample = (
        "User-agent: GPTBot\n"
        "User-agent: ClaudeBot\n"
        "Disallow: /\n\n"
        "User-agent: PerplexityBot\n"
        "Allow: /\n\n"
        "Sitemap: https://acme.example/sitemap.xml\n"
    )
    parsed_robots = parse_robots_txt(200, "text/plain", robots_sample)
    assert parsed_robots["robots_valid"] is True
    assert parsed_robots["robots_has_sitemap"] is True
    assert parsed_robots["blocked_ai_bots"] == ["claudebot", "gptbot"]

    # 3. JSON-LD extraction and @graph traversal
    html_sample = (
        "<html><head>"
        '<script type="application/ld+json">'
        '{"@context":"https://schema.org","@graph":['
        '{"@type":"Organization","name":"Acme","sameAs":["https://github.com/acme","https://www.linkedin.com/company/acme/"]},'
        '{"@type":"SoftwareApplication","name":"Acme Billing"},'
        '{"@type":"FAQPage","mainEntity":[]}'
        "]}"
        "</script>"
        "</head><body><h1>Acme Billing</h1><p>Usage metering for B2B SaaS.</p><script>var x=1;</script></body></html>"
    )
    hp = parse_homepage_html(html_sample)
    assert hp["jsonld_blocks"] == 1
    assert hp["has_org_schema"] is True
    assert hp["has_software_app_schema"] is True
    assert hp["has_faq_schema"] is True
    assert hp["same_as_count"] == 2
    assert hp["raw_html_words"] == 7

    # 4. Invalid JSON-LD block is ignored cleanly without crashing
    bad_html = '<html><head><script type="application/ld+json">{bad json</script></head><body>Hello world</body></html>'
    hp_bad = parse_homepage_html(bad_html)
    assert hp_bad["jsonld_blocks"] == 0
    assert hp_bad["raw_html_words"] == 2

    # 5. Contradiction flag logic
    contradiction = bool(
        is_valid_llms_txt(200, "text/plain", valid_md) and parsed_robots["blocked_ai_bots"]
    )
    assert contradiction is True

    print("PASS: All 5 offline self-tests passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit B2B SaaS domains for llms.txt, AI crawler robots.txt rules, and JSON-LD entity schema."
    )
    parser.add_argument("url", nargs="?", help="Single domain or URL to audit (e.g. https://example.com)")
    parser.add_argument("--json", action="store_true", help="Output JSON for single-domain mode")
    parser.add_argument("--csv", dest="csv_in", help="Input CSV with a 'domain' column for batch auditing")
    parser.add_argument("--out", dest="csv_out", default="audit_results.csv", help="Output CSV path for batch mode")
    parser.add_argument("--timeout", type=int, default=12, help="Per-request timeout in seconds (default: 12)")
    parser.add_argument("--self-test", action="store_true", help="Run offline unit tests and exit")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    if args.csv_in:
        rows: List[Dict[str, Any]] = []
        with open(args.csv_in, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            col = "domain" if reader.fieldnames and "domain" in reader.fieldnames else None
            if not col:
                print("Error: input CSV must contain a 'domain' column.", file=sys.stderr)
                return 2
            for row in reader:
                target = (row.get(col) or "").strip()
                if not target:
                    continue
                result = audit_domain(target, timeout=args.timeout)
                rows.append(result)
                print(format_report(result))
        if rows:
            with open(args.csv_out, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
            print(f"Wrote {len(rows)} rows to {args.csv_out}")
        return 0

    if not args.url:
        parser.print_help()
        return 1

    res = audit_domain(args.url, timeout=args.timeout)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(format_report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
