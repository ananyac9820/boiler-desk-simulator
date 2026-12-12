"""Zone-based combustion model for a six-bowl-mill training simulator.

All coal properties, air factors, burner geometry and coefficients are
illustrative placeholders. No OEM burner or protection logic is represented.
"""
from dataclasses import dataclass, asdict
import math
from .fuel_assay import FuelModel

@dataclass
class CombustionState:
    primary_air_to_mill_ratio: float = 1.28
    stoichiometric_air_tph: float = 900.0
    excess_air_pct: float = 18.0
    furnace_exit_o2_pct: float = 4.0
    furnace_co_ppm: float = 45.0
    furnace_exit_gas_temp_c: float = 1050.0
    burner_zone_equivalence_index: float = 0.92
    ofa_fraction_pct: float = 12.0
    fuel_heat_release_mw: float = 800.0
    flame_stability_index: float = 92.0
    combustion_status: str = "STABLE (ILLUSTRATIVE)"

class CombustionModel:
    def __init__(self):
        self.s=CombustionState()
        self.fuel=FuelModel()
        self.controls={"secondary_air_bias_pct":0.0,"ofa_pct":12.0,
                       "air_distribution_bias_pct":0.0,"coal_quality_mj_kg":18.0}
        self.zone_air=[120.0]*6

    @staticmethod
    def lag(x,target,dt,tau): return x+(target-x)*(1-math.exp(-dt/max(.1,tau)))

    def set_control(self,key,value):
        limits={"secondary_air_bias_pct":(-20,20),"ofa_pct":(0,30),
                "air_distribution_bias_pct":(-15,15),"coal_quality_mj_kg":(12,26)}
        if key not in limits: raise ValueError("Unknown combustion control")
        lo,hi=limits[key]; self.controls[key]=max(lo,min(hi,float(value)))
        if key == 'coal_quality_mj_kg': self.fuel.assay.gcv_mj_kg=self.controls[key]

    def set_fuel_assay(self,values):
        result=self.fuel.update(values)
        self.controls['coal_quality_mj_kg']=self.fuel.assay.gcv_mj_kg
        return result

    def step(self,dt,mills,pa_flow_tph,sa_flow_tph,total_air_tph,coal_tph,base_o2=4.0,
             burner_tilt=0.0,disturbances=None,zone_mapping=None):
        dt=max(.1,min(5,float(dt))); disturbances=disturbances or set()
        active=[m for m in mills if m.get('running') and not m.get('trip')]
        active_coal=sum(max(0,m.get('coal_tph',0)) for m in active)
        active_pa=sum(max(0,m.get('pa_flow_tph',0)) for m in active)
        ratio=active_pa/max(1,active_coal)
        # Approximate coal stoichiometric air requirement; fuel ultimate analysis
        # must replace this proxy when plant coal assay is connected.
        stoich=coal_tph*self.fuel.stoichiometric_air_kg_per_kg()
        excess=(total_air_tph/max(1,stoich)-1)*100
        ofa=self.controls['ofa_pct']/100
        sec=max(0,sa_flow_tph*(1+self.controls['secondary_air_bias_pct']/100))
        # Six conceptual burner elevation zones. Each active mill contributes to
        # its configured training zone; this is not an OEM burner mapping.
        zone_total=max(1,pa_flow_tph+sec)
        per_zone=sec/6
        bias=self.controls['air_distribution_bias_pct']/100
        zone_coal=[0.0]*6
        zone_mills=[[] for _ in range(6)]
        mapping = zone_mapping or {chr(65+i): i+1 for i in range(6)}
        for m in mills[:6]:
            if m.get('running') and not m.get('trip'):
                zone = int(mapping.get(m.get('name'), 0)) - 1
                if 0 <= zone < 6:
                    zone_coal[zone] += max(0,float(m.get('coal_tph',0)))
                    zone_mills[zone].append(m.get('name'))
        self._last_zone_coal=zone_coal
        self._last_zone_mills=zone_mills
        for i in range(6):
            factor=1+bias*((i-2.5)/2.5)
            self.zone_air[i]=self.lag(self.zone_air[i],max(0,per_zone*factor),dt,12)
        zone_spread=(max(self.zone_air)-min(self.zone_air))/max(1,sum(self.zone_air)/6)
        primary_target=ratio
        self.s.primary_air_to_mill_ratio=self.lag(self.s.primary_air_to_mill_ratio,primary_target,dt,18)
        self.s.stoichiometric_air_tph=stoich
        self.s.excess_air_pct=self.lag(self.s.excess_air_pct,max(-20,min(100,excess)),dt,20)
        o2_target=max(.2,min(12,2.0+max(-10,excess)*.105))
        if 'flame_instability' in disturbances:o2_target+=1.1
        if 'fd_fan_trip' in disturbances:o2_target=max(.2,o2_target-1.4)
        self.s.furnace_exit_o2_pct=self.lag(self.s.furnace_exit_o2_pct,o2_target,dt,18)
        # CO rises with oxygen deficiency, poor PA/fuel ratio, zone maldistribution.
        co_target=25+max(0,3.0-o2_target)*210+max(0,.95-ratio)*190+zone_spread*180
        if 'high_co' in disturbances:co_target+=420
        if 'flame_instability' in disturbances:co_target+=160
        self.s.furnace_co_ppm=self.lag(self.s.furnace_co_ppm,max(10,co_target),dt,16)
        heat=coal_tph*self.fuel.assay.gcv_mj_kg/3.6
        self.s.fuel_heat_release_mw=self.lag(self.s.fuel_heat_release_mw,heat,dt,24)
        # FEGT proxy includes firing density, excess air and burner distribution.
        fegt_target=850+min(1.5,coal_tph/145)*205+(excess-18)*.75+zone_spread*65+burner_tilt*.5
        if 'high_fegt' in disturbances:fegt_target+=160
        self.s.furnace_exit_gas_temp_c=self.lag(self.s.furnace_exit_gas_temp_c,max(650,min(1450,fegt_target)),dt,42)
        self.s.burner_zone_equivalence_index=self.lag(self.s.burner_zone_equivalence_index,max(.4,min(1.5,.9+(.95-ratio)*.2+zone_spread*.1)),dt,20)
        self.s.ofa_fraction_pct=ofa*100
        stability=100- min(60,abs(ratio-1.25)*45)-min(35,max(0,self.s.furnace_co_ppm-100)*.045)-min(25,zone_spread*35)
        if len(active)<2:stability-=25
        if 'flame_instability' in disturbances:stability-=35
        self.s.flame_stability_index=max(0,min(100,self.lag(self.s.flame_stability_index,stability,dt,12)))
        self.s.combustion_status="UNSTABLE — TRAINING INDICATION" if self.s.flame_stability_index<55 else ("DEGRADED — TRAINING INDICATION" if self.s.flame_stability_index<75 or self.s.furnace_co_ppm>400 else "STABLE (ILLUSTRATIVE)")
        return self.snapshot()

    def snapshot(self): return {**asdict(self.s),"controls":dict(self.controls),"fuel_assay":self.fuel.snapshot(),"burner_zones":[{"zone":i+1,"mill":chr(65+i),"mills":getattr(self,'_last_zone_mills',[[] for _ in range(6)])[i],"coal_tph":round(zone_coal,2),"secondary_air_tph":round(self.zone_air[i],1)} for i,zone_coal in enumerate(getattr(self,'_last_zone_coal',[0]*6))],"burner_zone_secondary_air_tph":[round(x,1) for x in self.zone_air]}
