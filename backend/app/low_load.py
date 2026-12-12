"""Low-load and flexible-operation training model (reduced order).

All load/coal relationships and thermal indices are illustrative training
coefficients. They are not OEM limits, minimum stable mill counts, protection
thresholds, or operating recommendations. Burner-zone mapping must be replaced
with the selected unit's verified mill/burner arrangement before site training.
"""
from dataclasses import dataclass, asdict
import math

@dataclass
class LowLoadState:
    target_load_pct: float = 50.0
    target_load_mw: float = 330.0
    load_band: str = "50% TRAINING CASE"
    target_coal_tph: float = 145.0
    actual_coal_tph: float = 145.0
    coal_per_active_mill_tph: float = 48.3
    load_tracking_error_mw: float = 0.0
    observed_ramp_rate_mw_min: float = 0.0
    mill_loading_spread_pct: float = 0.0
    mill_firing_balance_index: float = 100.0
    low_load_combustion_index: float = 90.0
    ltsh_gas_inlet_temp_proxy_c: float = 850.0
    ltsh_gas_outlet_temp_proxy_c: float = 650.0
    final_sh_gas_inlet_temp_proxy_c: float = 780.0
    gas_temperature_distribution_index: float = 50.0
    operating_note: str = "ILLUSTRATIVE TRAINING MODEL — verify unit procedures"

class LowLoadModel:
    PRESETS = [30, 40, 50, 75, 100]
    def __init__(self):
        self.s = LowLoadState()
        # Conceptual one-to-one mapping only; not an OEM burner elevation map.
        self.mill_to_zone = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6}
        self._last_load = 330.0
        self._last_zone_fuel = [0.0] * 6

    def set_target(self, load_pct, mills):
        p = max(0.0, min(100.0, float(load_pct)))
        self.s.target_load_pct = p
        self.s.target_load_mw = 660.0 * p / 100.0
        self.s.target_coal_tph = 145.0 * (self.s.target_load_mw / 330.0)
        active = [m for m in mills.values() if m.running and not m.trip]
        # Training demand distribution only. It does not imply an approved
        # minimum mill combination or mill operating range.
        if active:
            per_mill = self.s.target_coal_tph / len(active)
            for m in active:
                m.feeder_pct = max(0.0, min(100.0, per_mill / 0.72))
        self.s.load_band = f"{p:g}% TRAINING CASE"
        return self.snapshot()

    def set_mapping(self, mapping):
        if not isinstance(mapping, dict) or set(mapping) != set("ABCDEF"):
            raise ValueError("Mapping must specify mills A through F")
        vals = list(mapping.values())
        if any(not isinstance(v, int) or v < 1 or v > 6 for v in vals):
            raise ValueError("Conceptual zone numbers must be integers 1 through 6")
        self.mill_to_zone = dict(mapping)
        return self.snapshot()

    def step(self, dt, load_mw, coal_tph, mills, combustion, heat_transfer):
        dt = max(.1, min(5.0, float(dt)))
        active = [m for m in mills if m.get("running") and not m.get("trip")]
        coal_by_mill = {m["name"]: max(0.0, float(m.get("coal_tph", 0))) for m in active}
        self.s.actual_coal_tph = max(0.0, float(coal_tph))
        self.s.coal_per_active_mill_tph = self.s.actual_coal_tph / max(1, len(active))
        self.s.load_tracking_error_mw = self.s.target_load_mw - float(load_mw)
        self.s.observed_ramp_rate_mw_min = (float(load_mw) - self._last_load) / dt * 60.0
        self._last_load = float(load_mw)
        if active:
            vals = list(coal_by_mill.values())
            avg = sum(vals) / len(vals)
            self.s.mill_loading_spread_pct = (max(vals)-min(vals))/max(1.0, avg)*100.0
        else:
            self.s.mill_loading_spread_pct = 0.0
        self.s.mill_firing_balance_index = max(0.0, min(100.0, 100.0-self.s.mill_loading_spread_pct))
        flame = float(combustion.get("flame_stability_index", 0.0))
        pa_ratio = float(combustion.get("primary_air_to_mill_ratio", 0.0))
        excess = float(combustion.get("excess_air_pct", 0.0))
        active_factor = min(1.0, len(active)/3.0)
        ratio_factor = max(0.0, 100.0-abs(pa_ratio-1.25)*35.0)
        excess_factor = max(0.0, 100.0-abs(excess-18.0)*1.2)
        idx = .45*flame + .25*ratio_factor + .20*excess_factor + .10*self.s.mill_firing_balance_index
        self.s.low_load_combustion_index = max(0.0, min(100.0, idx * (.65 + .35*active_factor)))
        fegt = float(combustion.get("furnace_exit_gas_temp_c", 850.0))
        load_fraction = max(0.0, min(1.0, float(load_mw)/660.0))
        zone_temps = [fegt + (i-2.5)*float(combustion.get("zone_temperature_spread_c", 0.0)) for i in range(6)]
        self.s.ltsh_gas_inlet_temp_proxy_c = fegt - 90.0 - (1.0-load_fraction)*35.0
        self.s.ltsh_gas_outlet_temp_proxy_c = self.s.ltsh_gas_inlet_temp_proxy_c - (105.0 + 25.0*load_fraction)
        self.s.final_sh_gas_inlet_temp_proxy_c = fegt - 35.0
        self.s.gas_temperature_distribution_index = max(0.0, min(100.0, 100.0-abs(max(zone_temps)-min(zone_temps))*.35))
        self._last_zone_fuel = [0.0]*6
        for name, flow in coal_by_mill.items():
            zone = self.mill_to_zone[name]-1
            self._last_zone_fuel[zone] += flow
        p = self.s.target_load_pct
        self.s.load_band = "LOW-LOAD TRAINING" if p <= 40 else ("MID-LOAD TRAINING" if p <= 75 else "HIGH-LOAD TRAINING")
        self.s.operating_note = "Conceptual model only. No plant operating limit, minimum stable mill count or protection threshold is encoded."
        return self.snapshot()

    def snapshot(self):
        d = asdict(self.s)
        d["mill_to_zone"] = dict(self.mill_to_zone)
        d["zone_fuel_tph"] = [round(x, 2) for x in self._last_zone_fuel]
        return d
