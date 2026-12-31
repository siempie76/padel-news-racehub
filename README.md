# Padel News — Tournament Hub Feed

Automated `race_hub.json` feed for the **Padel News** Android & iOS app (`com.padelnews.app`).
Runs via GitHub Actions every Sunday at 22:00 UTC and Monday at 07:00 UTC (aligned with weekly FIP ranking updates).

Raw feed URL:
`https://raw.githubusercontent.com/siempie76/padel-news-racehub/main/race_hub.json`

> Note: `version: 0` is kept as a safe placeholder so the app's bundled 2027 Premier Padel calendar is never overwritten until verified live 2027 FIP rankings/results are published at `version >= 2`.
