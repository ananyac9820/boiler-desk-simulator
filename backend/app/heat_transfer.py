"""Reduced-order furnace and convective-pass heat-transfer model.

Lumped energy split and first-order thermal lags for training visualization.
Not CFD, tube-metal design, tube-by-tube heat flux or OEM performance software.
"""
from dataclasses import dataclass, asdict
import math

@dataclass
class HeatTransferState:
    furnace_radiant_absorption_mw: float = 390.0
    platen_sh_absorption_mw: float = 55.0
    primary_sh_absorption_mw: float = 70.0
    final_sh_absorption_mw: float = 65.0
    reheater_absorption_mw: float = 105.0
    economiser_absorption_mw: float = 55.0
    air_preheater_absorption_mw: float = 75.0
    stack_gas_temp_c: float = 145.0
    furnace_wall_heat_flux_index: float = 65.0
    slagging_tendency_index: float = 25.0
    fouling_tendency_index: float = 20.0
    energy_closure_pct: float = 100.0

class HeatTransferModel:
    def __init__(self): self.s=HeatTransferState(); self.controls={'gas_bias_pct':0.0,'sootblowing_effect_pct':0.0}
    @staticmethod
    def lag(x,y,dt,tau): return x+(y-x)*(1-math.exp(-dt/max(.1,tau)))
    def step(self,dt,fuel_heat_mw,fegt_c,load_mw,excess_air_pct,coal_ash_pct,coal_moisture_pct,gas_bias_pct=0):
        dt=max(.1,min(5,float(dt))); firing=max(0,float(fuel_heat_mw)); lf=max(0,min(1,load_mw/660))
        # Illustrative fractions; remaining heat represents losses and model residual.
        bias=max(-15,min(15,float(gas_bias_pct)))/100
        fractions={'furnace_radiant_absorption_mw':.43-bias*.20,
          'platen_sh_absorption_mw':.061+bias*.05,'primary_sh_absorption_mw':.077+bias*.08,
          'final_sh_absorption_mw':.071+bias*.08,'reheater_absorption_mw':.115+bias*.12,
          'economiser_absorption_mw':.060-bias*.10,'air_preheater_absorption_mw':.082-bias*.10}
        for k,f in fractions.items(): setattr(self.s,k,self.lag(getattr(self.s,k),firing*max(.01,f),dt,35 if 'furnace' in k else 55))
        absorbed=sum(getattr(self.s,k) for k in fractions)
        self.s.energy_closure_pct=self.lag(self.s.energy_closure_pct,100*absorbed/max(1,firing),dt,25)
        stack_target=125+max(0,excess_air_pct-15)*.65+max(0,coal_moisture_pct-8)*.8+max(0,1-lf)*12
        self.s.stack_gas_temp_c=self.lag(self.s.stack_gas_temp_c,stack_target,dt,70)
        self.s.furnace_wall_heat_flux_index=self.lag(self.s.furnace_wall_heat_flux_index,max(0,min(150,(fegt_c-700)*.19)),dt,35)
        slag=max(0,(fegt_c-1050)*.16)+max(0,coal_ash_pct-20)*.65+max(0,lf-.75)*12
        foul=max(0,coal_ash_pct-18)*.7+max(0,excess_air_pct-25)*.35
        self.s.slagging_tendency_index=self.lag(self.s.slagging_tendency_index,min(100,slag),dt,120)
        self.s.fouling_tendency_index=self.lag(self.s.fouling_tendency_index,min(100,foul),dt,180)
        return self.snapshot()
    def snapshot(self): return asdict(self.s)
