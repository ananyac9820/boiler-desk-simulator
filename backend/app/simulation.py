"""660 MW supercritical boiler training model.

All coefficients, limits and initial values are ILLUSTRATIVE placeholders. This
is a lumped-parameter training model, not an OEM design model or protection model.
No live DCS interface is provided.
"""
from dataclasses import dataclass, asdict
from typing import Dict, Any, List
import math, time
from .once_through import OnceThroughBoiler
from .combustion import CombustionModel
from .heat_transfer import HeatTransferModel
from .low_load import LowLoadModel

MILL_NAMES = ["A", "B", "C", "D", "E", "F"]
FAN_NAMES = ["ID-1", "ID-2", "FD-1", "FD-2", "PA-1", "PA-2"]

@dataclass
class Mill:
    name: str
    running: bool = False
    feeder_pct: float = 0.0
    coal_tph: float = 0.0
    pa_flow_tph: float = 0.0
    outlet_temp_c: float = 68.0
    differential_pressure_kpa: float = 1.0
    motor_current_pct: float = 0.0
    seal_air_ok: bool = True
    trip: bool = False
    alarm: str = "STANDBY"

@dataclass
class Fan:
    name: str
    running: bool = True
    demand_pct: float = 55.0
    actual_pct: float = 55.0
    current_pct: float = 55.0
    trip: bool = False
    alarm: str = "NORMAL"

@dataclass
class State:
    load_mw: float = 330.0
    coal_flow_tph: float = 145.0
    pa_flow_tph: float = 185.0
    sa_flow_tph: float = 885.0
    total_air_flow_tph: float = 1070.0
    oxygen_pct: float = 4.0
    co_ppm: float = 45.0
    furnace_pressure_pa: float = -120.0
    furnace_temp_c: float = 1050.0
    fegt_c: float = 1050.0
    main_steam_temp_c: float = 560.0
    reheat_temp_c: float = 560.0
    main_steam_pressure_mpa: float = 17.0
    separator_temp_c: float = 390.0
    economiser_outlet_temp_c: float = 300.0
    aph_outlet_gas_temp_c: float = 145.0
    aph_outlet_air_temp_c: float = 285.0
    windbox_pressure_kpa: float = 3.5
    mill_outlet_temp_c: float = 75.0
    mill_dp_kpa: float = 3.2
    id_fan_pct: float = 55.0
    fd_fan_pct: float = 55.0
    pa_fan_pct: float = 55.0
    spray_pct: float = 8.0
    mills_running: int = 3
    flame_stable: bool = True
    furnace_heat_input_mw: float = 0.0
    boiler_efficiency_pct: float = 88.0
    alarm: str = "NORMAL"
    simulation_time_s: float = 0.0

class BoilerModel:
    """Coupled illustrative lumped model with individual mills and fans."""
    def __init__(self):
        self.s = State()
        self.once_through = OnceThroughBoiler()
        self.combustion = CombustionModel()
        self.heat_transfer = HeatTransferModel()
        self.low_load = LowLoadModel()
        self.mills = {n: Mill(name=n, running=(i < 3), feeder_pct=(67.0 if i < 3 else 0.0),
                              coal_tph=(48.3 if i < 3 else 0.0), pa_flow_tph=(61.7 if i < 3 else 0.0),
                              outlet_temp_c=75.0 if i < 3 else 68.0,
                              differential_pressure_kpa=3.2 if i < 3 else 1.0,
                              motor_current_pct=62.0 if i < 3 else 0.0,
                              alarm="RUNNING" if i < 3 else "STANDBY") for i,n in enumerate(MILL_NAMES)}
        self.fans = {n: Fan(name=n, demand_pct=55.0, actual_pct=55.0, current_pct=55.0) for n in FAN_NAMES}
        self.controls = {"sa":885.0, "spray":8.0, "burner_tilt":0.0, "ofa":12.0}
        self.faults: Dict[str, bool] = {}
        self.last = time.time(); self.elapsed = 0.0
        self.events: List[dict] = []

    def set_control(self, key: str, value: float):
        # Backward-compatible aggregate controls plus common loops.
        value=float(value)
        if key == "coal":
            active=[m for m in self.mills.values() if m.running and not m.trip]
            each=max(0,min(100,value/(max(1,len(active))*0.72)))
            for m in active: m.feeder_pct=each
            self._event("CONTROL", "Aggregate coal demand changed", value=value)
            return
        if key == "pa":
            active=[m for m in self.mills.values() if m.running and not m.trip]
            for m in active: m.pa_flow_tph=max(0,min(130,value/max(1,len(active))))
            return
        aliases={"id":"ID-1", "fd":"FD-1", "pa_fan":"PA-1"}
        if key in aliases:
            group=key.upper()
            names=[n for n in self.fans if n.startswith(group+"-")]
            for n in names: self.fans[n].demand_pct=max(0,min(100,value))
            return
        if key.startswith("ot_"):
            self.once_through.set_control(key[3:], value); return
        if key.startswith("comb_"):
            self.combustion.set_control(key[5:], value); return
        limits = {"sa":(0,1600), "spray":(0,35), "burner_tilt":(-30,30), "ofa":(0,30)}
        if key not in limits: raise ValueError("Unknown common control")
        lo,hi=limits[key]; self.controls[key]=max(lo,min(hi,value))
        # Preserve existing DCS faceplate controls while routing them into the
        # dedicated subsystem models as the single source of truth.
        if key == "spray": self.once_through.set_control("ms_spray_pct", self.controls[key])
        if key == "ofa": self.combustion.set_control("ofa_pct", self.controls[key])
        self._event("CONTROL", f"{key} demand changed", key=key, value=self.controls[key])

    def set_mill(self, name: str, command: str, value: float = 0):
        if name not in self.mills: raise ValueError("Unknown mill")
        m=self.mills[name]
        if command == "start":
            if m.trip: raise ValueError("Mill trip latched; instructor reset required")
            m.running=True; m.alarm="RUNNING"; self._event("EQUIPMENT", f"Mill {name} start command accepted")
        elif command == "stop":
            m.running=False; m.feeder_pct=0; m.coal_tph=0; m.alarm="STOPPED"; self._event("EQUIPMENT", f"Mill {name} stop command")
        elif command == "feeder":
            if not m.running: raise ValueError("Feeder demand rejected: mill is not running")
            m.feeder_pct=max(0,min(100,float(value)))
        elif command == "trip_reset":
            m.trip=False; m.alarm="STOPPED"; m.running=False; m.feeder_pct=0
        else: raise ValueError("Unknown mill command")

    def set_fan(self, name: str, command: str, value: float = 0):
        if name not in self.fans: raise ValueError("Unknown fan")
        f=self.fans[name]
        if command == "start":
            if f.trip: raise ValueError("Fan trip latched; instructor reset required")
            f.running=True; f.alarm="RUNNING"
        elif command == "stop": f.running=False; f.demand_pct=0; f.alarm="STOPPED"
        elif command == "speed":
            if not f.running: raise ValueError("Fan speed demand rejected: fan is stopped")
            f.demand_pct=max(0,min(100,float(value)))
        elif command == "trip_reset": f.trip=False; f.running=False; f.demand_pct=0; f.alarm="STOPPED"
        else: raise ValueError("Unknown fan command")
        self._event("EQUIPMENT", f"{name}: {command}", value=value)

    def inject(self, fault: str):
        if fault not in DISTURBANCE_IDS: raise ValueError("Unknown training disturbance")
        self.faults[fault]=True
        if fault in ("mill_trip","multiple_mill_trip"):
            targets=["C"] if fault=="mill_trip" else ["C","D"]
            for n in targets:
                self.mills[n].trip=True; self.mills[n].running=False; self.mills[n].feeder_pct=0; self.mills[n].alarm="TRIPPED"
        if fault.endswith("fan_trip"):
            group=fault.replace("_trip","").upper()
            prefix=group+"-"
            for n,f in self.fans.items():
                if n.startswith(prefix): f.trip=True; f.running=False; f.actual_pct=0; f.alarm="TRIPPED"
        self._event("DISTURBANCE", f"Training disturbance injected: {fault}")

    def clear_faults(self):
        self.faults.clear()
        for m in self.mills.values():
            if m.trip: m.trip=False; m.running=False; m.feeder_pct=0; m.alarm="STOPPED"
        for f in self.fans.values():
            if f.trip: f.trip=False; f.running=False; f.demand_pct=0; f.actual_pct=0; f.alarm="STOPPED"

    def _event(self, kind, message, **extra):
        self.events.append({"t":round(self.elapsed,1),"type":kind,"message":message,**extra})
        self.events=self.events[-200:]

    @staticmethod
    def _lag(current, target, dt, tau):
        return current+(target-current)*(1-math.exp(-dt/max(0.1,tau)))

    def step(self, dt=1.0):
        s=self.s; dt=max(.1,min(5,float(dt)))
        # Equipment response and individual mill fuel preparation.
        for f in self.fans.values():
            target=f.demand_pct if f.running and not f.trip else 0.0
            f.actual_pct=self._lag(f.actual_pct,target,dt,8)
            f.current_pct=(f.actual_pct*0.82 if f.running else 0.0)
            f.alarm="RUNNING" if f.running else ("TRIPPED" if f.trip else "STOPPED")
        feeder_total=0.0; mill_pa=0.0; active=0
        for m in self.mills.values():
            if m.running and not m.trip:
                active+=1
                m.coal_tph=self._lag(m.coal_tph, m.feeder_pct*0.72, dt, 12)
                m.pa_flow_tph=self._lag(m.pa_flow_tph, 18+0.9*m.feeder_pct, dt, 10)
                # Illustrative mill-specific disturbances on Mill B (scenarios 15/16).
                choking = m.name=="B" and "high_mill_dp" in self.faults
                wet_coal = m.name=="B" and "low_mill_outlet_temp" in self.faults
                m.outlet_temp_c=self._lag(m.outlet_temp_c, 72+0.08*m.feeder_pct-(17 if wet_coal else 0), dt, 18)
                m.differential_pressure_kpa=self._lag(m.differential_pressure_kpa, 2.0+0.018*m.feeder_pct+(2.8 if choking else 0), dt, 15)
                m.motor_current_pct=self._lag(m.motor_current_pct, 12+0.72*m.feeder_pct+(14 if choking else 0), dt, 10)
                if m.differential_pressure_kpa>4.6: m.alarm="HIGH DP"
                elif m.outlet_temp_c<62: m.alarm="LOW OUTLET TEMP"
                else: m.alarm="RUNNING"
            else:
                m.coal_tph=self._lag(m.coal_tph,0,dt,4); m.pa_flow_tph=self._lag(m.pa_flow_tph,0,dt,4)
                m.motor_current_pct=self._lag(m.motor_current_pct,0,dt,4)
                m.alarm="TRIPPED" if m.trip else "STANDBY"
            feeder_total += m.coal_tph; mill_pa += m.pa_flow_tph
        if "feeder_failure" in self.faults: feeder_total *= 0.72
        pa_fans=sum(self.fans[n].actual_pct for n in ("PA-1","PA-2"))/2
        fd_fans=sum(self.fans[n].actual_pct for n in ("FD-1","FD-2"))/2
        id_fans=sum(self.fans[n].actual_pct for n in ("ID-1","ID-2"))/2
        pa_avail=mill_pa*(pa_fans/55 if pa_fans else 0)
        sa_actual=self.controls["sa"]*(fd_fans/55 if fd_fans else 0)
        id_actual=id_fans
        if "instrument_air_loss" in self.faults: sa_actual*=0.82
        if "pa_fan_trip" in self.faults: pa_avail*=0.5
        if "fd_fan_trip" in self.faults: sa_actual*=0.5
        if "id_fan_trip" in self.faults: id_actual*=0.45
        s.coal_flow_tph=feeder_total; s.pa_flow_tph=pa_avail; s.sa_flow_tph=sa_actual
        s.total_air_flow_tph=pa_avail+sa_actual
        s.mills_running=active
        # Simplified fuel/air/combustion coupling. Constants are pedagogical only.
        fuel_fraction=feeder_total/145.0
        s.furnace_heat_input_mw=self._lag(s.furnace_heat_input_mw, feeder_total*5.5, dt, 22)
        target_load=max(0,min(660, 330*fuel_fraction))
        s.load_mw=self._lag(s.load_mw,target_load,dt,95)
        air_ratio=s.total_air_flow_tph/max(1,feeder_total*6.2)
        o2_target=max(0.2,min(12.0,2.1+(air_ratio-1.0)*3.4))
        if "flame_instability" in self.faults: o2_target+=1.2
        s.oxygen_pct=self._lag(s.oxygen_pct,o2_target,dt,18)
        co_target=35+max(0,3.0-s.oxygen_pct)*180+max(0,0.85-air_ratio)*260
        if "high_co" in self.faults: co_target+=420
        if "flame_instability" in self.faults: co_target+=150
        if "low_mill_outlet_temp" in self.faults: co_target+=60
        s.co_ppm=self._lag(s.co_ppm,max(15,co_target),dt,14)
        # Draft: ID extraction competes with FD/PA supply and gas-path resistance.
        draft_target=-120+(55-id_actual)*9+(sa_actual-720)*0.035
        if "high_furnace_pressure" in self.faults: draft_target=190
        if "low_furnace_pressure" in self.faults: draft_target=-620
        s.furnace_pressure_pa=self._lag(s.furnace_pressure_pa,draft_target,dt,7)
        s.windbox_pressure_kpa=self._lag(s.windbox_pressure_kpa, max(0,fd_fans/55*3.5),dt,9)
        temp_target=850+min(1.4,fuel_fraction)*210+(air_ratio-1.2)*30
        if "high_fegt" in self.faults: temp_target+=170
        s.furnace_temp_c=self._lag(s.furnace_temp_c,temp_target,dt,28)
        fegt_target=temp_target+30+max(0,0.9-air_ratio)*70
        s.fegt_c=self._lag(s.fegt_c,fegt_target,dt,40)
        # Steam-side thermal inertia and attemperator response.
        ms_target=565-0.52*self.controls["spray"]+(fuel_fraction-1)*13
        if "spray_failure" in self.faults: ms_target+=23
        s.main_steam_temp_c=self._lag(s.main_steam_temp_c,ms_target,dt,55)
        rh_target=558+(fuel_fraction-1)*10+(self.controls["burner_tilt"]*0.12)
        s.reheat_temp_c=self._lag(s.reheat_temp_c,rh_target,dt,70)
        s.main_steam_pressure_mpa=self._lag(s.main_steam_pressure_mpa,17.2+(s.load_mw-330)*0.0018,dt,65)
        s.separator_temp_c=self._lag(s.separator_temp_c,385+fuel_fraction*12,dt,90)
        s.economiser_outlet_temp_c=self._lag(s.economiser_outlet_temp_c,285+fuel_fraction*18,dt,60)
        aph_foul=35 if "aph_fouling" in self.faults else 0
        s.aph_outlet_gas_temp_c=self._lag(s.aph_outlet_gas_temp_c,145+fuel_fraction*8+aph_foul,dt,50)
        s.aph_outlet_air_temp_c=self._lag(s.aph_outlet_air_temp_c,285-aph_foul*0.35,dt,50)
        # Dedicated subsystem models: six-mill combustion zones feed the once-through
        # thermal/enthalpy model. All constants remain explicitly illustrative.
        combustion_state = self.combustion.step(
            dt, [asdict(m) for m in self.mills.values()], pa_avail, sa_actual,
            s.total_air_flow_tph, feeder_total, s.oxygen_pct,
            self.controls["burner_tilt"], set(self.faults), self.low_load.mill_to_zone)
        s.oxygen_pct = self._lag(s.oxygen_pct, combustion_state["furnace_exit_o2_pct"], dt, 8)
        s.co_ppm = self._lag(s.co_ppm, combustion_state["furnace_co_ppm"], dt, 8)
        s.fegt_c = self._lag(s.fegt_c, combustion_state["furnace_exit_gas_temp_c"], dt, 10)
        fuel_assay = self.combustion.fuel.assay
        heat_state = self.heat_transfer.step(dt,
            combustion_state["fuel_heat_release_mw"], s.fegt_c, s.load_mw,
            combustion_state["excess_air_pct"], fuel_assay.ash_wt_pct,
            fuel_assay.moisture_wt_pct)
        once_state = self.once_through.step(dt, s.load_mw, feeder_total,
            s.furnace_heat_input_mw, s.fegt_c,
            reheat_gas_factor=max(.65,min(1.35,heat_state["reheater_absorption_mw"]/max(1,105))))
        low_load_state = self.low_load.step(dt, s.load_mw, feeder_total,
            [asdict(m) for m in self.mills.values()], combustion_state, heat_state)
        s.main_steam_temp_c = once_state["main_steam_temp_c"]
        s.reheat_temp_c = once_state["reheat_outlet_temp_c"]
        s.main_steam_pressure_mpa = once_state["main_steam_pressure_mpa"]
        s.separator_temp_c = once_state["separator_temp_c"]
        s.economiser_outlet_temp_c = once_state["economiser_outlet_temp_c"]
        s.mill_outlet_temp_c=sum(m.outlet_temp_c for m in self.mills.values() if m.running)/max(1,active)
        s.mill_dp_kpa=sum(m.differential_pressure_kpa for m in self.mills.values() if m.running)/max(1,active)
        s.id_fan_pct=id_actual; s.fd_fan_pct=fd_fans; s.pa_fan_pct=pa_fans; s.spray_pct=self.controls["spray"]
        s.flame_stable=(active>=2 and feeder_total>45 and s.co_ppm<500 and s.oxygen_pct<10 and "flame_instability" not in self.faults)
        s.boiler_efficiency_pct=max(65,min(94,89.5-0.22*max(0,s.oxygen_pct-3.0)-0.006*max(0,s.aph_outlet_gas_temp_c-145)-0.0008*s.co_ppm))
        s.alarm=self._alarm(); self.elapsed+=dt; s.simulation_time_s=self.elapsed
        return self.snapshot()

    def _alarm(self):
        s=self.s
        if "id_fan_trip" in self.faults or "fd_fan_trip" in self.faults: return "CRITICAL: COMBUSTION / DRAFT FAN DISTURBANCE"
        if s.furnace_pressure_pa>150 or s.furnace_pressure_pa < -500: return "CRITICAL: FURNACE PRESSURE DEVIATION"
        if s.co_ppm>400: return "HIGH CO — COMBUSTION DEVIATION"
        if not s.flame_stable: return "FLAME STABILITY DEVIATION"
        if s.main_steam_temp_c>575: return "HIGH MAIN STEAM TEMPERATURE (ILLUSTRATIVE)"
        if "aph_fouling" in self.faults: return "APH PERFORMANCE DEGRADATION"
        for m in self.mills.values():
            if m.alarm in ("HIGH DP","LOW OUTLET TEMP"): return f"MILL {m.name} {m.alarm}"
        return "NORMAL"

    def snapshot(self):
        d=asdict(self.s)
        d["mills"]=[asdict(x) for x in self.mills.values()]
        d["fans"]=[asdict(x) for x in self.fans.values()]
        d["controls"]=dict(self.controls); d["active_faults"]=list(self.faults)
        d["once_through"]=self.once_through.snapshot()
        d["combustion"]=self.combustion.snapshot()
        d["heat_transfer"]=self.heat_transfer.snapshot()
        d["low_load"]=self.low_load.snapshot()
        return d

SCENARIOS = [
 {"id":1,"name":"Stable 50% load operation","level":"Beginner","fault":None,"objective":"Maintain stable combustion and furnace draft."},
 {"id":2,"name":"Coal feeder output drift","level":"Beginner","fault":"feeder_failure","objective":"Recognize falling heat input and changing air-fuel balance."},
 {"id":3,"name":"Mill C trip","level":"Intermediate","fault":"mill_trip","objective":"Identify loss of one mill and evaluate remaining firing capability."},
 {"id":4,"name":"PA fan disturbance","level":"Advanced","fault":"pa_fan_trip","objective":"Recognize primary-air delivery degradation and follow approved response."},
 {"id":5,"name":"FD fan disturbance","level":"Advanced","fault":"fd_fan_trip","objective":"Recognize combustion-air supply degradation."},
 {"id":6,"name":"ID fan disturbance","level":"Advanced","fault":"id_fan_trip","objective":"Recognize loss of draft control capability."},
 {"id":7,"name":"Developing high CO","level":"Intermediate","fault":"high_co","objective":"Correlate CO, oxygen and combustion indicators."},
 {"id":8,"name":"Flame instability","level":"Intermediate","fault":"flame_instability","objective":"Recognize unstable combustion indications."},
 {"id":9,"name":"High furnace pressure disturbance","level":"Advanced","fault":"high_furnace_pressure","objective":"Identify positive furnace pressure deviation."},
 {"id":10,"name":"Excessive furnace suction","level":"Advanced","fault":"low_furnace_pressure","objective":"Identify excessive negative furnace pressure deviation."},
 {"id":11,"name":"High FEGT trend","level":"Intermediate","fault":"high_fegt","objective":"Interpret FEGT trend and combustion distribution."},
 {"id":12,"name":"Attemperator response failure","level":"Advanced","fault":"spray_failure","objective":"Recognize steam-temperature control degradation."},
 {"id":13,"name":"APH fouling indication","level":"Intermediate","fault":"aph_fouling","objective":"Correlate air and flue-gas outlet temperature changes."},
 {"id":14,"name":"Load ramp response","level":"Beginner","fault":None,"load_pct":65,"objective":"Observe coupled fuel, air, load and steam response to a 50% → 65% load request."},
 {"id":15,"name":"High mill differential pressure","level":"Intermediate","fault":"high_mill_dp","objective":"Interpret Mill B DP and motor-current rise (mill loading / choking tendency)."},
 {"id":16,"name":"Low mill outlet temperature","level":"Intermediate","fault":"low_mill_outlet_temp","objective":"Recognize Mill B drying-performance deviation (wet coal) and its effect on CO."},
 {"id":17,"name":"Main steam temperature deviation","level":"Intermediate","fault":"spray_failure","objective":"Diagnose steam-temperature control deviation."},
 {"id":18,"name":"Multiple mill disturbance","level":"Advanced","fault":"multiple_mill_trip","objective":"Assess firing capability and combustion stability."},
 {"id":19,"name":"Furnace draft fluctuation","level":"Advanced","fault":"high_furnace_pressure","objective":"Identify a developing draft-control disturbance."},
 {"id":20,"name":"Instrument air degradation","level":"Advanced","fault":"instrument_air_loss","objective":"Recognize impact on control-system response and indications."},
]

SCENARIOS += [
 {"id":21,"name":"30% low-load training case","level":"Intermediate","fault":None,"load_pct":30,"objective":"Observe mill loading, combustion indices and furnace gas-temperature response at a low-load training point."},
 {"id":22,"name":"40% low-load training case","level":"Intermediate","fault":None,"load_pct":40,"objective":"Compare firing distribution and steam-side response at a second low-load training point."},
 {"id":23,"name":"50% reference load training case","level":"Beginner","fault":None,"load_pct":50,"objective":"Establish a reference mid-load condition and observe coupled process trends."},
 {"id":24,"name":"75% load ramp training case","level":"Intermediate","fault":None,"load_pct":75,"objective":"Observe the dynamic response to a higher training load request."},
 {"id":25,"name":"100% full-load training case","level":"Advanced","fault":None,"load_pct":100,"objective":"Explore model capacity limits and multi-mill firing distribution at the full-load training point."},
]

DISTURBANCES = [
 {"id":"feeder_failure","name":"Coal feeder output drift","group":"Fuel"},
 {"id":"mill_trip","name":"Mill C trip","group":"Fuel"},
 {"id":"multiple_mill_trip","name":"Mills C + D trip","group":"Fuel"},
 {"id":"high_mill_dp","name":"Mill B high differential pressure","group":"Fuel"},
 {"id":"low_mill_outlet_temp","name":"Mill B low outlet temperature","group":"Fuel"},
 {"id":"pa_fan_trip","name":"PA fans trip","group":"Air & draft"},
 {"id":"fd_fan_trip","name":"FD fans trip","group":"Air & draft"},
 {"id":"id_fan_trip","name":"ID fans trip","group":"Air & draft"},
 {"id":"high_furnace_pressure","name":"High furnace pressure","group":"Air & draft"},
 {"id":"low_furnace_pressure","name":"Excessive furnace suction","group":"Air & draft"},
 {"id":"instrument_air_loss","name":"Instrument air degradation","group":"Air & draft"},
 {"id":"flame_instability","name":"Flame instability","group":"Combustion"},
 {"id":"high_co","name":"Developing high CO","group":"Combustion"},
 {"id":"high_fegt","name":"High FEGT","group":"Combustion"},
 {"id":"spray_failure","name":"Attemperator spray failure","group":"Steam"},
 {"id":"aph_fouling","name":"APH fouling","group":"Heat recovery"},
]
DISTURBANCE_IDS = {d["id"] for d in DISTURBANCES}
