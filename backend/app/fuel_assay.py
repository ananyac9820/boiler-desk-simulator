"""Configurable illustrative coal assay and stoichiometric calculations.

Ultimate analysis is entered on an as-received mass basis in wt%. All default
values are training placeholders, not a particular station's coal assay.
"""
from dataclasses import dataclass, asdict

@dataclass
class CoalAssay:
    carbon_wt_pct: float = 48.0
    hydrogen_wt_pct: float = 3.2
    oxygen_wt_pct: float = 9.0
    nitrogen_wt_pct: float = 1.0
    sulphur_wt_pct: float = 0.5
    moisture_wt_pct: float = 8.0
    ash_wt_pct: float = 30.3
    gcv_mj_kg: float = 18.0

class FuelModel:
    def __init__(self): self.assay = CoalAssay()
    def update(self, values):
        allowed=set(asdict(self.assay))
        if set(values)-allowed: raise ValueError('Unknown coal assay field')
        candidate=asdict(self.assay); candidate.update({k:float(v) for k,v in values.items()})
        if any(v < 0 for v in candidate.values()): raise ValueError('Coal assay values cannot be negative')
        total=sum(candidate[k] for k in ('carbon_wt_pct','hydrogen_wt_pct','oxygen_wt_pct','nitrogen_wt_pct','sulphur_wt_pct','moisture_wt_pct','ash_wt_pct'))
        if abs(total-100)>0.15: raise ValueError(f'Ultimate analysis must total 100 wt%; received {total:.2f}%')
        if not 5 <= candidate['gcv_mj_kg'] <= 35: raise ValueError('GCV outside illustrative data-entry range (5–35 MJ/kg)')
        self.assay=CoalAssay(**candidate)
        return self.snapshot()
    def stoichiometric_air_kg_per_kg(self):
        a=self.assay
        c,h,o,s=[getattr(a,k)/100 for k in ('carbon_wt_pct','hydrogen_wt_pct','oxygen_wt_pct','sulphur_wt_pct')]
        oxygen_kg=max(0,2.667*c+8*h+s-o)
        return oxygen_kg/0.232
    def snapshot(self):
        return {**asdict(self.assay),'analysis_total_wt_pct':round(sum(getattr(self.assay,k) for k in ('carbon_wt_pct','hydrogen_wt_pct','oxygen_wt_pct','nitrogen_wt_pct','sulphur_wt_pct','moisture_wt_pct','ash_wt_pct')),2),'stoichiometric_air_kg_per_kg_fuel':round(self.stoichiometric_air_kg_per_kg(),3),'basis':'Illustrative as-received assay; replace with laboratory coal analysis'}
