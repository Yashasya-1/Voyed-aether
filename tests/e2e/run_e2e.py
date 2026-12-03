"""End-to-end acceptance checks against a running stack:
web (next start :3000) → FastAPI (:8000) → fake Supabase (:54321).
Login and logout go through the real Next.js server action / route handler.

Usage: python tests/e2e/run_e2e.py  (see scripts/e2e-local.sh)
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import httpx

WEB = "http://127.0.0.1:3000"
FAKE = "http://127.0.0.1:54321"
ROOT = Path(__file__).resolve().parents[2]
manifest = json.loads((ROOT / "apps/web/.next/server/server-reference-manifest.json").read_text())
SIGN_IN = next(k for k, v in manifest["node"].items() if v.get("exportedName") == "signIn" and "login" in v.get("filename", ""))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))


def login(client: httpx.Client, email: str, password: str, remember: bool = True) -> httpx.Response:
    """Invoke the login server action exactly as React's form submission does."""
    files = {"_1_email": (None, email), "_1_password": (None, password), "_1_next": (None, "/overview")}
    if remember:
        files["_1_remember"] = (None, "on")
    files["0"] = (None, '[{},"$K1"]')  # React's encodeReply appends the root model last
    return client.post("/login", files=files, headers={"Next-Action": SIGN_IN, "Accept": "text/x-component", "Origin": WEB})


SOLAR = {"name": "E2E reference solar farm (HYPOTHETICAL)", "category": "solar_farm", "asset_code": "E2E-SOL",
         "geometry": {"type": "Polygon", "coordinates": [[[71.90, 27.53], [71.95, 27.53], [71.95, 27.56], [71.90, 27.53]]]},
         "parameters": [{"key": "capacity_mw_dc", "value": 50, "unit": "MW", "provenance": "user_provided"}, {"key": "tilt_deg", "provenance": "unknown"}],
         "thresholds": [{"name": "Ambient limit (DEMONSTRATION)", "variable": "air_temperature_2m", "operator": "above", "limit_value": 45, "unit": "degC",
                         "applies_to": "forecast", "source_type": "research_assumption", "source_reference": "Hypothetical demonstration threshold"}],
         "monitoring": {"variables": ["air_temperature_2m"], "interval_minutes": 360}}
ORG_A = "00000000-0000-4000-a000-00000000000a"
ORG_B = "00000000-0000-4000-b000-00000000000b"


def phase3(c: httpx.Client, v: httpx.Client) -> None:
    import os
    b = httpx.Client(base_url=WEB, follow_redirects=False, timeout=60)
    login(b, "admin.beta@example.com", "Beta-Pass-42")
    for path, marker in [("/infrastructure", "Your registered terrestrial and orbital assets"), ("/infrastructure/terrestrial", "Terrestrial Infrastructure"),
                         ("/infrastructure/orbital", "Orbital Infrastructure"), ("/infrastructure/new", "Guided registration"), ("/infrastructure/groups", "Asset Groups"),
                         ("/infrastructure/monitoring", "Monitoring"), ("/alerts", "Unacknowledged alerts"), ("/infrastructure/compare", "Side-by-side exposure")]:
        r = c.get(path)
        check(f"P3 page {path} renders", r.status_code == 200 and marker in r.text, str(r.status_code))
    r = v.get("/infrastructure/new")
    check("P3 viewer cannot open the registration wizard", r.status_code in (307, 308) and "/forbidden" in r.headers.get("location", ""), f"{r.status_code} {r.headers.get('location')}")
    r = c.get("/infrastructure/asset-registry")
    check("P3 Phase 1 registry URL redirects to the new registry", r.status_code in (307, 308) and "/infrastructure/terrestrial" in r.headers.get("location", ""))
    check("P3 categories via bridge (39 types)", len(c.get("/api/aether/v1/infrastructure/categories").json().get("types", [])) == 39)
    r = c.post("/api/aether/v1/infrastructure/assets", json={**SOLAR, "organisation_id": ORG_A})
    check("P3 register polygon asset with provenance + threshold + monitoring (real DB, RLS)", r.status_code == 201, r.text[:300])
    aid = r.json().get("id") if r.status_code == 201 else None
    if not aid:
        return
    with open(os.environ.get("E2E_ASSET_FILE", str(ROOT / "tests/e2e/.e2e_asset_id")), "w") as fh:
        fh.write(aid)
    check("P3 registration report lists missing parameters", "module_temp_coefficient_pct_per_c" in json.dumps(r.json().get("registration_report")))
    check("P3 asset page renders", c.get(f"/infrastructure/assets/{aid}").status_code == 200)
    check("P3 viewer reads asset (same org)", v.get(f"/api/aether/v1/infrastructure/assets/{aid}").status_code == 200)
    check("P3 viewer cannot register (403)", v.post("/api/aether/v1/infrastructure/assets", json={**SOLAR, "organisation_id": ORG_A, "asset_code": None}).status_code == 403)
    check("P3 other organisation gets 404 for the asset", b.get(f"/api/aether/v1/infrastructure/assets/{aid}").status_code == 404)
    check("P3 other organisation cannot export or assess it", b.get(f"/api/aether/v1/infrastructure/assets/{aid}/export").status_code == 404
          and b.post(f"/api/aether/v1/infrastructure/assets/{aid}/exposure", json={}).status_code == 404)
    check("P3 other organisation's list is empty", b.get("/api/aether/v1/infrastructure/assets").json().get("items") == [])
    check("P3 other organisation cannot register into org A", b.post("/api/aether/v1/infrastructure/assets", json={**SOLAR, "organisation_id": ORG_A, "asset_code": "X"}).status_code == 403)
    csv = b"name,category,latitude,longitude\nE2E tower,telecom_tower,26.9,75.8\nBad,telecom_tower,95,75\n"
    r = c.post("/api/aether/v1/infrastructure/import", files={"file": ("towers.csv", csv, "text/csv")}, data={"organisation_id": ORG_A, "dry_run": "false"})
    check("P3 multipart CSV import through the bridge (1 created, 1 reported)", r.status_code == 200 and len(r.json().get("created", [])) == 1 and len(r.json().get("errors", [])) == 1, r.text[:300])
    r = c.post(f"/api/aether/v1/infrastructure/assets/{aid}/exposure", json={})
    if r.status_code == 200:
        check("P3 exposure with live data returned threshold evaluation", "thresholds" in r.json())
    else:
        check("P3 exposure with unreachable provider fails explicitly (no substitute data)", r.status_code == 503 and r.json()["detail"]["code"] in ("upstream_unavailable", "upstream_rate_limited"), r.text[:200])
    r = c.post(f"/api/aether/v1/infrastructure/assets/{aid}/monitoring/run")
    mon = c.get("/api/aether/v1/infrastructure/monitoring").json()
    ex = [e for e in mon.get("executions", []) if e["asset_id"] == aid]
    check("P3 monitoring execution recorded (success or explicit failure)", bool(ex) and ex[0]["status"] in ("completed", "failed"), json.dumps(ex[:1])[:300])
    if ex and ex[0]["status"] == "failed":
        check("P3 failed execution stores the error; configuration marked error", bool(ex[0]["error"]) and any(cf["status"] == "error" for cf in mon["configurations"] if cf["asset_id"] == aid))
    # Alert display path: a clearly labelled TEST alert inserted with the service role (alerts are never user-writable)
    t = httpx.post(f"{FAKE}/rest/v1/alerts", json={"organisation_id": ORG_A, "asset_id": aid, "severity": "warning", "data_class": "simulated",
                                                    "title": "[E2E TEST FIXTURE] Ambient limit — threshold exceeded (forecast)", "body": "Inserted by the test harness to verify display.",
                                                    "dedup_key": f"e2e:{aid}", "classification": "threshold_exceeded"},
                   headers={"Authorization": f"Bearer {os.environ.get('E2E_SERVICE_KEY', 'e2e-service-key')}", "Prefer": "return=representation"})
    check("P3 service role can create alerts (test fixture)", t.status_code == 201, t.text[:200])
    al = c.get(f"/api/aether/v1/infrastructure/alerts?asset_id={aid}").json().get("items", [])
    check("P3 alert visible to the organisation via the bridge", any("[E2E TEST FIXTURE]" in a["title"] for a in al))
    check("P3 other organisation cannot see the alert", b.get("/api/aether/v1/infrastructure/alerts?open_only=false").json().get("items") == [])
    if al:
        check("P3 viewer cannot acknowledge", v.post(f"/api/aether/v1/infrastructure/alerts/{al[0]['id']}/acknowledge").status_code == 404)
        r = c.post(f"/api/aether/v1/infrastructure/alerts/{al[0]['id']}/acknowledge")
        check("P3 org admin acknowledges alert", r.status_code == 200 and r.json().get("acknowledged_by") == "11111111-1111-4111-8111-111111111111", r.text[:200])
    h = c.get(f"/api/aether/v1/infrastructure/assets/{aid}/history").json()
    check("P3 audit history records the registration", any(e["action"] == "insert" and e["table_name"] == "infrastructure_assets" for e in h.get("audit", [])))
    check("P3 archive then restore", c.post(f"/api/aether/v1/infrastructure/assets/{aid}/archive").json().get("status") == "archived"
          and c.post(f"/api/aether/v1/infrastructure/assets/{aid}/archive?restore=true").json().get("status") == "active")
    check("P3 scheduler endpoint is not exposed through the web bridge", c.post("/api/aether/v1/infrastructure/monitoring/run-due").status_code == 404)
    r = c.get("/api/aether/v1/infrastructure/spacecraft/lookup/25544")
    check("P3 catalogue lookup: live data or explicit unavailability", r.status_code in (200, 503), str(r.status_code))


def phase4(c: httpx.Client, v: httpx.Client) -> None:
    b = httpx.Client(base_url=WEB, follow_redirects=False, timeout=60)
    login(b, "admin.beta@example.com", "Beta-Pass-42")
    for path, marker in [("/earth/earth-ai", "Earth AI Overview"), ("/earth/flood-intelligence", "Flood Intelligence"), ("/earth/extreme-weather", "Extreme Weather"),
                         ("/earth/heatwave-intelligence", "Heatwave"), ("/earth/wildfire-intelligence", "Wildfire"), ("/earth/cyclone-intelligence", "Cyclone"),
                         ("/earth/drought-intelligence", "Drought"), ("/earth/change-detection", "Change Detection"), ("/analysis/forecast", "Forecast Workspace"),
                         ("/earth/historical-events", "Historical Event"), ("/research/model-registry", "Model Registry"), ("/research/model-performance", "Model Performance")]:
        r = c.get(path)
        check(f"P4 page {path} renders", r.status_code == 200 and marker in r.text, str(r.status_code))
    check("P4 viewer can open the model registry (read-only)", v.get("/research/model-registry").status_code == 200)
    e = c.get("/api/aether/v1/earth-ai/engines")
    check("P4 engines via bridge (10, with evidence)", e.status_code == 200 and len(e.json()["engines"]) == 10, e.text[:200])
    m = c.get("/api/aether/v1/earth-ai/models").json()
    check("P4 model registry served from the real database (≥ 21 Phase 4 models)", m.get("source") == "database" and len(m["models"]) >= 21, str(m.get("source")))
    ev = c.get("/api/aether/v1/earth-ai/models/fld001-sar-splitbased-otsu-vh/evaluations").json()
    check("P4 real-data evaluation (Sen1Floods11 chip) visible", any(x["metric"] == "iou" and x["real_data"] for x in ev.get("evaluations", [])))
    check("P4 case studies listed", len(c.get("/api/aether/v1/earth-ai/case-studies").json()["case_studies"]) >= 6)
    bad = c.post("/api/aether/v1/earth-ai/analyses", json={"organisation_id": ORG_A, "request": {"type": "flood_detection", "bbox": [77, 28, 78, 29], "event_date": "2024-07-01"}})
    check("P4 oversized flood area rejected (422)", bad.status_code == 422 and "square-degree" in bad.text, bad.text[:200])
    vr = v.post("/api/aether/v1/earth-ai/analyses", json={"organisation_id": ORG_A, "request": {"type": "cyclone"}})
    check("P4 viewer cannot run Earth AI analyses (403)", vr.status_code == 403, str(vr.status_code))
    br = b.post("/api/aether/v1/earth-ai/analyses", json={"organisation_id": ORG_A, "request": {"type": "cyclone"}})
    check("P4 other organisation cannot submit for org A (403)", br.status_code == 403, str(br.status_code))
    r = c.post("/api/aether/v1/earth-ai/analyses", json={"organisation_id": ORG_A, "title": "E2E flood", "request": {"type": "flood_detection", "bbox": [91.0, 26.0, 91.1, 26.1], "event_date": "2024-07-03"}})
    check("P4 flood detection job accepted through the web bridge (202)", r.status_code == 202, r.text[:200])
    if r.status_code == 202:
        jid = r.json()["job"]["id"]
        st = None
        for _ in range(60):
            st = c.get(f"/api/aether/v1/analyses/{jid}").json()["job"]
            if st["status"] in ("completed", "failed", "cancelled"):
                break
            time.sleep(0.5)
        res = (c.get(f"/api/aether/v1/analyses/{jid}").json().get("results") or [{}])[0].get("result", {})
        honest = st["status"] == "failed" or (st["status"] == "completed" and res.get("status") in ("ok", "no_scene", "abstained"))
        check("P4 flood job ends honestly (explicit failure when Sentinel-1 is unreachable; no substitute data)", honest, f"{st['status']} {str(st.get('error'))[:160]}")
    cfg = {"organisation_id": ORG_A, "name": "E2E Assam AOI", "engine": "flood_detection", "config": {"bbox": [91, 26, 91.1, 26.1]}}
    s1 = c.post("/api/aether/v1/earth-ai/configurations", json=cfg)
    check("P4 save analysis configuration (RLS)", s1.status_code == 201, s1.text[:200])
    if s1.status_code == 201:
        cid = s1.json()["id"]
        check("P4 other organisation cannot see the configuration", all(x["id"] != cid for x in b.get("/api/aether/v1/earth-ai/configurations").json()["items"]))
        check("P4 delete configuration", c.delete(f"/api/aether/v1/earth-ai/configurations/{cid}").status_code == 200)
    check("P4 unknown hazard export → 404", c.get("/api/aether/v1/earth-ai/hazard-events/00000000-0000-4000-a000-000000000000/export").status_code == 404)


def run() -> int:
    anon = httpx.Client(base_url=WEB, follow_redirects=False, timeout=30)

    # 1 Unauthenticated users cannot access protected pages
    for path in ["/overview", "/space/space-weather", "/settings/team", "/infrastructure", "/analysis/new", "/update-password"]:
        r = anon.get(path)
        check(f"unauthenticated {path} → redirect to /login", r.status_code in (307, 308) and r.headers.get("location", "").startswith("/login"), f"{r.status_code} {r.headers.get('location')}")
    r = anon.get("/api/aether/v1/system/status")
    check("unauthenticated API bridge → 401", r.status_code == 401, str(r.status_code))
    r = anon.get("/login")
    check("login page renders with Voyed branding", r.status_code == 200 and "VOYED" in r.text and "Forgot password?" in r.text and "Keep me signed in" in r.text)

    # 2 Invalid credentials handled
    c = httpx.Client(base_url=WEB, follow_redirects=False, timeout=30)
    r = login(c, "admin.alpha@example.com", "wrong-password")
    check("invalid credentials → generic error, no session", "Incorrect email address or password." in r.text and not any(k.startswith("sb-") for k in c.cookies.keys()), f"{r.status_code}")
    r = login(c, "nobody@example.com", "whatever")
    check("unknown account → same generic error (no enumeration)", "Incorrect email address or password." in r.text)

    # 3 Authorised users can log in
    r = login(c, "admin.alpha@example.com", "Correct-Horse-42")
    auth_cookies = [k for k in c.cookies.keys() if k.startswith("sb-")]
    check("valid login sets Supabase session cookies", bool(auth_cookies), f"status={r.status_code} redirect={r.headers.get('x-action-redirect')} cookies={auth_cookies}")
    check("valid login redirects to /overview", (r.headers.get("x-action-redirect") or "").startswith("/overview"), str(r.headers.get("x-action-redirect")))

    # 4 Dashboard loads; frontend ↔ backend; no fabricated measurements
    r = c.get("/overview")
    check("overview loads for authorised user", r.status_code == 200 and "What needs attention" in r.text and "Unacknowledged alerts" in r.text, str(r.status_code))
    check("navigation is role-appropriate (org admin sees Team, not System)", "/settings/team" in r.text and "/settings/system" not in r.text)
    check("nine workspaces in the primary navigation", all(f'href="{h}"' in r.text for h in ["/overview", "/earth", "/space", "/infrastructure", "/analysis", "/alerts", "/reports", "/research", "/settings"]))
    r = c.get("/space/space-weather")
    kp_unavailable = "Kp index unavailable" in r.text and "No values are shown in place of missing data" in r.text
    kp_live = "Latest Kp" in r.text and "NOAA SWPC" in r.text
    check("Kp panel shows sourced data or an explicit 'unavailable' state (never invented)", kp_unavailable or kp_live, "unavailable" if kp_unavailable else "live")
    r = c.get("/api/aether/v1/system/status")
    check("frontend → backend bridge returns backend status", r.status_code == 200 and r.json().get("api", {}).get("status") == "operational", r.text[:120])
    r = c.get("/api/aether/v1/space-weather/kp")
    body = r.json()
    check("science endpoint failure returns envelope with data=null", (r.status_code == 503 and body.get("data") is None and body.get("status") == "unavailable") or (r.status_code == 200 and body.get("data")), f"{r.status_code} {body.get('status')}")
    r = c.get("/api/aether/v1/admin/diagnostics")
    check("API bridge refuses non-whitelisted endpoints", r.status_code == 404)

    # 5 Navigation works
    for path, marker in [("/space/space-weather", "Geomagnetic activity — planetary Kp"), ("/space/orbital-monitoring", "Propagated positions"),
                         ("/infrastructure/terrestrial", "Terrestrial Infrastructure"), ("/earth/land-surface-analysis", "Not yet implemented"),
                         ("/analysis/history", "Jobs"), ("/settings/team", "Invite a member"), ("/settings", "Account")]:
        r = c.get(path)
        check(f"navigate {path}", r.status_code == 200 and marker in r.text, str(r.status_code))
    # 5b Phase 4.6 workspaces and permanent redirects from Phase 1–4 URLs
    for path, marker in [("/earth", "Find a place"), ("/space", "Space weather now"), ("/analysis", "Recent"), ("/analysis/new", "What do you want to know?"),
                         ("/alerts/history", "All alerts"), ("/alerts/events", "Hazard results from Earth engines"), ("/alerts/preferences", "How alerts are raised"),
                         ("/reports", "Completed analyses"), ("/research", "Earth engines"), ("/research/validation", "Model deployments"),
                         ("/research/datasets", "Training and evaluation datasets"), ("/research/methodology", "What kind of value is this?"),
                         ("/settings/preferences", "Scientific detail")]:
        r = c.get(path)
        check(f"P4.6 workspace {path}", r.status_code == 200 and marker in r.text, str(r.status_code))
    for old, new in [("/dashboard", "/overview"), ("/administration/user-management", "/settings/team"), ("/research/scientific-workspace", "/analysis/advanced"),
                     ("/research/analysis-history", "/analysis/history"), ("/infrastructure/alerts", "/alerts"), ("/earth/forecast-workspace", "/analysis/forecast")]:
        r = c.get(old)
        check(f"P4.6 legacy URL {old} redirects to {new}", r.status_code in (301, 307, 308) and r.headers.get("location", "").startswith(new), f"{r.status_code} {r.headers.get('location')}")
    r = c.get("/analysis/46000000-0000-4000-a000-000000000001")
    check("P4.6 results page renders a completed analysis (synthetic UI fixture)", r.status_code == 200 and "UI test fixture" in r.text, str(r.status_code))
    r = c.get("/reports/46000000-0000-4000-a000-000000000001")
    check("P4.6 report route renders for the organisation", r.status_code == 200, str(r.status_code))
    rb = httpx.Client(base_url=WEB, follow_redirects=False, timeout=60)
    login(rb, "admin.beta@example.com", "Beta-Pass-42")
    r = rb.get("/analysis/46000000-0000-4000-a000-000000000001")
    check("P4.6 another organisation gets 404 for the analysis (RLS)", r.status_code == 404, str(r.status_code))
    r = c.get("/analysis/00000000-0000-0000-0000-000000000000")
    check("P4.6 unknown analysis id → 404 (no existence leak)", r.status_code == 404, str(r.status_code))
    r = c.get("/earth/does-not-exist")
    check("unknown module → 404", r.status_code == 404, str(r.status_code))

    # 6 Role restrictions enforced on the server
    r = c.get("/settings/system")
    check("org admin blocked from super-admin page (server redirect)", r.status_code in (307, 308) and "/forbidden" in r.headers.get("location", ""), f"{r.status_code} {r.headers.get('location')}")
    v = httpx.Client(base_url=WEB, follow_redirects=False, timeout=30)
    login(v, "viewer.alpha@example.com", "Viewer-Pass-42")
    r = v.get("/settings/team")
    check("viewer blocked from user management (server redirect)", r.status_code in (307, 308) and "/forbidden" in r.headers.get("location", ""), f"{r.status_code}")
    r = v.get("/analysis/advanced")
    check("viewer blocked from advanced analysis workspace", r.status_code in (307, 308) and "/forbidden" in r.headers.get("location", ""))
    r = v.get("/overview")
    check("viewer navigation hides admin modules", r.status_code == 200 and "/settings/team" not in r.text and "/settings/integrations" not in r.text)
    r = v.get("/analysis/new")
    check("viewer blocked from the analysis wizard", r.status_code in (307, 308) and "/forbidden" in r.headers.get("location", ""))

    # 7 Secrets are not exposed in HTML
    html = c.get("/overview").text + c.get("/login").text
    for needle in ["e2e-service-key", "SUPABASE_SERVICE_ROLE_KEY", "127.0.0.1:8000", "AETHER_API_URL"]:
        check(f"rendered HTML does not contain {needle!r}", needle not in html)

    # 7b Phase 2: pages, honest failures with blocked/absent providers, job lifecycle, privacy
    for path, marker in [("/space/solar-observatory", "Latest solar imagery"), ("/earth/atmospheric-analysis", "Location &amp; variables"),
                         ("/earth/satellite-observations", "Sentinel-2 L2A scene search"), ("/earth/wildfire-intelligence", "FIRMS"),
                         ("/analysis/advanced", "New analysis"), ("/space/space-weather", "Official NOAA space weather scales")]:
        r = c.get(path)
        check(f"phase 2 page {path}", r.status_code == 200 and marker in r.text, str(r.status_code))
    r = c.get("/settings/integrations")
    check("org admin blocked from data-source monitor", r.status_code in (307, 308) and "/forbidden" in r.headers.get("location", ""))
    r = c.get("/api/aether/v1/space-weather/solar-wind")
    d = r.json().get("detail", {})
    check("blocked provider → 503 'unavailable', no data", r.status_code == 503 and d.get("status") == "unavailable" and "data" not in r.json(), f"{r.status_code} {d}")
    r = c.get("/api/aether/v1/eo/fires?west=80&south=21&east=82&north=23")
    check("missing FIRMS key → credentials_missing, no data", r.status_code == 503 and r.json()["detail"]["code"] == "credentials_missing")
    r = c.get("/api/aether/v1/solar/latest/0171.jpg")
    check("solar image failure is an error, not a placeholder image", r.status_code == 503 and "image" not in r.headers.get("content-type", ""))
    src = {x["source_id"]: x for x in c.get("/api/aether/v1/sources").json()["sources"]}
    check("sources never shown operational without a verified retrieval", all(x["status"] != "operational" for x in src.values()),
          str({k: v["status"] for k, v in src.items()}))
    check("failed providers reported as failing with error", src["noaa-swpc"]["status"] == "failing" and src["noaa-swpc"]["recent_failures"])
    r = c.get("/api/aether/v1/analyses/../../v1/admin/diagnostics")
    check("bridge rejects path traversal", r.status_code in (404, 400))
    body = {"organisation_id": "00000000-0000-4000-a000-00000000000a", "title": "e2e storm", "request": {"type": "space_weather_history",
            "start": "2024-05-10T00:00:00Z", "end": "2024-05-12T00:00:00Z"}}
    r = c.post("/api/aether/v1/analyses", json=body, headers={"Origin": WEB})
    check("analyst/admin can submit analysis via bridge", r.status_code == 202, r.text[:200])
    if r.status_code == 202:
        jid = r.json()["job"]["id"]
        import time as _t
        status, job = None, {}
        for _ in range(60):
            job = c.get(f"/api/aether/v1/analyses/{jid}").json().get("job", {})
            status = job.get("status")
            if status in ("completed", "failed"):
                break
            _t.sleep(0.5)
        check("job with unreachable provider fails explicitly (no fabricated result)", status == "failed" and "gfz" in json.dumps(job.get("error", {})).lower(), str(job.get("error")))
        res = c.get(f"/api/aether/v1/analyses/{jid}").json().get("results", [])
        check("failed job has no results rows", res == [])
        check("analysis saved and retrieved", c.patch(f"/api/aether/v1/analyses/{jid}", json={"saved": True}).json().get("saved") is True
              and any(i["id"] == jid for i in c.get("/api/aether/v1/analyses?saved=true").json()["items"]))
        check("viewer cannot modify analysis", v.patch(f"/api/aether/v1/analyses/{jid}", json={"saved": False}).status_code == 403)
    r = c.post("/api/aether/v1/analyses", json={**body, "request": {**body["request"], "end": "2024-08-01T00:00:00Z"}})
    check("unbounded analysis rejected with explanation", r.status_code == 422 and "31 days" in r.text)
    check("viewer cannot submit analyses", v.post("/api/aether/v1/analyses", json=body).status_code == 403)

    # P3 Infrastructure intelligence (real PostgreSQL + RLS behind the shim when E2E_DATABASE_URL is set)
    import os as _os
    if _os.environ.get("E2E_DATABASE_URL"):
        phase3(c, v)
        phase4(c, v)
    else:
        check("Phase 3 checks need a local PostgreSQL (E2E_DATABASE_URL) — NOT EXECUTED", False, "no database")

    # 8 Logout invalidates the session
    r = c.post("/auth/signout", headers={"Origin": "https://evil.example"})
    check("cross-origin sign-out rejected", r.status_code == 403)
    r = c.post("/auth/signout", headers={"Origin": WEB})
    check("sign-out redirects to login", r.status_code == 303 and "/login" in r.headers.get("location", ""))
    check("sign-out clears auth cookies", not any(k.startswith("sb-") and c.cookies.get(k) for k in c.cookies.keys()))
    log = httpx.get(f"{FAKE}/__log").json()["log"]
    check("sign-out revoked the session at the auth server", "logout:admin.alpha@example.com" in log, str(log))
    r = c.get("/overview")
    check("after sign-out, overview redirects to login", r.status_code in (307, 308) and "/login" in r.headers.get("location", ""))

    # 9 Remember-me off ⇒ session cookies without Max-Age
    s = httpx.Client(base_url=WEB, follow_redirects=False, timeout=30)
    r = login(s, "admin.alpha@example.com", "Correct-Horse-42", remember=False)
    sc = [h for h in r.headers.get_list("set-cookie") if h.startswith("sb-")]
    check("remember-me off ⇒ auth cookies are session cookies", bool(sc) and all(not re.search(r"max-age|expires", h, re.I) for h in sc), "; ".join(h[:60] for h in sc))

    width = max(len(n) for n, _, _ in results)
    for n, ok, d in results:
        print(f"{'PASS' if ok else 'FAIL'}  {n.ljust(width)}  {'' if ok else d}")
    failed = sum(1 for _, ok, _ in results if not ok)
    print(f"\n{len(results) - failed}/{len(results)} end-to-end checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())
