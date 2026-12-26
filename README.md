# PRISM — Accessibility Works
**Physical Retrofit Intelligence and Spatial Modelling**  
Team NULLSPACE · KKH-31 · Kanniyakumari Hackathon

PRISM is a locally runnable, full-stack accessibility screening and retrofit-planning prototype. It follows a public building assessment from survey and supporting evidence through uncertainty-aware rule screening, simulated route comparison, cost-range planning and specialist review. It is designed for surveyors, reviewers and district administrators.

![Synthetic public building entrance](static/assets/library.png)

> **Status:** interactive MVP, not production or certified accessibility software. All preloaded buildings, measurements and illustrative prices are fictional. The optional local AI adapters are provided as integration code; pretrained weights, GPU runtime and model validation are not bundled. The default application requires no paid API, no tokens, no internet connection and no JavaScript package installation.

## Quick start

Requires Python 3.10+ (tested with 3.12) and a modern browser. Pillow is recommended for strong image decode validation.

### Windows
Extract the ZIP completely. Open PowerShell in the extracted PRISM_MVP directory:
```powershell
py -3 -m pip install -r requirements.txt
py -3 server.py
```
If the Python launcher is unavailable, use `python` instead. You can also run `start_windows.bat` after installing Python. If Windows blocks scripts, use the PowerShell commands directly. Keep the terminal running and visit **http://127.0.0.1:8765**.

### macOS / Linux
```sh
python3 -m pip install -r requirements.txt
python3 server.py
```
No install is needed for the core application itself (Pillow adds image decoding checks). The server creates a local SQLite database and evidence directory in `data/` on first start. Stop with Ctrl+C. Do not commit data/ to GitHub.

### Demo accounts (local only)

| Account | Password | Permissions |
|---|---|---|
| admin@prism.local | PrismDemo!2026 | All building records, assignment, account administration, review, audit |
| survey@prism.local | PrismDemo!2026 | Assigned buildings, capture, measurements, submit |
| review@prism.local | PrismDemo!2026 | Read assessments and record review decisions |
| viewer@prism.local | PrismDemo!2026 | Read-only assessment and report access |

The sign-in screen fills these public demo credentials for convenience. They are deliberately not secrets. Demo mode is restricted to loopback. In non-demo mode use a new empty data directory and a strong unique admin password.

## Recommended evaluator walkthrough (3 minutes)

1. Sign in as Administrator using the demo account. The district overview has aggregated measures calculated from underlying sample records.
2. Open the fictional Kanyakumari Public Library. Inspect its survey worksheet. The default records include a failing gradient, corridor, turning clearance and threshold.
3. Use the reference-scale calculator with a known length and pixel length. Explain that the estimate needs same-plane reference and manual validation.
4. Under Evidence, inspect the synthetic entrance image or upload your own authorized JPEG/PNG. The local quality gate assesses brightness, edge contrast and resolution; uploaded files are SHA-256 hashed and integrity checked at retrieval.
5. Save the worksheet and see pass/fail/unknown results. Change a verified measurement to a borderline value and see the result become unknown.
6. Open Spatial Studio. Compare the existing graph-constrained route with proposed changes, switch from plan to isometric, select alternative interventions and inspect the calculated illustrative cost range. The model is schematic, not a measured building twin.
7. Submit the assessment for review. Sign in as Reviewer in a separate browser profile, add a note and mark reviewed or request changes.
8. Sign in as Administrator. Assign a building to a surveyor; add and disable a test user, show the audit log and session revocation.
9. Open Reports, download CSV findings or choose Print / Save PDF. The report includes findings, source references, indicative options and review notes.

## Functional modules and implementation status

| Module | Implemented now |
|---|---|
| District workspace | Derived totals, registry, search and assigned-site access |
| Field capture | Real local image upload, image quality heuristics, SHA-256 integrity |
| Spatial measurements | Editable value/error/evidence fields, reference-scale calculator |
| Screening | Deterministic, versioned threshold checks, uncertainty-aware status |
| Spatial studio | Interactive 2D and isometric schematic graph; shortest feasible paths |
| Retrofit scenario | Select confirmed barrier interventions and compute cost ranges |
| Review workflow | Draft → In review → Reviewed / Changes requested; locked editing |
| Reports | Print-friendly report and downloadable CSV; no certification claims |
| Identity | PBKDF2-HMAC-SHA256 salted hashes, expiring opaque cookie sessions, logout, password change |
| Administration | Create, change role, disable, reset password, assign surveyor, revoke sessions |
| Governance | Server-side role checks, CSRF, file permissions by assessment, audit events |
| Semantic AI | Optional local SAM 3 and depth adapters; outputs can be uploaded as evidence. Not tested without weights. |
| 3D reconstruction | Future measured geometry/SfM integration. Current spatial geometry is schematic. |
| Agentic AI | Future model-assisted orchestration. Current process is deterministic and human-reviewed. |

## What makes the implementation practical

The application deliberately avoids substituting an LLM's judgment for actual measurements. A screening result requires a verified observation and a nonempty source reference. The interval around a measurement must fall entirely on a valid or invalid side of the configured demo threshold; otherwise it remains Unknown. Unverified or absent evidence is never counted as Pass. The route graph excludes failed and unknown edges. Selected retrofit options allow a **what-if** route only, assuming they resolve the chosen barrier, and never overwrite the original measurement. Costs are illustrative planning allowances, not local item-rate estimates.

All thresholds are demonstration examples, not a complete interpretation of Indian accessibility requirements. The applicable official guideline and site-specific rules must be reviewed by qualified specialists before field deployment. This MVP does not certify accessibility.

## Technology and structure

- Python standard-library HTTP server, SQLite, PBKDF2, server-side permissions.
- Vanilla JavaScript, responsive CSS, HTML Canvas. No CDN requests.
- Pillow optional in demo; required for non-demo image validation.
- Local model adapters: optional transformers + torch environment with user-supplied model weights.

```
PRISM_MVP/
  server.py                  HTTP API, sessions, records, evidence, accounts
  engine.py                  Deterministic screening and graph routing
  static/                    UI + synthetic building illustration
  optional_ai/               Local SAM 3 and depth adapter scripts
  tests/                     Isolated API and pure-engine tests
  docs/                      Architecture, validation, security and demo guide
  sample_data/               Demo scenario documentation
  requirements.txt           Recommended image validation dependency
  start_windows.bat / start.sh
  README.md
```

## Optional model integration

See [docs/AI_INTEGRATION.md](docs/AI_INTEGRATION.md). The scripts require a separate model environment, access to model weights and sufficient memory; the prebuilt demo doesn't depend on them. The image processor and semantic masks do not independently establish metric dimensions, compliance or construction safety.

## Tests

```sh
python -m unittest discover -s tests -v
node --check static/app.js
```

API tests create an isolated temporary database. Test output from the delivered build is in [docs/TEST_RESULTS.txt](docs/TEST_RESULTS.txt). The optional browser smoke test is in `tests/browser_smoke.py`; install Playwright and Chromium first. The current packaging environment did not have a functioning browser executable, so browser visual QA remains to be completed on the team's machine.

## Non-demo local setup

**Do not expose the demo server publicly.** The standard-library HTTP server is intended for a local prototype, not real-world production. For a local non-demo run, set PRISM_DEMO=0, PRISM_ADMIN_PASSWORD to a strong unique password, PRISM_DATA to a new private directory, and bind to 127.0.0.1. Use a new data directory rather than reusing public demo records. Enable Pillow. The first account will be admin@prism.local. The admin can change passwords from Account.

For production use, migrate to an audited web framework behind a trusted TLS reverse proxy, use PRISM_SECURE_COOKIE=1 for HTTPS, tighten authorization and tenant isolation, force unique credentials and MFA, perform threat modeling and independent security testing, retain consent and retention controls, adopt validated accessibility rules and obtain engineering approval. See [docs/SECURITY.md](docs/SECURITY.md).

## GitHub submission

Create a new public repository (e.g. prism-accessibility). Upload the extracted source folder, not just the ZIP. Exclude `data/`, real uploaded images, confidential survey details, tokens, model weights, .env, and virtual environments. Add this README and a release ZIP. The bundled photo is a synthetic illustration. No third-party model weights are included. Confirm the public repository loads in a signed-out browser before pasting its URL into the hackathon form.

## Research references

- Carion et al., SAM 3: Segment Anything with Concepts, 2025, https://arxiv.org/abs/2511.16719
- Yang et al., Depth Anything V2, 2024, https://arxiv.org/abs/2406.09414
- Schönberger & Frahm, Structure-from-Motion Revisited, CVPR 2016.
- Saha et al., Project Sidewalk, CHI 2019, https://doi.org/10.1145/3290605.3300292
- Harmonised Guidelines and Space Standard for Universal Accessibility in India, 2021, DEPwD: https://depwd.gov.in/en/document/harmonised-guidelines-and-space-standard-for-universal-accessibility-in-india-2021/

## Attribution and rights

PRISM prototype source prepared for Team NULLSPACE. No third-party source assets or model weights are distributed. The sample building illustration is generated and must not be represented as a real site photograph. Before public licensing, the team should decide its preferred project license and ensure any additional contributed media and model use have suitable rights.
