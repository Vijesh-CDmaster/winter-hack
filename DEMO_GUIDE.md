# WinterReady — 9-Step Deterministic Judge Demo Guide

Seed: `20261220` | Town: **Northpine Demo District** (300 synthetic households, 10 synthetic responders)

1. **Baseline (`/coordinator`):** Inspect 300 synthetic households on the light icy MapLibre heatmap, persistent `SIMULATION` banner, data freshness indicator, and baseline risk distribution.
2. **Registration & Consent (`/resident`):** Walk through the 4-step resident onboarding flow (consent, area/building, medical-device battery spec, contact preference). Point out how missing inputs remain **`Unknown`** with dashed borders.
3. **Start Winter Storm (`/simulation`):** Start the deterministic storm scenario; outdoor temperature drops from `-2 °C` toward `-18 °C`.
4. **Trigger Power Outage (`/simulation`):** Cut power to the West & River feeders. Watch affected pins pulse on the heatmap.
5. **Thermal & Battery Predictions (`/coordinator`):** Click a household to open the **"Why this household?"** drawer. Show Newtonian cooling curve, battery runtime, placeholder `12.0 °C` threshold notice, and assumptions.
6. **Monte Carlo Uncertainty (`/coordinator`):** Inspect the P10 / P50 / P90 range bar & countdown ring; note the exposed random seed (`20261220`).
7. **Three-Strategy Comparison (`/compare`):** Replay the identical storm across **Call-Order (FCFS)**, **Static Vulnerability**, and **Dynamic Slack (OR-Tools)** lanes. All metrics are computed live from the simulation.
8. **Human Check-in & Approval (`/resident` → `/coordinator`):** Submit `"Need help"` / `"oxygen battery low"` check-in → recompute updates household rank with animated queue row reorder → Coordinator reviews explanation and explicitly clicks **Approve** (human-in-the-loop required; never autonomous).
9. **Responder Execution & Audit (`/responder` → `/audit`):** On mobile Responder PWA, tap **Arrived → Assisted**, inspect offline sync chip (`Offline / Queued / Synced`), then review the immutable **Audit Log** and **Unresolved Cases** tab (silence is never treated as safety).

Reset anytime via **Reset Scenario** on `/simulation` or `POST /api/v1/demo/reset`.
