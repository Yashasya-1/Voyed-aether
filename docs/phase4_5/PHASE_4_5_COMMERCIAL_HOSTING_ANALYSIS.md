# Phase 4.5 — Commercial Hosting Analysis

Terms were checked against the providers' current documentation on 3 Dec 2026. This is not legal advice; confirm terms with each provider before commercial launch.

## Current stack and its constraints

| Component | Current plan | Constraint relevant to Voyed Aether |
|---|---|---|
| Web — Vercel | Hobby (free) | Vercel's fair-use guidelines restrict Hobby to **non-commercial, personal use**; commercial use requires Pro or Enterprise. |
| API — Render | Free instance (512 MB, 0.1 CPU) | Sleeps after **15 minutes** without inbound traffic, and takes about a **minute** to wake. 750 free instance hours per month. May be restarted at any time. Ephemeral filesystem. |
| Database — Supabase | Free | 500 MB database per project; projects **paused after one week of low activity**; no automatic backups. |
| Weather data — Open-Meteo | Free API | Non-commercial licence (as stated in the API's own limitations text); commercial use needs a paid API plan. |
| Wildfire — NASA FIRMS | Free key | Open data (attribution required). |
| Sentinel, Copernicus DEM, JRC | Planetary Computer / Earth Search | Open licences (Copernicus, CC BY 4.0); check attribution requirements. |
| Map basemaps (v0.4.7) | EOX::Maps WMTS (Sentinel-2 cloudless 2024, OSM overlay/streets/terrain, Black Marble) | Sentinel-2 cloudless 2018+ is CC BY-NC-SA 4.0 (non-commercial); the 2016/2017 mosaics are CC BY 4.0. Commercial use needs an EOX licence (cloudless.eox.at), or switch the default to the 2016/2017 layer or another licensed provider. Attribution is shown on every map. |

**Keep-alive traffic is not used.** Pinging the free instance to stop it sleeping would contradict the purpose of the free tier, and Render's staff have asked users not to do it. Instead, the application shows a cold-start state and retries automatically for up to two minutes.

## Minimum commercial configuration (indicative list prices, Dec 2026)

| Component | Option | Price | Why |
|---|---|---|---|
| Web | Vercel Pro | $20/month (includes usage credit) | Commercial use permitted |
| API | Render Standard (2 GB, 1 CPU) | $25/month | Flood and HAND jobs peak near 400 MB; 2 GB gives headroom for concurrent jobs and no sleep |
| API (minimum) | Render Starter (512 MB, 0.5 CPU) | $7/month | No sleep, but the same memory ceiling as free; only one heavy job at a time |
| Database | Supabase Pro | $25/month (8 GB disk, daily backups, never paused) | Backups and no pausing |
| Weather | Open-Meteo commercial API | provider pricing | Licence |

Indicative total: about **$70/month** plus the Open-Meteo licence for a small commercial deployment. Nothing has been purchased or activated; that is the owner's decision.

## Readiness

Today the platform is suitable for **non-commercial research and demonstration**. Commercial use requires the plan changes above, the Open-Meteo licence and a review of the data-licence attributions in `docs/phase4/PHASE_4_DATASET_LICENSING.md`.

Sources: Vercel fair-use guidelines and Hobby plan documentation; Render free-instance documentation and pricing page; Supabase pricing and project-pausing documentation.
