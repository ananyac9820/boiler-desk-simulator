# Prototype 0.4 – Engineering model notes

## Scope
Prototype 0.4 extends the isolated 660 MW reference trainer with (1) coal ultimate-analysis-based stoichiometric-air estimation, (2) explicit six-mill-to-six-conceptual-zone fuel assignment, and (3) reduced-order furnace/convective-pass heat-absorption sections. It remains a pedagogical lumped model.

## Fuel assay
`backend/app/fuel_assay.py` accepts as-received ultimate analysis in wt% plus GCV. The seven proximate/ultimate mass entries (C, H, O, N, S, moisture, ash) must total 100 wt% within 0.15 percentage points. Stoichiometric oxygen is estimated as `2.667 C + 8 H + S - O` kg O2/kg fuel, using elemental mass fractions; theoretical air divides by 0.232 oxygen mass fraction in dry air. This is a simplified complete-combustion calculation; it does not account for fuel-bound oxygen speciation, sulphur retention, unburned carbon, leakage, humidity, or actual air composition.

API: `GET /api/fuel-assay`, `POST /api/fuel-assay`.
Example payload:
```json
{
  "carbon_wt_pct": 48.0,
  "hydrogen_wt_pct": 3.2,
  "oxygen_wt_pct": 9.0,
  "nitrogen_wt_pct": 1.0,
  "sulphur_wt_pct": 0.5,
  "moisture_wt_pct": 8.0,
  "ash_wt_pct": 30.3,
  "gcv_mj_kg": 18.0
}
```

## Combustion zones
Each of the six mill records is associated with a numbered *conceptual* firing zone A–F. Mill coal flow is exposed per zone; secondary air is distributed over six equal conceptual zones and can be biased for teaching air maldistribution. These are not actual burner elevations, mill-to-burner pipes, corner/register groups, or OEM burner geometry. PA/coal ratio, O2, CO, FEGT and flame stability remain reduced-order response indicators.

## Heat-transfer sections
`backend/app/heat_transfer.py` splits the illustrative fuel heat release into furnace radiant, platen SH, primary SH, final SH, RH, economiser and APH absorption buckets with first-order thermal lags. Stack temperature and slagging/fouling tendency indices respond to load, excess air, FEGT, ash and moisture. These indices are not actual heat flux, tube-metal temperature, ash-fusion calculations, deposit thickness, or a detailed gas-side pressure-drop model. The absorbed-heat fraction is the sum of these modeled buckets divided by fuel heat release; the residual is not resolved into a validated loss breakdown.

API: `GET /api/subsystems/heat-transfer`.

## Validation status
- 16 Python unit tests pass, including finite-state, six-zone, fuel-assay validation, and heat-transfer response checks.
- Frontend production build has not been verified; npm dependency installation timed out in this environment.
- No OEM curves, actual coal laboratory report, burner arrangement, mill-to-burner mapping, calibrated instruments, tube geometry, pressure-part design, or protection matrices are loaded.
- No live DCS interface or control path exists.

## Before plant-specific training
Obtain approved unit P&IDs, OEM boiler design data, fuel assay and grindability/fineness reports, mill performance test data, burner/register arrangement, air-flow calibration, furnace/FEGT measurement basis, SH/RH/economiser/APH performance data, POG results, DCS cause-and-effect and operating procedures. Validate each model against independent operating/test points and have plant engineering, OEM and training authorities approve the training limits and scenarios.
