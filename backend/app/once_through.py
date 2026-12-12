"""Reduced-order once-through boiler thermal model for isolated operator training.

All coefficients and reference values are illustrative. This is NOT a validated
thermo-hydraulic model, OEM model, safety logic, or source of operating limits.
"""
from dataclasses import dataclass, asdict
import math

@dataclass
class OnceThroughState:
    feedwater_flow_tph: float = 1050.0
    economiser_outlet_temp_c: float = 300.0
    economiser_outlet_enthalpy_kj_kg: float = 1320.0
    waterwall_outlet_enthalpy_kj_kg: float = 2050.0
    separator_inlet_quality: float = 0.78
    separator_pressure_mpa: float = 17.0
    separator_temp_c: float = 350.0
    separator_mode: str = "WET_STARTUP"
    recirculation_flow_tph: float = 220.0
    superheater_inlet_temp_c: float = 430.0
    main_steam_temp_c: float = 560.0
    main_steam_pressure_mpa: float = 17.0
    main_steam_flow_tph: float = 1000.0
    reheater_inlet_temp_c: float = 330.0
    reheat_outlet_temp_c: float = 560.0
    reheat_pressure_mpa: float = 3.5
    furnace_wall_energy_index: float = 65.0
    thermal_balance_error_pct: float = 0.0
    status: str = "ILLUSTRATIVE MODEL"

class OnceThroughBoiler:
    """Lumped enthalpy/thermal-inertia model; no spatial tube circuit solution."""
    def __init__(self):
        self.s = OnceThroughState()
        self.controls = {"feedwater_bias_pct": 0.0, "ms_spray_pct": 8.0,
                         "rh_spray_pct": 3.0, "recirc_bias_pct": 0.0}
        self._mw = 330.0

    @staticmethod
    def lag(x, target, dt, tau):
        return x + (target-x)*(1-math.exp(-dt/max(.1,tau)))

    def set_control(self, key, value):
        limits = {"feedwater_bias_pct":(-15,15), "ms_spray_pct":(0,35),
                  "rh_spray_pct":(0,25), "recirc_bias_pct":(-30,30)}
        if key not in limits: raise ValueError("Unknown once-through control")
        lo,hi=limits[key]; self.controls[key]=max(lo,min(hi,float(value)))

    def step(self, dt, load_mw, coal_tph, heat_input_mw, fegt_c, reheat_gas_factor=1.0):
        s=self.s; dt=max(.1,min(5,float(dt))); load=max(0,min(660,load_mw))
        load_frac=load/660.0
        # Training proxy for sliding-pressure operation; not an operating curve.
        p_target=5.0+12.0*load_frac
        s.main_steam_pressure_mpa=self.lag(s.main_steam_pressure_mpa,p_target,dt,75)
        s.separator_pressure_mpa=self.lag(s.separator_pressure_mpa,p_target,dt,80)
        fw_target=max(80, 250+load*2.0)*(1+self.controls['feedwater_bias_pct']/100)
        s.feedwater_flow_tph=self.lag(s.feedwater_flow_tph,fw_target,dt,35)
        # Reduced enthalpy rise: fuel heat transferred to water/steam after a
        # configurable illustrative absorption fraction and thermal storage.
        firing=max(0,heat_input_mw)
        useful_mw=firing*0.84
        fw_kg_s=s.feedwater_flow_tph/3.6
        dh_kjkg=(useful_mw*1000/max(1,fw_kg_s))
        h_eco_target=1320+max(0,min(120,load*.10))
        s.economiser_outlet_enthalpy_kj_kg=self.lag(s.economiser_outlet_enthalpy_kj_kg,h_eco_target,dt,55)
        s.economiser_outlet_temp_c=self.lag(s.economiser_outlet_temp_c,275+load*.055,dt,65)
        h_ww_target=min(2850,s.economiser_outlet_enthalpy_kj_kg+dh_kjkg*.62)
        s.waterwall_outlet_enthalpy_kj_kg=self.lag(s.waterwall_outlet_enthalpy_kj_kg,h_ww_target,dt,45)
        # Quality proxy is bounded and only represents transition toward dryout.
        quality_target=max(.05,min(1.0,(s.waterwall_outlet_enthalpy_kj_kg-1200)/1500))
        s.separator_inlet_quality=self.lag(s.separator_inlet_quality,quality_target,dt,40)
        wet=load < 0.30*660 or s.separator_inlet_quality < .94
        s.separator_mode="WET_STARTUP" if wet else "DRY_ONCE_THROUGH"
        recirc_target=(max(0,1-s.separator_inlet_quality)*s.feedwater_flow_tph*0.72 if wet else 0)
        recirc_target*=max(.5,1+self.controls['recirc_bias_pct']/100)
        s.recirculation_flow_tph=self.lag(s.recirculation_flow_tph,recirc_target,dt,30)
        s.separator_temp_c=self.lag(s.separator_temp_c,330+load*.105,dt,70)
        s.superheater_inlet_temp_c=self.lag(s.superheater_inlet_temp_c,390+min(75,fegt_c*.045),dt,65)
        # SH outlet target combines gas-side heat, firing/load and spray cooling.
        ms_target=550+load_frac*15+(fegt_c-1050)*.02-self.controls['ms_spray_pct']*.25
        s.main_steam_temp_c=self.lag(s.main_steam_temp_c,max(400,min(610,ms_target)),dt,85)
        steam_flow_target=min(s.feedwater_flow_tph, 250+load*2.0)
        s.main_steam_flow_tph=self.lag(s.main_steam_flow_tph,steam_flow_target,dt,65)
        s.reheater_inlet_temp_c=self.lag(s.reheater_inlet_temp_c,300+load_frac*55,dt,75)
        rh_target=550+load_frac*12+(fegt_c-1050)*.015*reheat_gas_factor-self.controls['rh_spray_pct']*.20
        s.reheat_outlet_temp_c=self.lag(s.reheat_outlet_temp_c,max(400,min(610,rh_target)),dt,95)
        s.reheat_pressure_mpa=self.lag(s.reheat_pressure_mpa,1.0+load_frac*3.0,dt,80)
        wall_target=max(0,min(100,25+load_frac*65+(fegt_c-1050)*.025))
        s.furnace_wall_energy_index=self.lag(s.furnace_wall_energy_index,wall_target,dt,120)
        # Diagnostic residual is deliberately a normalized model closure proxy.
        s.thermal_balance_error_pct=max(-25,min(25,(useful_mw - fw_kg_s*max(0,dh_kjkg))/max(1,useful_mw)*100))
        s.status="ILLUSTRATIVE REDUCED-ORDER MODEL — NOT VALIDATED"
        return self.snapshot()

    def snapshot(self):
        return {**asdict(self.s), "controls":dict(self.controls)}
