# WinterReady — Assumptions & Defaults

> All thresholds, building archetypes, battery specifications, travel speeds, and storm parameters in this prototype are **illustrative placeholders**, not clinically validated or field-verified standards.

## 1. Thermal Model Assumptions

- **Single-zone passive Newtonian cooling:** $T(t) = T_{\text{out}} + (T_0 - T_{\text{out}}) e^{-t/\tau}$.
- **Indoor heat capacity & loss** are lumped into a single thermal time constant $\tau$ (hours) per building archetype:
  - Poorly insulated older detached home: $\tau \in [6, 10]$ h
  - Older townhouse / row house: $\tau \in [9, 14]$ h
  - Mid-century apartment (shared walls): $\tau \in [14, 22]$ h
  - Modern insulated home: $\tau \in [18, 30]$ h
- **Excludes** solar gain, wind infiltration variation, internal appliance/body heat, open doors, and partial backup heaters.
- **Placeholder danger threshold:** `12.0 °C` (configurable per household/scenario). Requires clinician/public-health review before any real-world pilot.
- **Unreachable / Active Heating:** When heating is active (no outage) or $T_{\text{danger}} \le T_{\text{out}}$, the engine returns `None` with explicit status (`HEATING_ACTIVE` or `UNREACHABLE_UNDER_MODEL`), never fabricated finite times.

## 2. Battery Runtime Assumptions

- **Linear energy model:** $t_{\text{batt}} = \frac{C_{\text{Wh}} \cdot h_{\text{health}} \cdot (\text{SOC} - r_{\text{reserve}})}{P_{\text{load}}}$.
- **Cold-temperature derating, inverter losses, and non-linear discharge curves** are excluded in v1 and absorbed partly into uncertainty bounds.
- **Default safety reserve:** `10%` of usable capacity (configurable per device).
- **Unknown inputs** (missing capacity, health, charge, or wattage) remain `null` / `Unknown`. The model never fabricates missing battery parameters.

## 3. Uncertainty & Monte Carlo Assumptions

- Deterministic `numpy.random.Generator(seed)` exposed via API and UI.
- Default $N = 1000$ samples (configurable 100–5000).
- Parameter distributions:
  - $\tau$: truncated normal ($\pm 20\%$ CV, clipped $> 1.0$ h)
  - $T_{\text{out}}$: normal ($\sigma = 1.5\,^\circ\text{C}$)
  - $h_{\text{health}}$: truncated normal ($\sigma = 0.08$, clipped $[0.3, 1.0]$)
  - $P_{\text{load}}$: truncated normal ($\pm 12\%$ CV, clipped $> 1.0$ W)
  - Travel time: triangular ($0.85\times$, $1.0\times$, $1.45\times$ estimated base time)
  - Service duration: triangular ($0.75\times$, $1.0\times$, $1.4\times$ base duration)
- Scheduling uses **conservative P10 danger time** (`t_danger_p10`).

## 4. Travel Time & Geography

- Open-source **Haversine distance** × winter detour factor (`1.35`) ÷ winter average speed (`28 km/h`). No paid Google Maps or Amazon Location APIs.
- Coordinates are centered on a **fictional town** ("Northpine Demo District") — never real resident addresses.

## 5. Architecture & Cost Defaults (Pending AWS Account Console Verification)

- **Architecture:** Option A — AWS-Native Serverless + Shared Python Engines + Local FastAPI Adapter.
- **IaC:** Terraform (`v1.16.6` installed locally). No AWS resources are deployed automatically.
- **Domain Events:** Default `SNS -> SQS` (`\$0.00` Always Free). EventBridge Scheduler for timed ticks (`14M/mo` free). Optional EventBridge custom bus disabled by default to avoid custom-event billing.
- **OR-Tools in AWS:** Zip-first verification; optional private ECR container image toggled OFF by default (`enable_solver_container = false`).
- **Frontend Hosting:** Works locally and via static export on CloudFront+S3 (optional Terraform flag) or Cloudflare/GitHub Pages.
- **Authentication:** Demo RBAC header/session switcher locally; Amazon Cognito JWT (Essentials/Lite tier, 10,000 MAU free) in AWS.
- **AI Policy:** Deterministic rule-based message parser + Pydantic strict JSON validation by default. Zero Bedrock or paid AI APIs.
