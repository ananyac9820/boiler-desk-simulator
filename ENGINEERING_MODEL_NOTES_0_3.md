# Engineering model notes — Prototype 0.3

## Scope and safety boundary

Prototype 0.3 adds two independently implemented reduced-order training subsystems:

1. A once-through water/steam enthalpy and thermal-inertia model.
2. A six-zone, six-bowl-mill coupled combustion model.

These are **illustrative pedagogical models**, not high-fidelity thermo-hydraulic or CFD models, OEM models, protection logic, plant operating guidance, or validated digital twins. No coefficient, value, range, target, or displayed status is an approved operating limit or setpoint. No live DCS/PLC/plant OT interface exists.

## Once-through boiler model

File: `backend/app/once_through.py`

The reduced-order path is:

`Feedwater → Economiser → Spiral water-wall → Separator/start-up mode → Superheater → Main steam → Reheater`

Included state variables:

- Feedwater mass-flow proxy.
- Economiser outlet temperature and enthalpy proxy.
- Water-wall outlet enthalpy proxy.
- Separator inlet quality proxy, pressure, temperature and wet/dry training mode.
- Recirculation-flow proxy for wet-startup mode.
- Superheater inlet and main-steam outlet temperature.
- Main-steam pressure and flow.
- Reheater inlet/outlet temperatures and reheat pressure.
- Furnace-wall thermal storage index.
- Normalized model energy-closure diagnostic.

Dynamic behaviour uses first-order lags to represent process inertia. Fuel heat input is coupled to a simplified useful-heat fraction; feedwater flow is load-related; the enthalpy rise is distributed to a water-wall outlet proxy; separator quality controls a wet-startup/dry-once-through state indicator; steam temperatures respond to load, FEGT and illustrative spray demands.

The model does **not** solve IAPWS steam properties, pressure-dependent saturation states, two-phase flow, parallel tube circuit flow distribution, critical heat flux, dryout margin, separator inventory/separation efficiency, recirculation pump curves, tube metal temperatures, stage-by-stage SH/RH heat transfer, attemperator spray evaporation, drains, bypasses, turbine extraction, or validated sliding-pressure control curves. The wet/dry state is a training proxy, not a plant sequence permissive.

Controls exposed for experiments:

- `feedwater_bias_pct`
- `ms_spray_pct`
- `rh_spray_pct`
- `recirc_bias_pct`

## Combustion model

File: `backend/app/combustion.py`

The reduced-order model couples individual running mill coal and PA flows with total PA/SA delivery and six generic computational burner zones. It estimates:

- PA-to-coal ratio from active mill measurements.
- Stoichiometric air and excess-air proxies.
- Furnace-exit O2 and CO trends.
- Fuel heat-release proxy from coal flow and illustrative coal calorific value.
- FEGT proxy from firing rate, excess air, generic zone maldistribution and burner-tilt input.
- Burner-zone air distribution and a bounded flame-stability training index.

Controls exposed for experiments:

- `secondary_air_bias_pct`
- `ofa_pct`
- `air_distribution_bias_pct`
- `coal_quality_mj_kg`

The six zones are generic software zones, **not** a claim about the actual burner elevation/register arrangement. OFA is displayed as a fraction/control input but the current implementation does not yet resolve physical OFA port geometry or mixing. No burner management system sequence, flame scanner voting, mill purge logic, burner elevation mapping, air register curves, coal ultimate analysis, moisture, fineness, volatile matter, unburnt carbon, slagging/fouling chemistry, air leakage, fan curves, or calibrated O2/CO measurement locations are implemented.

## Integration and APIs

The simulator's main time step calls the combustion model first, then passes its FEGT proxy and the boiler firing/load state into the once-through model. Their snapshots are included in `/api/state` and WebSocket trend messages.

- `GET /api/subsystems/once-through`
- `POST /api/subsystems/once-through/control` with `{ "key": "ms_spray_pct", "value": 8 }`
- `GET /api/subsystems/combustion`
- `POST /api/subsystems/combustion/control` with `{ "key": "ofa_pct", "value": 12 }`

The existing `/api/control` endpoint also accepts prefixed controls (`ot_...`, `comb_...`).

## Verification performed

The backend unit suite covers subsystem state exposure, finite numeric values, six-zone output, control clamping, and disturbance propagation, in addition to the previous mill/fan tests. Run:

```bash
cd backend
python -m unittest discover -s . -p 'test_*.py'
```

The React production build has not been run in this environment because frontend dependencies were not installed. Install dependencies and run `npm run build` before deployment.

## Required validation before instructor-led formal training

1. Confirm the exact unit OEM, boiler design, separator/start-up arrangement, burner elevations, mill-to-burner mapping, air system, SH/RH arrangement and instrumentation locations.
2. Load approved P&IDs, heat balance, boiler design data, pressure-part drawings, coal design envelope, commissioning data, POG test data and validated historian tags.
3. Replace placeholder coal properties and heat-transfer factors with reviewed plant-specific data; use a validated steam-property library and pressure-dependent thermodynamic states.
4. Validate mass and energy balances over startup, low-load, normal-load and ramp conditions, including multiple mill combinations.
5. Compare transient responses with historian trends and OEM/commissioning curves; document model residuals and uncertainty.
6. Independently review all alarms, permissives, trips and sequences with Operations, C&I, Boiler Design and Protection teams. Do not derive protection logic from this model.
7. Keep certification scoring disabled until an approved competency rubric is implemented.

**Never use this training prototype to determine real-unit setpoints, protection thresholds, operating actions, or equipment limits.**
