# Phase 2 — Space Weather Engine

Code: `engines/aether_ingest/adapters/{swpc,indices,space_assets}.py`, `engines/aether_engines/space_weather/{scales,sw001,kp}.py`. Tests: `test_ingest.py`, `test_sw001.py` (25), `test_kp.py`.

## 1. Products

| Product | Source | Kind / status | Cadence |
|---|---|---|---|
| Planetary Kp (estimated) + 3-day forecast | NOAA SWPC | `derived_index` / `realtime_estimate`; forecast labelled observed/estimated/predicted | 3 h |
| Kp definitive & nowcast (history since 1932) | GFZ Potsdam | `derived_index` / `definitive` or `provisional` | 3 h |
| Dst | WDC Kyoto (final → provisional → real-time fallback, status recorded) | `derived_index` | 1 h |
| Solar wind speed, density, temperature; IMF Bt, Bz (GSM) | SWPC RTSW 1-min (`active==true` spacecraft only) | `direct_observation` | 1 min |
| GOES X-ray 0.05–0.4 & 0.1–0.8 nm | SWPC GOES primary | `direct_observation`; electron-contamination flag passed through | 1 min |
| GOES ≥ 10 MeV integral protons | SWPC GOES primary | `direct_observation` | 5 min |
| Flare list, alerts/watches/warnings, current NOAA scales | SWPC | as issued by NOAA | — |
| Solar imagery (AIA 94/131/171/193/211/304/335/1600/1700, HMI) | NASA SDO latest browse JPEGs | display only — **not calibrated science data** | ~15 min |
| Dynamic pressure | derived: P = 1.6726×10⁻⁶ · n · v² (nPa) | `derived_index` | — |

Not integrated: OMNI historical solar wind, SOHO LASCO coronagraphs, DSCOVR level-2 archive files (RTSW already reflects DSCOVR/ACE/SOLAR1 operational spacecraft).

## 2. Official scales (verified against SWPC NOAA Space Weather Scales)

| Scale | Driver | Thresholds |
|---|---|---|
| R1–R5 radio blackouts | GOES 0.1–0.8 nm peak flux | M1 (1×10⁻⁵), M5, X1 (1×10⁻⁴), X10, X20 W/m² |
| S1–S5 radiation storms | ≥ 10 MeV proton flux | 10, 10², 10³, 10⁴, 10⁵ pfu |
| G1–G5 geomagnetic storms | Kp | 5, 6, 7, 8 (incl. 9−), 9 |

The dashboard shows SWPC's own current-scale product alongside Voyed's derived levels; where they differ, SWPC's is authoritative and is displayed first.

## 3. AETHER-SW-001 v0.2.0

Detectors: geomagnetic storm (Kp ≥ 5 runs → G-level, using integer part of Kp), radio blackout (prefers the official GOES flare list; falls back to flux crossing M1), radiation storm (≥ 10 pfu runs), high-speed stream (≥ 500 km/s sustained; ≥ 700 km/s "very high" — operational convention, not an official scale), sustained southward Bz (Gonzalez et al. 1994: ≤ −10 nT for ≥ 3 h "intense-storm driver", ≤ −5 nT for ≥ 2 h "moderate"). Data gaps split runs. Dst summary: minimum Dst with category (Gonzalez et al. 1994: moderate ≤ −50, intense ≤ −100 nT; weak ≤ −30 and "super-storm" < −250 nT are literature conventions, not an official scale).

Each detection: deterministic `event_id`, start/end, level, measured peak, thresholds, source and index status, `general_impacts` text from NOAA scale descriptions, caveats. **No probabilities or confidence percentages.** Missing inputs are listed in `inputs_missing` rather than treated as quiet conditions.

## 4. Validation

Offline: scale boundaries (exact thresholds and ±epsilon), run detection with gaps, flare-list preference, Bz duration criteria, Dst parser against a transcribed Kyoto excerpt. **Historical reproduction (Demo D):** on the transcribed GFZ definitive Kp for 10–12 May 2024, SW-001 classifies the event as **G5** starting 2024-05-10T15:00Z with maximum Kp 9.0 — consistent with NOAA's official G5 for that storm (first since October 2003). The live re-run against GFZ and Kyoto is pending network access.

## 5. Limitations

- SWPC Kp is a real-time estimate; GFZ definitive values can differ by ±1/3. Timing of G-levels differs between products (Demo D note).
- No regional/local magnetometer (e.g. Alibag) data; impacts for India are general NOAA-scale descriptions, **not** infrastructure safety judgments.
- SDO JPEGs are browse products; quantitative work needs JSOC FITS (not integrated).
