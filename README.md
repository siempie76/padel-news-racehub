# Padel News — Tournament Hub Feed

Automated `race_hub.json` feed for the **Padel News** Android & iOS app (`com.padelnews.app`).
Runs via GitHub Actions every Sunday at 22:00 UTC and Monday at 07:00 UTC (aligned with weekly FIP ranking updates).

Raw feed URL:
`https://raw.githubusercontent.com/siempie76/padel-news-racehub/main/race_hub.json`

## What updates automatically
- **FIP Men** (`fip_men`): Official Top 20 ranking from `https://www.padelfip.com/ranking-male/`
- **FIP Women** (`fip_women`): Official Top 20 ranking from `https://www.padelfip.com/ranking-female/`
- Preserves existing pair labels (`team`), all **24 official 2027 Premier Padel rounds**, and 2026 Majors/Finals results & summaries.
- Only bumps `version` and `updatedAt` when verified ranking data changes (idempotent).
