"""Transport-independent simulator service.

The same service object is used by the FastAPI backend (app.main) and by the
in-browser Pyodide engine (frontend/src/engine.js), so both run exactly the same
Python model. All values remain illustrative training placeholders.
"""
from .simulation import BoilerModel, SCENARIOS, DISTURBANCES

VERSION = "0.5.1"


class CommandError(ValueError):
    """Raised for operator commands rejected by the training model."""
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class SimulatorService:
    def __init__(self):
        self.model = BoilerModel()
        self.action_log = []
        self.active_scenario = None

    # ---- read-only ----------------------------------------------------
    def health(self):
        return {"status": "ok", "version": VERSION, "mode": "isolated_training_only"}

    def configuration(self):
        return {"boiler": "660 MW supercritical, spiral water wall (reference configuration)",
                "mills": 6, "mill_type": "bowl mill", "fans": {"ID": 2, "FD": 2, "PA": 2},
                "values": "illustrative placeholders pending plant validation"}

    def state(self):
        return self.model.snapshot()

    def scenarios(self):
        return SCENARIOS

    def disturbances(self):
        return DISTURBANCES

    def step(self, dt=1.0):
        return self.model.step(dt)

    # ---- commands -----------------------------------------------------
    def _log(self, **entry):
        entry["t"] = round(self.model.elapsed, 1)
        self.action_log.append(entry)
        self.action_log = self.action_log[-300:]

    def _guard(self, fn, *args):
        try:
            return fn(*args)
        except (ValueError, TypeError) as e:
            raise CommandError(str(e))

    def control(self, key, value):
        self._guard(self.model.set_control, key, value)
        self._log(type="control", key=key, value=value)
        return {"ok": True, "state": self.model.snapshot()}

    def once_through_control(self, key, value):
        self._guard(self.model.set_control, "ot_" + key, value)
        self._log(type="once_through_control", key=key, value=value)
        return {"ok": True, "state": self.model.snapshot()}

    def combustion_control(self, key, value):
        self._guard(self.model.set_control, "comb_" + key, value)
        self._log(type="combustion_control", key=key, value=value)
        return {"ok": True, "state": self.model.snapshot()}

    def mill(self, name, command, value=0):
        self._guard(self.model.set_mill, name, command, value)
        self._log(type="mill", name=name, command=command, value=value)
        return {"ok": True, "state": self.model.snapshot()}

    def fan(self, name, command, value=0):
        self._guard(self.model.set_fan, name, command, value)
        self._log(type="fan", name=name, command=command, value=value)
        return {"ok": True, "state": self.model.snapshot()}

    def low_load_target(self, key, value):
        if key != "load_pct":
            raise CommandError("Expected key=load_pct")
        result = self.model.low_load.set_target(value, self.model.mills)
        self._log(type="low_load_target", load_pct=value)
        return {"ok": True, "low_load": result, "state": self.model.snapshot()}

    def low_load_mapping(self, mill_to_zone):
        if isinstance(mill_to_zone, dict):
            try:
                mill_to_zone = {k: int(v) for k, v in mill_to_zone.items()}
            except (TypeError, ValueError):
                raise CommandError("Conceptual zone numbers must be integers 1 through 6")
        result = self._guard(self.model.low_load.set_mapping, mill_to_zone)
        self._log(type="mill_to_zone_mapping", mapping=result["mill_to_zone"])
        return {"ok": True, "low_load": result, "state": self.model.snapshot()}

    def fuel_assay(self):
        return self.model.combustion.fuel.snapshot()

    def update_fuel_assay(self, payload):
        result = self._guard(self.model.combustion.set_fuel_assay, payload)
        self._log(type="fuel_assay_update", values=payload)
        return {"ok": True, "fuel_assay": result}

    def disturbance(self, fault):
        self._guard(self.model.inject, fault)
        self._log(type="disturbance", fault=fault)
        return {"ok": True, "state": self.model.snapshot()}

    def clear_disturbances(self):
        self.model.clear_faults()
        self._log(type="disturbances_cleared")
        return {"ok": True, "state": self.model.snapshot()}

    def start_scenario(self, scenario_id):
        sc = next((x for x in SCENARIOS if x["id"] == int(scenario_id)), None)
        if not sc:
            raise CommandError("Scenario not found", 404)
        self.model = BoilerModel()
        self.active_scenario = sc
        if sc["fault"]:
            self.model.inject(sc["fault"])
        if "load_pct" in sc:
            self.model.low_load.set_target(sc["load_pct"], self.model.mills)
        self.action_log = []
        self._log(type="scenario_start", scenario=sc["name"])
        return {"ok": True, "scenario": sc, "state": self.model.snapshot()}

    def reset(self):
        self.model = BoilerModel()
        self.active_scenario = None
        self.action_log = []
        return {"ok": True, "state": self.model.snapshot()}

    def report(self):
        s = self.model.snapshot()
        score = 100
        deductions = []

        def deduct(points, text):
            nonlocal score
            score -= points
            deductions.append({"points": points, "reason": text})

        if s["alarm"] != "NORMAL":
            deduct(25, "Unresolved process alarm at report time: " + s["alarm"])
        if not s["flame_stable"]:
            deduct(20, "Flame stability not restored")
        if abs(s["furnace_pressure_pa"] + 120) > 200:
            deduct(20, "Furnace draft outside illustrative assessment band (-320 to +80 Pa)")
        if s["mills_running"] < 2:
            deduct(20, "Fewer than two mills available in training model")
        if s["main_steam_temp_c"] > 575:
            deduct(10, "Main steam temperature above illustrative 575 °C band")
        if not 2.0 <= s["oxygen_pct"] <= 6.0:
            deduct(5, "Furnace exit O₂ outside illustrative 2–6 % band")
        operator_actions = [a for a in self.action_log if a["type"] not in ("scenario_start",)]
        if self.active_scenario and self.active_scenario.get("fault") and not operator_actions:
            deduct(10, "No operator response recorded after the disturbance")
        score = max(0, score)
        return {"score": score,
                "competency": "Competent" if score >= 80 else "Needs coaching",
                "scenario": self.active_scenario,
                "elapsed_s": round(self.model.elapsed, 1),
                "actions": self.action_log,
                "events": self.model.events,
                "final_state": s,
                "deductions": deductions,
                "notice": "Illustrative rule-based score only. Not suitable for certification until a validated event-based rubric and approved plant limits are configured."}
