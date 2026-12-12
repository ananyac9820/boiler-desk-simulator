# Version 0.5 engineering model notes

## Scope added

Version 0.5 adds a reduced-order low-load and flexible-operation training layer:

- Five selectable training load cases: 30%, 40%, 50%, 75%, and 100% of the 660 MW reference rating.
- A training load request is converted to a coal-flow request using the existing illustrative 145 t/h at 330 MW scaling relationship.
- The requested coal flow is distributed evenly across mills that are already running. The model does not start mills automatically and does not encode a minimum stable mill combination.
- Individual mill coal contributions can be assigned to six conceptual burner zones using a configurable mill-to-zone mapping.
- The combustion model now aggregates each mill's coal flow into the selected conceptual zone.
- Additional model outputs include load tracking error, observed ramp rate, mill loading spread, firing balance index, low-load combustion index, and gas-side LTSH/final-SH temperature proxies.
- Five training scenarios (IDs 21–25) provide the selectable load cases.

## Important model boundaries

All values and coefficients are illustrative. Load-to-coal scaling is not a validated heat-rate curve. The five load cases are training points, not recommended dispatch targets or approved operating envelopes. The burner-zone map defaults to a one-to-one conceptual mapping (A→1, …, F→6); actual mill-to-burner pipe distribution and burner elevation arrangement must be entered from approved plant drawings. The LTSH and final-SH values are gas-side temperature proxies, not tube-metal or steam temperatures. Indices are training indicators, not protection thresholds or operating limits.

No plant-approved minimum mill count or minimum stable load is encoded. The inherited training flame-status calculation contains a generic two-active-mill heuristic; it is not an OEM permissive, flame-scanner criterion, protection threshold or operating recommendation. No purge logic, burner management sequence, trip setpoint, fan curve or plant-specific ramp limit has been introduced. No live DCS connectivity or control output exists.

## Validation required before plant-specific training

1. Replace load/coal scaling with unit-specific corrected performance and heat-balance data.
2. Validate mill capacities, feeder calibration, PA flow measurement, mill outlet temperature/DP/current curves, and actual mill-to-burner mapping.
3. Validate air-register/OFA distribution and O2/CO measurement locations against DCS drawings and commissioning data.
4. Validate FEGT estimation against available test data and gas-side temperature measurements; calibrate LTSH/SH gas-path and steam-side responses against POG/OEM curves.
5. Have plant operations, boiler OEM/engineering, C&I and safety teams review all assumptions and scenario objectives.

This model is for isolated educational simulation only and must not be used to direct actual plant operation or certify operator competence.
