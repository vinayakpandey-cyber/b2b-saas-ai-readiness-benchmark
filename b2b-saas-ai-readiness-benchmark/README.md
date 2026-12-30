# B2B SaaS AI Search Readiness Benchmark (N = 100) + Auditor CLI

Open empirical dataset (CC BY 4.0) and zero-dependency Python 3 audit script (MIT) measuring how **100 active, independent mid-market B2B SaaS websites** configure `/llms.txt`, AI crawler `robots.txt` directives, raw non-JavaScript HTML, and homepage JSON-LD entity schema.

- **Study 1 (Homepage AI Readiness, Dec 23, 2026):** https://sterlingcite.com/blog/100-b2b-saas-ai-readiness-study-2027.html · [`data/b2b-saas-ai-readiness-100-2026.csv`](data/b2b-saas-ai-readiness-100-2026.csv)
- **Study 2 (Pricing, Comparison & Bot-Split, Dec 29, 2026 — 500 endpoints & 60,546 sitemap URLs):** https://sterlingcite.com/blog/2027-b2b-saas-pricing-comparison-ai-audit.html · [`data/b2b-saas-pricing-comparison-bot-split-100-2026.csv`](data/b2b-saas-pricing-comparison-bot-split-100-2026.csv)
- **Standalone CLI:** [`audit_domain.py`](audit_domain.py) (Python 3.8+, standard library only)

> **Honest caveat on `llms.txt`:** This benchmark tracks `/llms.txt` adoption because teams are actively shipping it, not because it is a confirmed Google Search ranking signal. Major search engines have not confirmed `llms.txt` as a direct ranking lever. The more durable gap we observed is foundational entity markup and conflicting crawler rules.

---

## Headline Findings (N = 100)

Out of 100 audited domains: **95 homepages returned HTTP 200** to non-browser automated HTTPS requests, and **92 returned valid non-HTML `robots.txt` files**.

| Check | Result | Share | Notes |
| :--- | :---: | :---: | :--- |
| Valid non-HTML `/llms.txt` | 74 / 100 | **74.0%** | SPA HTML soft-404 catch-alls explicitly excluded |
| Missing `SoftwareApplication` / `WebApplication` JSON-LD | 56 / 95 | **58.9%** | Only 39 / 95 declare software product schema |
| Zero `sameAs` external entity links | 19 / 95 | **20.0%** | No link to LinkedIn, GitHub, G2, or Crunchbase |
| Zero valid JSON-LD blocks on homepage | 13 / 95 | **13.7%** | No structured entity declaration on root URL |
| Missing `FAQPage` JSON-LD | 74 / 95 | **77.9%** | 21 / 95 declare `FAQPage` |
| Explicit root `Disallow: /` for AI bots in `robots.txt` | 4 / 92 | **4.3%** | **3 of those 4** also publish `/llms.txt` |
| Explicit `PerplexityBot` block in `robots.txt` | 0 / 92 | **0.0%** | Edge/WAF HTTP 403/429 challenges still occur |
| `Sitemap:` declared in `robots.txt` | 88 / 92 | **95.7%** | 4 valid `robots.txt` files omit a sitemap pointer |

### Three Notable Production Bugs Observed
1. **`/llms.txt` vs. `robots.txt` contradiction (3 domains):** `rillet.com`, `unthread.io`, and `usergems.com` all publish a valid `/llms.txt` while disallowing `GPTBot`, `ClaudeBot`, and `Google-Extended` at the root in `robots.txt` (typical drift between marketing shipping `/llms.txt` and security maintaining legacy bot blocks). A fourth domain, `getlago.com`, ships `/llms.txt` while disallowing `ccbot`.
2. **Automated retrieval blocks on public homepages:** `sprinto.com` (HTTP 403 on homepage, 200 on `robots.txt`), `madkudu.com` (HTTP 403 on both), and `ravio.com` (HTTP 429 on both) blocked a single unauthenticated HTTPS fetch.
3. **Entity schema omissions:** `dreamdata.io` served `LocalBusiness` JSON-LD on a B2B SaaS homepage (with 245 raw HTML words), while `buildwithfern.com` exposed 74,257 raw HTML words with zero JSON-LD blocks.

---

## Study 2 Headline Findings — Pricing, Comparison & AI Bot-Split (Dec 29, 2026)

Auditing **5 live commercial surfaces across the same 100 domains** (500 primary endpoints plus **60,546 URLs across 88 live XML sitemaps**) surfaces deeper commercial gaps than homepage markup alone:

| Check | Result | Share | Notes |
| :--- | :---: | :---: | :--- |
| `/pricing` exposes zero currency prices in raw HTML | 31 / 77 | **40.3%** | Reachable HTTP 200 `/pricing` pages (median 1,341 raw words) |
| `/pricing` contact-sales-only gating | 22 / 77 | **28.6%** | No visible numeric price floor |
| Missing `Offer` / `Product` JSON-LD on `/pricing` | 66 / 77 | **85.7%** | Only 9 / 77 (11.7%) pair numeric prices with Offer schema |
| Top 18 comparison builders (`31+` URLs each) | 1,079 / 1,994 | **54.1%** | Share of all shortlist/comparison URLs (led by Abacum 121, Knock 121, WorkOS 114) |
| RFC 9309 Smart Split (`robots.txt`) | 3 / 100 | **3.0%** | Blocks training bots while allowing live search (Lago, Unthread, UserGems) |
| Live AI search bots blocked in `robots.txt` | 0 / 100 | **0.0%** | Explicit live blocks occur at WAF layer (`sprinto.com` 403, `ravio.com` 429) |
| 2027 Frontier Trifecta (`Content-Signal` + `text/markdown` + `/llms-full.txt`) | 4 / 100 | **4.0%** | Lago, Nue, Anecdotes, and Plain |

---

## Breakdown by B2B SaaS Vertical

| B2B SaaS Vertical | Sample (200 OK) | Valid `/llms.txt` | `SoftwareApplication` Schema | Zero JSON-LD |
| :--- | :---: | :---: | :---: | :---: |
| Billing, Metering & RevRec | 10 (9) | 70% (7/10) | 44% (4/9) | 1 / 9 |
| RevOps, CPQ & Deal Execution | 13 (12) | 85% (11/13) | 42% (5/12) | 2 / 12 |
| FinOps, FP&A & Accounting | 8 (8) | 88% (7/8) | 62% (5/8) | 1 / 8 |
| Security, GRC & Compliance | 10 (9) | 60% (6/10) | 33% (3/9) | 1 / 9 |
| DevTools, Auth & API Infra | 14 (14) | 86% (12/14) | 43% (6/14) | 4 / 14 |
| Onboarding & Customer Success | 10 (10) | 40% (4/10) | 40% (4/10) | 1 / 10 |
| B2B Support & CX | 9 (9) | 89% (8/9) | 33% (3/9) | 0 / 9 |
| GTM Intelligence & Attribution | 10 (9) | 60% (6/10) | 56% (5/9) | 1 / 9 |
| HRTech & Unified APIs | 9 (8) | 89% (8/9) | 25% (2/8) | 1 / 8 |
| CLM & SaaS Procurement | 7 (7) | 71% (5/7) | 29% (2/7) | 1 / 7 |

---

## Run the Auditor on Your Own Domain

Requires only Python 3.8+ (zero external packages).

```bash
# Audit one domain (human-readable output)
python audit_domain.py https://yourdomain.com

# Machine-readable JSON output
python audit_domain.py https://yourdomain.com --json

# Batch audit a CSV containing a 'domain' column
python audit_domain.py --csv domains.csv --out results.csv

# Run offline unit tests
python audit_domain.py --self-test
```

---

## Methodology & Limitations

- **Fetch profile:** Single HTTPS request per path (`/`, `/robots.txt`, `/llms.txt`) without JavaScript execution, matching lightweight non-browser fetchers and retrieval parsers.
- **SPA soft-404 rejection:** A `/llms.txt` response is counted only if HTTP status is `200`, `Content-Type` does not contain `html`, body length is at least 40 characters, and the first 300 characters do not start with HTML markup.
- **Strict `robots.txt` parsing:** Groups contiguous `User-agent:` directives and flags root-level `Disallow: /` across `GPTBot`, `OAI-SearchBot`, `ChatGPT-User`, `ClaudeBot`, `anthropic-ai`, `PerplexityBot`, `Google-Extended`, and `CCBot`.
- **Homepage scope:** JSON-LD checks inspect the root homepage only. Some products deploy `SoftwareApplication` or `FAQPage` markup exclusively on subpages (`/pricing`, `/product`, `/docs`).
- **Privacy:** The public CSV contains zero personal contact details or email addresses.

---

## License & Citation

- **Code (`audit_domain.py`):** MIT License
- **Dataset (`data/b2b-saas-ai-readiness-100-2026.csv`):** CC BY 4.0

If you cite or republish either dataset, please link back to the original studies:

> Sterling Cite (2026). *2027 B2B SaaS AI Search Readiness Study (N=100)*. Audited December 23, 2026. CC BY 4.0. https://sterlingcite.com/blog/100-b2b-saas-ai-readiness-study-2027.html
>
> Sterling Cite (2026). *2027 B2B SaaS Pricing, Comparison & AI Bot-Split Study (N=100, 60,546 URLs)*. Audited December 29, 2026. CC BY 4.0. https://sterlingcite.com/blog/2027-b2b-saas-pricing-comparison-ai-audit.html
