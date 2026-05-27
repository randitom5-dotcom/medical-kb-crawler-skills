# NMPA Medical Device Crawler

NMPA medical device data crawler, cleaner, verifier, and knowledge-base ingestion toolkit.

## Repository Layout

```text
nmpa-medical-device-crawler/
  configs/      # crawler configuration templates
  crawlers/     # standalone crawler modules
  docs/         # project plans and technical notes
  processors/   # data cleaning, merging, validation, and import scripts
  skills/       # OpenClaw/Codex skills used during crawling and verification
```

## Skills

| Skill | Purpose |
|---|---|
| `cmde-ltgxwt-scraper` | Crawl CMDE common-question pages and export TXT/XLSX results. |
| `nmpa-device-search` | Crawl NMPA medical-device registration search results and detail pages. |
| `nmpa-verify` | Verify URL and registration-certificate consistency for collected NMPA records. |

Each skill keeps the standard structure:

```text
skill-name/
  SKILL.md
  scripts/
  references/
```

## Data Policy

Do not commit large crawled datasets, browser caches, generated reports, or local `.env` files.

Raw data and cleaned data should live outside this Git repository, for example:

```text
D:\work\爬取的知识库数据
```

## Suggested Repository Description

```text
NMPA medical device data crawler, cleaner, and knowledge-base ingestion toolkit.
```
