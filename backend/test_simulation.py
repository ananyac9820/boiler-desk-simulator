import unittest
from app.simulation import BoilerModel, SCENARIOS

class TestBoilerModel(unittest.TestCase):
    def test_reference_equipment_count(self):
        m=BoilerModel(); self.assertEqual(len(m.mills),6); self.assertEqual(len(m.fans),6)
        self.assertEqual(sum(x.running for x in m.mills.values()),3)
    def test_process_step_is_finite(self):
        m=BoilerModel()
        for _ in range(30): s=m.step(1)
        for k,v in s.items():
            if isinstance(v,(float,int)): self.assertTrue(abs(v)<1e7,k)
    def test_mill_feeder_interlock(self):
        m=BoilerModel()
        with self.assertRaises(ValueError): m.set_mill('F','feeder',50)
        m.set_mill('F','start'); m.set_mill('F','feeder',50)
        self.assertEqual(m.mills['F'].feeder_pct,50)
    def test_fan_speed_interlock(self):
        m=BoilerModel(); m.set_fan('ID-1','stop')
        with self.assertRaises(ValueError): m.set_fan('ID-1','speed',70)
    def test_trip_disturbance(self):
        m=BoilerModel(); m.inject('mill_trip')
        self.assertTrue(m.mills['C'].trip); self.assertEqual(len(SCENARIOS),25)
    def test_aggregate_coal_control(self):
        m=BoilerModel(); m.set_control('coal',180)
        self.assertAlmostEqual(sum(x.feeder_pct for x in m.mills.values() if x.running), 180/0.72)


class TestAdvancedSubsystems(unittest.TestCase):
    def test_once_through_outputs_exposed_and_finite(self):
        m=BoilerModel()
        for _ in range(60): s=m.step(1)
        self.assertIn('once_through',s)
        ot=s['once_through']
        self.assertIn(ot['separator_mode'],('WET_STARTUP','DRY_ONCE_THROUGH'))
        for k,v in ot.items():
            if isinstance(v,(int,float)): self.assertTrue(abs(v)<1e7,k)

    def test_combustion_model_outputs_six_zones(self):
        m=BoilerModel()
        for _ in range(30): s=m.step(1)
        c=s['combustion']
        self.assertEqual(len(c['burner_zone_secondary_air_tph']),6)
        self.assertGreaterEqual(c['flame_stability_index'],0)
        self.assertLessEqual(c['flame_stability_index'],100)

    def test_subsystem_control_ranges(self):
        m=BoilerModel()
        m.set_control('ot_ms_spray_pct',99)
        self.assertEqual(m.once_through.controls['ms_spray_pct'],35)
        m.set_control('comb_ofa_pct',99)
        self.assertEqual(m.combustion.controls['ofa_pct'],30)

    def test_legacy_spray_control_routes_to_once_through(self):
        m=BoilerModel(); m.set_control('spray',14)
        self.assertEqual(m.once_through.controls['ms_spray_pct'],14)

    def test_disturbance_couples_into_combustion(self):
        m=BoilerModel(); m.inject('high_co')
        for _ in range(40): s=m.step(1)
        self.assertGreater(s['combustion']['furnace_co_ppm'],100)

class TestPrototype04(unittest.TestCase):
    def test_fuel_assay_default_closes(self):
        m=BoilerModel(); a=m.combustion.fuel.snapshot()
        self.assertAlmostEqual(a['analysis_total_wt_pct'],100.0,places=2)
        self.assertGreater(a['stoichiometric_air_kg_per_kg_fuel'],0)
    def test_fuel_assay_rejects_non_closing_analysis(self):
        m=BoilerModel()
        with self.assertRaises(ValueError):
            m.combustion.set_fuel_assay({'carbon_wt_pct':70})
    def test_fuel_gcv_changes_heat_release_target(self):
        m=BoilerModel(); before=m.combustion.fuel.assay.gcv_mj_kg
        m.combustion.set_fuel_assay({'gcv_mj_kg':20.0})
        self.assertNotEqual(before,m.combustion.fuel.assay.gcv_mj_kg)
    def test_heat_transfer_outputs_and_lag(self):
        m=BoilerModel()
        for _ in range(90): s=m.step(1)
        h=s['heat_transfer']
        self.assertGreater(h['furnace_radiant_absorption_mw'],0)
        self.assertGreater(h['reheater_absorption_mw'],0)
        self.assertGreaterEqual(h['slagging_tendency_index'],0)
        self.assertLessEqual(h['slagging_tendency_index'],100)
    def test_combustion_exposes_six_mill_zone_assignments(self):
        m=BoilerModel(); s=m.step(1)
        zones=s['combustion']['burner_zones']
        self.assertEqual(len(zones),6)
        self.assertEqual([z['mill'] for z in zones],list('ABCDEF'))

class TestPrototype05LowLoad(unittest.TestCase):
    def test_low_load_state_exposed(self):
        m=BoilerModel(); s=m.step(1)
        self.assertIn('low_load', s)
        self.assertIn('zone_fuel_tph', s['low_load'])
        self.assertEqual(len(s['low_load']['zone_fuel_tph']), 6)

    def test_load_preset_distributes_training_fuel_demand(self):
        m=BoilerModel(); m.low_load.set_target(40, m.mills)
        running=[x for x in m.mills.values() if x.running and not x.trip]
        self.assertEqual(m.low_load.s.target_load_mw, 264.0)
        self.assertTrue(all(abs(x.feeder_pct-running[0].feeder_pct)<1e-9 for x in running))

    def test_mill_zone_mapping_validates(self):
        m=BoilerModel()
        m.low_load.set_mapping({'A':2,'B':1,'C':3,'D':4,'E':5,'F':6})
        self.assertEqual(m.low_load.mill_to_zone['A'],2)
        with self.assertRaises(ValueError):
            m.low_load.set_mapping({'A':7,'B':1,'C':3,'D':4,'E':5,'F':6})

    def test_low_load_scenarios_added(self):
        ids={x['id'] for x in SCENARIOS}
        self.assertTrue({21,22,23,24,25}.issubset(ids))

    def test_low_load_indices_bounded(self):
        m=BoilerModel()
        for _ in range(120): s=m.step(1)
        ll=s['low_load']
        self.assertGreaterEqual(ll['low_load_combustion_index'],0)
        self.assertLessEqual(ll['low_load_combustion_index'],100)
        self.assertGreaterEqual(ll['mill_firing_balance_index'],0)
        self.assertLessEqual(ll['mill_firing_balance_index'],100)


class TestPrototype051(unittest.TestCase):
    def test_every_scenario_fault_is_a_known_disturbance(self):
        from app.simulation import DISTURBANCE_IDS
        for sc in SCENARIOS:
            if sc['fault']: self.assertIn(sc['fault'], DISTURBANCE_IDS, sc['name'])

    def test_high_mill_dp_disturbance_raises_mill_b_dp(self):
        m=BoilerModel(); base=m.mills['B'].differential_pressure_kpa
        m.inject('high_mill_dp')
        for _ in range(60): s=m.step(1)
        self.assertGreater(m.mills['B'].differential_pressure_kpa, base+1.5)
        self.assertEqual(m.mills['B'].alarm, 'HIGH DP')

    def test_low_outlet_temp_disturbance(self):
        m=BoilerModel(); m.inject('low_mill_outlet_temp')
        for _ in range(90): m.step(1)
        self.assertLess(m.mills['B'].outlet_temp_c, 62)

    def test_service_round_trip(self):
        from app.service import SimulatorService, CommandError
        svc=SimulatorService()
        r=svc.start_scenario(3); self.assertTrue(r['ok'])
        svc.mill('F','start'); svc.mill('F','feeder',60)
        for _ in range(20): svc.step(1)
        rep=svc.report()
        self.assertTrue(0<=rep['score']<=100)
        self.assertGreaterEqual(len(rep['actions']),3)
        with self.assertRaises(CommandError): svc.start_scenario(999)
        with self.assertRaises(CommandError): svc.mill('Z','start')
        svc.low_load_mapping({'A':'2','B':1,'C':3,'D':4,'E':5,'F':6})
        self.assertEqual(svc.model.low_load.mill_to_zone['A'],2)

    def test_clear_disturbances(self):
        from app.service import SimulatorService
        svc=SimulatorService(); svc.disturbance('high_co'); svc.clear_disturbances()
        self.assertEqual(svc.state()['active_faults'], [])


if __name__=='__main__': unittest.main()
