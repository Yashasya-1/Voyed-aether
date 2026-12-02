# Operational costs and free-tier limits

Checked 2026-12-02 from the providers' public pages; re-check before relying on them.

| Service | Free tier used | Key limits | When you must pay |
|---|---|---|---|
| Supabase | Free plan | 2 active projects; 500 MB database per project; 1 GB file storage; 5 GB egress; 50,000 MAU; **projects pause after 1 week of inactivity**; no automatic backups | Production use with backups / no pausing → Pro (from US$25/month per organisation) |
| Supabase Auth email | Built-in sender | Delivers only to members of your Supabase organisation's team; very low hourly limit | Any real user invitations → custom SMTP provider (many have free tiers) |
| Vercel | Hobby | **Non-commercial personal use only** | Commercial use → Pro (from US$20/month) or another host |
| Render | Free web service | Spins down after 15 min idle (≈1 min cold start); 750 instance-hours/workspace/month; ephemeral disk; no free background workers | Always-on API or worker → Starter (US$7/month per service) |
| GitHub + Actions | Free | Public repos: free Actions minutes; private repos: monthly minute quota | Heavy CI on private repos |
| NOAA SWPC, CelesTrak | Free public data | Fair-use; cache responses | — |
| CesiumJS | Open source (Apache-2.0) | No Cesium ion services used | Only if ion terrain/imagery is adopted later |
| LLM provider | None required | — | Optional in Phase 6 |

## Estimated monthly cost
- **Development / private prototype:** US$0, accepting pausing, cold starts and test-only email.
- **Minimum commercial pilot:** Supabase Pro US$25 + Vercel Pro US$20 + Render Starter US$7 (API)
  + optional Starter worker US$7 + SMTP (often free at low volume) ≈ **US$52–59/month**, before taxes.

## Local hardware fit (i5-1235U, 8 GB RAM, no GPU)
Phase 1 fits: measured in the build environment, the running API used about 104 MB RSS and a clean
Next.js production build peaked at about 1.6 GB across Node processes. SGP4 propagation of the
curated groups is computationally trivial. Phase 4 raster
work must stay on-demand and spatially subset (no global archives); model training beyond small
CPU-friendly models should move to rented compute when justified.
