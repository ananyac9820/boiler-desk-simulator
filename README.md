# 660 MW Boiler Desk Operator Simulator — Prototype 0.5.1

A browser-based, isolated training prototype for a configurable 660 MW supercritical coal-fired boiler reference model (spiral water walls, six bowl mills, two ID fans, two FD fans and two PA fans).

## How it runs

The web app runs the Python boiler model (`backend/app/`) **directly in the browser** using [Pyodide](https://pyodide.org). No server is needed, so it is deployed as a static site on Vercel and can be opened on any tablet, phone or PC with Chrome. See `ANDROID_QUICKSTART.md`.

The FastAPI server in `backend/` is optional and uses the same `SimulatorService` (`backend/app/service.py`), so the API and the web app always run identical model code.

## Version 0.5.1 changes

- Runs fully in the browser (Pyodide); one-click Vercel deployment; installable on Android home screen.
- Run / Pause and 1× / 2× / 5× simulation speed.
- Instructor disturbance panel: inject any of 16 disturbances during a run, or clear them.
- Scenarios 14–16 now actually apply their condition (load ramp 50 → 65 %, Mill B high DP, Mill B low outlet temperature).
- Alarm strip turns red on any process alarm; mill DP / outlet temperature deviations are highlighted.
- More trends (steam temperatures, FEGT, draft, coal flow), scenario filter by level, burner-tilt control.
- Readable assessment report: deductions with points, operator action log, model event log.
- Dependency versions pinned; tablet-friendly touch targets and portrait layout.

## Version 0.5 additions

- Low-load and flexible-operation screen with 30%, 40%, 50%, 75% and 100% training load cases.
- Training load request distributes illustrative coal demand across mills currently running; it does not start mills.
- Configurable conceptual mill-to-burner-zone mapping.
- Zone fuel distribution coupled into the combustion model.
- Load tracking error, observed ramp rate, mill loading spread, firing balance and low-load combustion indices.
- Gas-side LTSH and final-SH temperature proxies.
- Five additional load-case scenarios (21–25), bringing the scenario library to 25.

## Run locally

Web app only (recommended — the model runs in the browser):

```bash
cd boiler_simulator/frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

Optional FastAPI server:

```bash
cd boiler_simulator/backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS/Termux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API docs are then at `http://127.0.0.1:8000/docs`.

## Deploy

Live site: **https://boiler-desk-simulator.vercel.app**

The site is fully static. To publish a new version (needs a Vercel login on this computer):

```bash
cd boiler_simulator/frontend
npm run deploy
```

This builds the app and uploads `frontend/dist` to the `boiler-desk-simulator` Vercel project. (Deploying the repository root is not used, because Vercel would try to deploy the optional FastAPI server in `backend/` as a Python function.)

## API additions

- `GET /api/disturbances`, `POST /api/disturbance/clear` (0.5.1)

- `GET /api/subsystems/low-load`
- `POST /api/subsystems/low-load/target` with `{"key":"load_pct","value":50}`
- `POST /api/subsystems/low-load/mapping` with `{"mill_to_zone":{"A":1,"B":2,"C":3,"D":4,"E":5,"F":6}}`

## Validation

Run backend tests:

```bash
cd boiler_simulator/backend
python -m unittest -v
```

All engineering coefficients and limits are illustrative training placeholders. This is not an OEM-grade digital twin, validated combustion model, protection system, or live DCS. Review `ENGINEERING_MODEL_NOTES_0_5.md` before use.
