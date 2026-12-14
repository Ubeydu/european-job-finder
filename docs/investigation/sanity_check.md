# Phase 0 — corpus sanity glance

_Source: `research/filtered_crawl/per_job`_

## Record health

| Metric | Count | % of total |
|---|---:|---:|
| Total `.json` files | 22,516 | 100.0% |
| Parsed successfully | 22,516 | 100.0% |
| Parse errors | 0 | 0.0% |
| Null records (JSON null) | 13 | 0.1% |
| **Valid job records** | **22,503** | **99.9%** |

| Description metric | Count | % of valid |
|---|---:|---:|
| With description text | 22,464 | 99.8% |
| Empty description | 39 | 0.2% |

## Description length distribution (chars, non-empty only)

| Stat | Value |
|---|---:|
| count | 22,464 |
| min | 1 |
| p50 | 2,818 |
| p75 | 4,270 |
| p90 | 5,829 |
| p99 | 139,432 |
| max | 267,782 |
| mean | 5,087 |

**Outliers (≥ 140,000 chars):** 144

## Top 10 longest descriptions

| Job ID | Chars | Title | Organization |
|---:|---:|---|---|
| 76170442 | 267,782 | Merchant Sales Manager - Retail Media (m\|w\|d) | Axel Springer SE |
| 76170440 | 267,333 | (Senior) Software Engineer - Kotlin, Java, AWS (m\|w\|d) | Axel Springer SE |
| 76170441 | 164,766 | Senior Backend Engineer [Node.js] | Axel Springer SE |
| 63275413 | 143,178 | Duales Studium 2026: Informatik oder Elektro- und Informationstechnik  | Infineon Technologies |
| 74025719 | 142,484 | Director Program Management for High Voltage Power Semiconductors (f/m | Infineon Technologies |
| 73590184 | 142,301 | Senior Manager Content Processes and Governance (f/m/div) | Infineon Technologies |
| 72651846 | 142,094 | Senior Staff Product Definition Engineer AI Applications (f/m/div) | Infineon Technologies |
| 64930971 | 141,966 | Spezialist Gebäudeautomation & Dienstleistungsmanagement (w/m/div) | Infineon Technologies |
| 74247623 | 141,923 | Doctoral Thesis - Formal IP Interface Protocol Specification for Compa | Infineon Technologies |
| 71156243 | 141,920 | Cyber Security Consultant - Identity and Access Management (f/m/div) | Infineon Technologies |

