import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts';
import { Activity, Flame, Wind, Factory, AlertTriangle, Settings, GraduationCap, RotateCcw, Gauge, Workflow, Play, Pause, Zap, X } from 'lucide-react';
import { createEngine } from './engine.js';
import './style.css';

const DEFAULT_CONTROLS = { coal: 145, sa: 885, spray: 8 };
const MILLS = ['A', 'B', 'C', 'D', 'E', 'F'];
const NAV = [
  ['Overview', Activity], ['Process Mimic', Workflow], ['Furnace & Combustion', Flame], ['Coal Mills', Factory],
  ['Fans & Draft', Wind], ['Steam Temperature', Settings], ['Once-through Boiler', Workflow], ['Combustion Model', Flame],
  ['Heat Transfer & Fuel', Factory], ['Low-load & Flex Operation', Gauge], ['Scenarios', GraduationCap], ['Assessment', AlertTriangle],
];
const fmt = (v, d = 1) => (v == null || Number.isNaN(Number(v)) ? '—' : Number(v).toFixed(d));
const tooltipStyle = { background: '#101c29', border: '1px solid #304255' };

function Metric({ name, val, unit, cls = '' }) {
  const text = typeof val === 'string' ? val : fmt(val);
  return <div className="metric"><span>{name}</span><strong className={cls}>{text} <small>{unit}</small></strong></div>;
}
function Range({ label, value, min, max, step = 1, onChange, disabled, digits = 0 }) {
  return <label className="control"><span>{label}<b>{fmt(value, digits)}</b></span>
    <input type="range" min={min} max={max} step={step} value={value} disabled={disabled} onChange={e => onChange(Number(e.target.value))} /></label>;
}
const Pill = ({ ok, text }) => <span className={'level ' + (ok ? 'beginner' : 'advanced')}>{text}</span>;
function Trend({ data, lines, height = 230 }) {
  return <div className="chart" style={{ height }}><ResponsiveContainer width="100%" height="100%"><LineChart data={data}>
    <CartesianGrid strokeDasharray="3 3" stroke="#263545" /><XAxis dataKey="t" stroke="#8192a4" tickFormatter={v => v + 's'} minTickGap={40} />
    <YAxis stroke="#8192a4" domain={['auto', 'auto']} width={48} /><Tooltip contentStyle={tooltipStyle} labelFormatter={v => `t = ${v} s`} /><Legend />
    {lines.map(([k, n, c]) => <Line key={k} dataKey={k} name={n} stroke={c} dot={false} isAnimationActive={false} />)}
  </LineChart></ResponsiveContainer></div>;
}

function App() {
  const engine = useRef(null);
  const [status, setStatus] = useState('Starting…');
  const [loadError, setLoadError] = useState('');
  const [tab, setTab] = useState('Overview');
  const [s, setS] = useState(null);
  const [hist, setHist] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [disturbances, setDisturbances] = useState([]);
  const [scenario, setScenario] = useState(null);
  const [report, setReport] = useState(null);
  const [controls, setControls] = useState(DEFAULT_CONTROLS);
  const [error, setError] = useState('');
  const [running, setRunning] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [levelFilter, setLevelFilter] = useState('All');

  useEffect(() => {
    createEngine(setStatus).then(e => {
      engine.current = e;
      setScenarios(e.call('scenarios'));
      setDisturbances(e.call('disturbances'));
      setS(e.call('state'));
    }).catch(err => setLoadError(String(err?.message || err)));
  }, []);

  useEffect(() => {
    if (!s || !running) return;
    const id = setInterval(() => {
      try {
        const d = engine.current.call('step', speed);
        setS(d);
        setHist(h => [...h.slice(-119), { t: Math.round(d.simulation_time_s), load: d.load_mw, o2: d.oxygen_pct, co: d.co_ppm, ms: d.main_steam_temp_c, rh: d.reheat_temp_c, draft: d.furnace_pressure_pa, fegt: d.fegt_c, coal: d.coal_flow_tph }]);
      } catch (err) { setError(err.message); setRunning(false); }
    }, 1000);
    return () => clearInterval(id);
  }, [!!s, running, speed]);

  useEffect(() => { document.querySelector('nav button.active')?.scrollIntoView({ block: 'nearest', inline: 'center' }); }, [tab, !!s]);

  const command = (method, ...args) => {
    try { setError(''); const d = engine.current.call(method, ...args); if (d?.state) setS(d.state); return d; }
    catch (err) { setError(err.message); return null; }
  };
  const setControl = (k, v) => { setControls(p => ({ ...p, [k]: v })); command('control', k, v); };
  const mill = (name, cmd, value = 0) => command('mill', name, cmd, value);
  const fan = (name, cmd, value = 0) => command('fan', name, cmd, value);
  const freshStart = () => { setReport(null); setHist([]); setControls(DEFAULT_CONTROLS); setRunning(true); };
  const start = id => { const d = command('start_scenario', id); if (d) { setScenario(d.scenario); freshStart(); setTab('Overview'); } };
  const reset = () => { if (command('reset')) { setScenario(null); freshStart(); } };
  const getReport = () => { try { setReport(engine.current.call('report')); } catch { setError('Unable to generate report'); } };

  if (loadError) return <div className="loading"><b>660 MW BOILER DESK SIMULATOR</b><p className="danger">Could not start the simulation engine: {loadError}</p><p>An internet connection is needed the first time the app opens. Check the connection and reload the page.</p><button className="reset" onClick={() => location.reload()}>Reload</button></div>;
  if (!s) return <div className="loading"><div className="spinner" /><b>660 MW BOILER DESK SIMULATOR</b><p>{status}</p><small>First load downloads about 10 MB; later visits are faster.</small></div>;

  const alarmOk = s.alarm === 'NORMAL';
  const zoneMap = s.low_load.mill_to_zone;
  const shownScenarios = scenarios.filter(x => levelFilter === 'All' || x.level === levelFilter);

  return <div className="app">
    <aside>
      <div className="brand"><div className="brandicon"><Factory /></div><div><b>BOILER DESK</b><small>660 MW SUPERCRITICAL</small></div></div>
      <div className="plant"><span className="dot" /> TRAINING MODE <small>SPIRAL WATER WALL · 6 BOWL MILLS</small></div>
      <nav>{NAV.map(([n, I]) => <button key={n} className={tab === n ? 'active' : ''} onClick={() => setTab(n)}><I size={17} />{n}</button>)}</nav>
      <div className="sidebottom"><span className={'liveDot' + (running ? '' : ' paused')} /> {running ? 'SIMULATION RUNNING' : 'SIMULATION PAUSED'}<small>MODEL BUILD {engine.current.version} · ILLUSTRATIVE</small></div>
    </aside>
    <main>
      <header>
        <div><div className="eyebrow">VIRTUAL CONTROL ROOM / 660 MW UNIT · T+{fmt(s.simulation_time_s, 0)} s</div><h1>{tab}</h1></div>
        <div className="headright">
          <button className="reset" onClick={() => setRunning(r => !r)}>{running ? <><Pause size={15} /> Pause</> : <><Play size={15} /> Run</>}</button>
          <div className="speed">{[1, 2, 5].map(x => <button key={x} className={speed === x ? 'active' : ''} onClick={() => setSpeed(x)}>{x}×</button>)}</div>
          <button className="reset" onClick={reset}><RotateCcw size={15} /> Reset</button>
        </div>
      </header>
      <div className={'alarmstrip ' + (alarmOk ? 'ok' : 'bad')}><AlertTriangle size={16} /><b>{s.alarm}</b>{s.active_faults.length > 0 && <span>Active disturbances: {s.active_faults.join(', ')}</span>}</div>
      {error && <div className="errorbar"><AlertTriangle size={16} /><b>{error}</b><button onClick={() => setError('')}><X size={14} /></button></div>}
      {scenario && <div className="scenarioBanner"><GraduationCap size={18} /><div><b>ACTIVE SCENARIO: {scenario.name}</b><small>{scenario.objective}</small></div><span>{scenario.level}</span></div>}

      {tab === 'Overview' && <>
        <div className="metrics">
          <Metric name="Gross Load" val={s.load_mw} unit="MW" />
          <Metric name="Main Steam Temp" val={s.main_steam_temp_c} unit="°C" cls={s.main_steam_temp_c > 575 ? 'danger' : ''} />
          <Metric name="Furnace Draft" val={s.furnace_pressure_pa} unit="Pa" cls={Math.abs(s.furnace_pressure_pa + 120) > 200 ? 'danger' : ''} />
          <Metric name="O₂ (model)" val={s.oxygen_pct} unit="%" cls={s.oxygen_pct < 2 || s.oxygen_pct > 6 ? 'warn' : ''} />
          <Metric name="CO" val={s.co_ppm} unit="ppm" cls={s.co_ppm > 400 ? 'danger' : ''} />
          <Metric name="FEGT" val={s.fegt_c} unit="°C" />
        </div>
        <div className="grid2">
          <section className="panel"><div className="panelhead"><h2>Boiler process overview</h2><span className="tag">LIVE MODEL</span></div>
            <div className="process">
              <div className="equipment coalbox"><Flame /><b>FURNACE</b><strong>{fmt(s.furnace_temp_c, 0)} °C</strong><small className={s.flame_stable ? '' : 'danger'}>{s.flame_stable ? 'FLAME STABLE' : 'FLAME UNSTABLE'}</small></div>
              <div className="flowline">COAL + AIR →</div>
              <div className="equipment"><Factory /><b>STEAM GENERATOR</b><strong>{fmt(s.load_mw, 0)} MW</strong><small>{s.mills_running} MILLS · {fmt(s.coal_flow_tph, 0)} t/h</small></div>
              <div className="flowline">→ MAIN STEAM</div>
              <div className="equipment"><Activity /><b>MS OUTLET</b><strong>{fmt(s.main_steam_temp_c)} °C</strong><small>{fmt(s.main_steam_pressure_mpa)} MPa</small></div>
            </div>
          </section>
          <section className="panel"><div className="panelhead"><h2>Common control loops</h2><span className="tag">VIRTUAL CONTROLS</span></div>
            <Range label="Aggregate coal demand (t/h)" value={controls.coal} min={0} max={360} onChange={v => setControl('coal', v)} />
            <Range label="Secondary air demand (t/h)" value={controls.sa} min={0} max={1600} step={5} onChange={v => setControl('sa', v)} />
            <Range label="Attemperator spray demand (%)" value={controls.spray} min={0} max={35} onChange={v => setControl('spray', v)} />
            <p className="hint">Aggregate coal demand is distributed across mills currently running. Fan and mill controls are on their dedicated pages.</p>
          </section>
        </div>
        <div className="grid2 even">
          <section className="panel"><div className="panelhead"><h2>Load, O₂ and CO</h2><span className="tag">LAST 120 SAMPLES</span></div>
            <Trend data={hist} lines={[['load', 'Load MW', '#56b4e9'], ['o2', 'O₂ %', '#d9a441'], ['co', 'CO ppm', '#ef7777']]} /></section>
          <section className="panel"><div className="panelhead"><h2>Temperatures and draft</h2><span className="tag">LAST 120 SAMPLES</span></div>
            <Trend data={hist} lines={[['ms', 'MS °C', '#e8a87c'], ['fegt', 'FEGT °C', '#c78bf0'], ['draft', 'Draft Pa', '#6ed1a5']]} /></section>
        </div>
      </>}

      {tab === 'Process Mimic' && <>
        <section className="panel"><div className="panelhead"><h2>Boiler flow-path mimic</h2><span className="tag">SIMPLIFIED PROCESS SCHEMATIC</span></div>
          <div className="mimic">
            <div className="mimic-col">
              <div className="mimic-node"><b>6 × BOWL MILLS</b><small>{s.mills_running} in service · {fmt(s.coal_flow_tph)} t/h coal</small></div><div className="mimic-arrow">↓ pulverised fuel</div>
              <div className="mimic-node hot"><b>FURNACE / SPIRAL WATER WALL</b><small>{fmt(s.furnace_temp_c, 0)} °C · draft {fmt(s.furnace_pressure_pa, 0)} Pa</small></div><div className="mimic-arrow">↓ flue gas</div>
              <div className="mimic-node"><b>SH / RH GAS PATH</b><small>FEGT {fmt(s.fegt_c, 0)} °C</small></div><div className="mimic-arrow">↓</div>
              <div className="mimic-node"><b>ECONOMISER → APH → ESP</b><small>Eco outlet {fmt(s.economiser_outlet_temp_c, 0)} °C · APH gas outlet {fmt(s.aph_outlet_gas_temp_c, 0)} °C</small></div>
            </div>
            <div className="mimic-col">
              <div className="mimic-node air"><b>2 × PA FANS</b><small>Average {fmt(s.pa_fan_pct, 0)}% · PA {fmt(s.pa_flow_tph, 0)} t/h</small></div><div className="mimic-arrow">↘</div>
              <div className="mimic-node air"><b>2 × FD FANS / WIND BOX</b><small>Average {fmt(s.fd_fan_pct, 0)}% · windbox {fmt(s.windbox_pressure_kpa, 2)} kPa</small></div><div className="mimic-arrow">↓ secondary air</div>
              <div className="mimic-node air"><b>OFA / BURNER AIR</b><small>Secondary air {fmt(s.sa_flow_tph, 0)} t/h · O₂ {fmt(s.oxygen_pct)}%</small></div><div className="mimic-arrow">→</div>
              <div className="mimic-node"><b>2 × ID FANS</b><small>Average {fmt(s.id_fan_pct, 0)}% · draft control</small></div>
            </div>
            <div className="mimic-col">
              <div className="mimic-node steam"><b>ECONOMISER / FEEDWATER</b><small>Economiser outlet {fmt(s.economiser_outlet_temp_c, 0)} °C</small></div><div className="mimic-arrow">↑</div>
              <div className="mimic-node steam"><b>SEPARATOR / START-UP SYSTEM</b><small>Separator temperature {fmt(s.separator_temp_c, 0)} °C</small></div><div className="mimic-arrow">↑</div>
              <div className="mimic-node steam"><b>SUPERHEATER → MAIN STEAM</b><small>{fmt(s.main_steam_temp_c)} °C · {fmt(s.main_steam_pressure_mpa, 2)} MPa</small></div><div className="mimic-arrow">→</div>
              <div className="mimic-node steam"><b>REHEATER → TURBINE</b><small>Reheat {fmt(s.reheat_temp_c)} °C</small></div>
            </div>
          </div>
          <p className="hint">Conceptual process mimic only. Component sequence and measured locations must be reconciled with the selected unit's approved P&amp;ID and DCS graphics.</p>
        </section>
        <div className="metrics"><Metric name="Boiler efficiency index" val={s.boiler_efficiency_pct} unit="%" /><Metric name="APH air outlet" val={s.aph_outlet_air_temp_c} unit="°C" /><Metric name="APH gas outlet" val={s.aph_outlet_gas_temp_c} unit="°C" /><Metric name="Total combustion air" val={s.total_air_flow_tph} unit="t/h" /><Metric name="Mill outlet (avg)" val={s.mill_outlet_temp_c} unit="°C" /><Metric name="Mill DP (avg)" val={s.mill_dp_kpa} unit="kPa" /></div>
      </>}

      {tab === 'Furnace & Combustion' && <div className="grid2">
        <section className="panel"><h2>Furnace conditions</h2><div className="metrics smallmetrics">
          <Metric name="Furnace temp" val={s.furnace_temp_c} unit="°C" /><Metric name="FEGT" val={s.fegt_c} unit="°C" /><Metric name="Oxygen" val={s.oxygen_pct} unit="%" />
          <Metric name="CO" val={s.co_ppm} unit="ppm" cls={s.co_ppm > 400 ? 'danger' : ''} /><Metric name="Furnace pressure" val={s.furnace_pressure_pa} unit="Pa" /><Metric name="Flame status" val={s.flame_stable ? 'STABLE' : 'UNSTABLE'} unit="" cls={s.flame_stable ? '' : 'danger'} />
        </div><Trend data={hist} height={200} lines={[['o2', 'O₂ %', '#d9a441'], ['co', 'CO ppm', '#ef7777']]} /></section>
        <section className="panel"><h2>Combustion controls</h2>
          <Range label="Secondary air flow (t/h)" value={controls.sa} min={0} max={1600} step={5} onChange={v => setControl('sa', v)} />
          <Range label="Overfire air split (%)" value={s.controls.ofa} min={0} max={30} onChange={v => command('control', 'ofa', v)} />
          <Range label="Burner tilt (°)" value={s.controls.burner_tilt} min={-30} max={30} onChange={v => command('control', 'burner_tilt', v)} />
          <p className="hint">OFA split and burner tilt are illustrative control inputs; the lumped model does not resolve individual burner air registers.</p>
        </section>
      </div>}

      {tab === 'Once-through Boiler' && <>
        <section className="panel"><div className="panelhead"><h2>Once-through water / steam circuit</h2><span className="tag">REDUCED-ORDER ENTHALPY MODEL</span></div>
          <div className="metrics">
            <Metric name="Feedwater flow" val={s.once_through.feedwater_flow_tph} unit="t/h" /><Metric name="Economiser outlet" val={s.once_through.economiser_outlet_temp_c} unit="°C" /><Metric name="Waterwall outlet enthalpy" val={s.once_through.waterwall_outlet_enthalpy_kj_kg} unit="kJ/kg" />
            <Metric name="Separator inlet quality" val={s.once_through.separator_inlet_quality * 100} unit="%" /><Metric name="Separator pressure" val={s.once_through.separator_pressure_mpa} unit="MPa" /><Metric name="Recirculation flow" val={s.once_through.recirculation_flow_tph} unit="t/h" />
            <Metric name="Main steam flow" val={s.once_through.main_steam_flow_tph} unit="t/h" /><Metric name="SH inlet temperature" val={s.once_through.superheater_inlet_temp_c} unit="°C" /><Metric name="Reheat outlet temperature" val={s.once_through.reheat_outlet_temp_c} unit="°C" />
          </div>
          <div className="mimic">
            <div className="mimic-col"><div className="mimic-node steam"><b>FEEDWATER → ECONOMISER</b><small>{fmt(s.once_through.feedwater_flow_tph, 0)} t/h · {fmt(s.once_through.economiser_outlet_enthalpy_kj_kg, 0)} kJ/kg</small></div><div className="mimic-arrow">↓</div><div className="mimic-node hot"><b>SPIRAL WATER WALL</b><small>Outlet enthalpy {fmt(s.once_through.waterwall_outlet_enthalpy_kj_kg, 0)} kJ/kg</small></div></div>
            <div className="mimic-col"><div className="mimic-node steam"><b>SEPARATOR / START-UP</b><small>{s.once_through.separator_mode} · quality {fmt(s.once_through.separator_inlet_quality * 100)}%</small></div><div className="mimic-arrow">↓</div><div className="mimic-node steam"><b>SUPERHEATER</b><small>Inlet {fmt(s.once_through.superheater_inlet_temp_c)} °C · Outlet {fmt(s.once_through.main_steam_temp_c)} °C</small></div></div>
            <div className="mimic-col"><div className="mimic-node steam"><b>MAIN STEAM</b><small>{fmt(s.once_through.main_steam_flow_tph, 0)} t/h · {fmt(s.once_through.main_steam_pressure_mpa, 2)} MPa</small></div><div className="mimic-arrow">↓ turbine / reheater return</div><div className="mimic-node hot"><b>REHEATER</b><small>Inlet {fmt(s.once_through.reheater_inlet_temp_c)} °C · Outlet {fmt(s.once_through.reheat_outlet_temp_c)} °C</small></div></div>
          </div>
          <p className="hint">Operating mode is a training proxy: {s.once_through.separator_mode}. It does not implement separator inventory, recirculation pump curves, tube-by-tube flow distribution or validated sliding-pressure curves.</p>
        </section>
        <section className="panel"><h2>Once-through control experiments</h2>
          {[['Feedwater bias (%)', 'feedwater_bias_pct', -15, 15], ['Main steam spray (%)', 'ms_spray_pct', 0, 35], ['Reheat spray (%)', 'rh_spray_pct', 0, 25], ['Recirculation bias (%)', 'recirc_bias_pct', -30, 30]].map(([label, key, min, max]) =>
            <Range key={key} label={label} value={s.once_through.controls[key]} min={min} max={max} digits={1} onChange={v => command('once_through_control', key, v)} />)}
          <p className="hint">Controls perturb the illustrative model only. They are not recommended operating actions or plant setpoints.</p>
        </section>
      </>}

      {tab === 'Combustion Model' && <>
        <section className="panel"><div className="panelhead"><h2>Combustion air / fuel model</h2><span className="tag">SIX CONCEPTUAL BURNER ZONES</span></div>
          <div className="metrics">
            <Metric name="PA / coal ratio" val={s.combustion.primary_air_to_mill_ratio} unit="" /><Metric name="Stoichiometric air proxy" val={s.combustion.stoichiometric_air_tph} unit="t/h" /><Metric name="Excess air proxy" val={s.combustion.excess_air_pct} unit="%" />
            <Metric name="Furnace exit O₂" val={s.combustion.furnace_exit_o2_pct} unit="%" /><Metric name="Furnace CO" val={s.combustion.furnace_co_ppm} unit="ppm" /><Metric name="FEGT model" val={s.combustion.furnace_exit_gas_temp_c} unit="°C" />
            <Metric name="Flame stability index" val={s.combustion.flame_stability_index} unit="%" /><Metric name="Fuel heat release" val={s.combustion.fuel_heat_release_mw} unit="MW" />
          </div>
          <div className="panelhead"><h2>Secondary air distribution by conceptual zone</h2><span className="tag">NOT ACTUAL BURNER ELEVATIONS</span></div>
          <div className="fanGrid">{s.combustion.burner_zone_secondary_air_tph.map((v, i) => <div className="fanCard" key={i}><b>ZONE {i + 1}</b><strong>{fmt(v)} t/h</strong><div className="bar"><i style={{ width: Math.min(100, v / Math.max(1, ...s.combustion.burner_zone_secondary_air_tph) * 100) + '%' }} /></div></div>)}</div>
          <p className="hint">Combustion state: {s.combustion.combustion_status}. Burner zones are generic computational zones, not actual burner elevations or registers.</p>
        </section>
        <section className="panel"><h2>Combustion distribution controls</h2>
          {[['Secondary air bias (%)', 'secondary_air_bias_pct', -20, 20], ['OFA split (%)', 'ofa_pct', 0, 30], ['Air distribution bias (%)', 'air_distribution_bias_pct', -15, 15], ['Illustrative coal GCV (MJ/kg)', 'coal_quality_mj_kg', 12, 26]].map(([label, key, min, max]) =>
            <Range key={key} label={label} value={s.combustion.controls[key]} min={min} max={max} step={0.5} digits={1} onChange={v => command('combustion_control', key, v)} />)}
          <p className="hint">Reduced-order fuel/air/zone model. Mill fineness, burner geometry, register curves, air leakage and calibrated O₂/CO measurement locations are not yet represented.</p>
        </section>
      </>}

      {tab === 'Heat Transfer & Fuel' && <>
        <section className="panel"><div className="panelhead"><h2>Furnace and convective-pass heat absorption</h2><span className="tag">REDUCED-ORDER ENERGY MODEL</span></div>
          <div className="metrics">
            <Metric name="Furnace radiant absorption" val={s.heat_transfer.furnace_radiant_absorption_mw} unit="MW" /><Metric name="Platen SH absorption" val={s.heat_transfer.platen_sh_absorption_mw} unit="MW" /><Metric name="Primary SH absorption" val={s.heat_transfer.primary_sh_absorption_mw} unit="MW" />
            <Metric name="Final SH absorption" val={s.heat_transfer.final_sh_absorption_mw} unit="MW" /><Metric name="Reheater absorption" val={s.heat_transfer.reheater_absorption_mw} unit="MW" /><Metric name="Economiser absorption" val={s.heat_transfer.economiser_absorption_mw} unit="MW" />
            <Metric name="APH absorption" val={s.heat_transfer.air_preheater_absorption_mw} unit="MW" /><Metric name="Stack gas temperature" val={s.heat_transfer.stack_gas_temp_c} unit="°C" /><Metric name="Wall heat-flux index" val={s.heat_transfer.furnace_wall_heat_flux_index} unit="index" />
            <Metric name="Slagging tendency" val={s.heat_transfer.slagging_tendency_index} unit="index" /><Metric name="Fouling tendency" val={s.heat_transfer.fouling_tendency_index} unit="index" /><Metric name="Absorbed heat fraction" val={s.heat_transfer.energy_closure_pct} unit="%" />
          </div>
          <p className="hint">Heat split is a pedagogical lumped model. Indices are not tube heat flux, ash-fusion prediction, deposit thickness or OEM thermal design outputs.</p>
        </section>
        <section className="panel"><div className="panelhead"><h2>Fuel assay currently applied</h2><span className="tag">AS-RECEIVED BASIS</span></div>
          <div className="metrics">
            <Metric name="GCV" val={s.combustion.fuel_assay.gcv_mj_kg} unit="MJ/kg" /><Metric name="Carbon" val={s.combustion.fuel_assay.carbon_wt_pct} unit="wt%" /><Metric name="Hydrogen" val={s.combustion.fuel_assay.hydrogen_wt_pct} unit="wt%" /><Metric name="Oxygen" val={s.combustion.fuel_assay.oxygen_wt_pct} unit="wt%" />
            <Metric name="Sulphur" val={s.combustion.fuel_assay.sulphur_wt_pct} unit="wt%" /><Metric name="Moisture" val={s.combustion.fuel_assay.moisture_wt_pct} unit="wt%" /><Metric name="Ash" val={s.combustion.fuel_assay.ash_wt_pct} unit="wt%" /><Metric name="Stoich. air requirement" val={s.combustion.fuel_assay.stoichiometric_air_kg_per_kg_fuel} unit="kg/kg" />
          </div>
          <p className="hint">Use an actual laboratory coal report before any site-specific training.</p>
        </section>
      </>}

      {tab === 'Coal Mills' && <section className="panel"><div className="panelhead"><h2>Individual bowl mill control</h2><span className="tag">6 MILL TRAIN</span></div>
        <div className="millgrid">{s.mills.map(m => <div className={'mill ' + (m.running ? 'running' : 'standby') + (m.trip ? ' tripped' : '')} key={m.name}>
          <div className="millhead"><Factory size={20} /><b>MILL {m.name}</b><Pill ok={m.alarm === 'RUNNING'} text={m.alarm} /></div>
          <div className="millstats"><span>Coal <b>{fmt(m.coal_tph)} t/h</b></span><span>PA <b>{fmt(m.pa_flow_tph)} t/h</b></span><span>Outlet <b className={m.running && m.outlet_temp_c < 62 ? 'danger' : ''}>{fmt(m.outlet_temp_c)} °C</b></span><span>DP <b className={m.differential_pressure_kpa > 4.6 ? 'danger' : ''}>{fmt(m.differential_pressure_kpa, 2)} kPa</b></span><span>Motor <b>{fmt(m.motor_current_pct, 0)}%</b></span><span>Zone <b>{zoneMap[m.name]}</b></span></div>
          <div className="equipbuttons"><button onClick={() => mill(m.name, 'start')}>Start</button><button onClick={() => mill(m.name, 'stop')}>Stop</button><button onClick={() => mill(m.name, 'trip_reset')}>Reset</button></div>
          <Range label="Feeder" value={m.feeder_pct} min={0} max={100} disabled={!m.running} onChange={v => mill(m.name, 'feeder', v)} />
        </div>)}</div>
        <p className="hint">Simplified training controls. Start permissives, seal-air sequencing, lubrication, classifier, fire detection and mill protection matrices are not implemented.</p>
      </section>}

      {tab === 'Fans & Draft' && <>
        <section className="panel"><div className="panelhead"><h2>Individual fan control</h2><span className="tag">2 ID + 2 FD + 2 PA</span></div>
          <div className="fanGrid">{s.fans.map(f => <div className="fanCard" key={f.name}><Wind /><b>{f.name}</b><Pill ok={f.running} text={f.alarm} /><strong>{fmt(f.actual_pct)}%</strong><small>Motor current index {fmt(f.current_pct)}%</small>
            <div className="equipbuttons"><button onClick={() => fan(f.name, 'start')}>Start</button><button onClick={() => fan(f.name, 'stop')}>Stop</button><button onClick={() => fan(f.name, 'trip_reset')}>Reset</button></div>
            <Range label="Speed demand" value={f.demand_pct} min={0} max={100} disabled={!f.running} onChange={v => fan(f.name, 'speed', v)} /></div>)}</div>
        </section>
        <section className="panel"><h2>Draft / air indicators</h2><div className="metrics"><Metric name="Furnace pressure" val={s.furnace_pressure_pa} unit="Pa" cls={Math.abs(s.furnace_pressure_pa + 120) > 200 ? 'danger' : ''} /><Metric name="Windbox pressure" val={s.windbox_pressure_kpa} unit="kPa" /><Metric name="PA flow" val={s.pa_flow_tph} unit="t/h" /><Metric name="SA flow" val={s.sa_flow_tph} unit="t/h" /></div>
          <Trend data={hist} height={200} lines={[['draft', 'Furnace draft Pa', '#6ed1a5']]} /></section>
      </>}

      {tab === 'Steam Temperature' && <div className="grid2">
        <section className="panel"><h2>Steam conditions</h2><div className="metrics smallmetrics"><Metric name="Main steam temp" val={s.main_steam_temp_c} unit="°C" cls={s.main_steam_temp_c > 575 ? 'danger' : ''} /><Metric name="Reheat steam temp" val={s.reheat_temp_c} unit="°C" /><Metric name="MS pressure" val={s.main_steam_pressure_mpa} unit="MPa" /><Metric name="Separator temp" val={s.separator_temp_c} unit="°C" /></div>
          <Trend data={hist} height={200} lines={[['ms', 'MS °C', '#e8a87c'], ['rh', 'RH °C', '#56b4e9']]} /></section>
        <section className="panel"><h2>Temperature control</h2><Range label="Attemperator spray demand (%)" value={controls.spray} min={0} max={35} onChange={v => setControl('spray', v)} />
          <p className="hint">Lumped first-order thermal response only. SH/RH stage metal temperatures, spray valve characteristics, drains, bypasses and OEM control curves are not represented.</p></section>
      </div>}

      {tab === 'Low-load & Flex Operation' && <>
        <section className="panel"><div className="panelhead"><h2>Flexible-load training selector</h2><span className="tag">ILLUSTRATIVE LOAD CASES</span></div>
          <div className="equipbuttons big">{[30, 40, 50, 75, 100].map(p => <button key={p} className={Math.round(s.low_load.target_load_pct) === p ? 'active' : ''} onClick={() => command('low_load_target', 'load_pct', p)}>{p}% LOAD</button>)}</div>
          <div className="metrics">
            <Metric name="Target load" val={s.low_load.target_load_mw} unit="MW" /><Metric name="Actual load" val={s.load_mw} unit="MW" /><Metric name="Tracking error" val={s.low_load.load_tracking_error_mw} unit="MW" /><Metric name="Observed ramp rate" val={s.low_load.observed_ramp_rate_mw_min} unit="MW/min" />
            <Metric name="Target coal demand" val={s.low_load.target_coal_tph} unit="t/h" /><Metric name="Actual coal flow" val={s.low_load.actual_coal_tph} unit="t/h" /><Metric name="Active mills" val={s.mills_running} unit="mills" /><Metric name="Coal per active mill" val={s.low_load.coal_per_active_mill_tph} unit="t/h" />
            <Metric name="Mill firing balance" val={s.low_load.mill_firing_balance_index} unit="%" /><Metric name="Low-load combustion index" val={s.low_load.low_load_combustion_index} unit="%" /><Metric name="Gas distribution index" val={s.low_load.gas_temperature_distribution_index} unit="%" /><Metric name="Load case" val={s.low_load.load_band} unit="" />
          </div>
          <Trend data={hist} height={200} lines={[['load', 'Load MW', '#56b4e9'], ['coal', 'Coal t/h', '#d9a441']]} />
          <p className="hint">A load case distributes an illustrative coal demand equally across mills currently running. It does not start mills or represent an OEM load schedule. The observed ramp rate is a model output, not a recommended ramp limit.</p>
        </section>
        <div className="grid2">
          <section className="panel"><div className="panelhead"><h2>Conceptual mill-to-burner-zone mapping</h2><span className="tag">EDITABLE TRAINING MAP</span></div>
            <div className="fanGrid">{MILLS.map(m => <div className="fanCard" key={m}><b>MILL {m}</b><strong>ZONE {zoneMap[m]}</strong><label className="control"><span>Assign conceptual zone</span>
              <select value={zoneMap[m]} onChange={e => command('low_load_mapping', { ...zoneMap, [m]: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6].map(z => <option key={z} value={z}>Zone {z}</option>)}</select></label></div>)}</div>
            <p className="hint">User-editable conceptual mapping. Replace it with the actual mill-to-burner pipe and elevation arrangement from approved plant drawings before plant-specific use.</p></section>
          <section className="panel"><div className="panelhead"><h2>Furnace gas-temperature proxies</h2><span className="tag">NOT MEASURED VALUES</span></div>
            <div className="metrics smallmetrics"><Metric name="FEGT model" val={s.fegt_c} unit="°C" /><Metric name="LTSH gas inlet proxy" val={s.low_load.ltsh_gas_inlet_temp_proxy_c} unit="°C" /><Metric name="LTSH gas outlet proxy" val={s.low_load.ltsh_gas_outlet_temp_proxy_c} unit="°C" /><Metric name="Final SH gas inlet proxy" val={s.low_load.final_sh_gas_inlet_temp_proxy_c} unit="°C" /></div>
            <p className="hint">LTSH and final SH temperatures are illustrative gas-side proxies, not tube-metal or steam temperatures, alarm limits or operating targets.</p></section>
        </div>
        <section className="panel"><div className="panelhead"><h2>Mill contribution by conceptual burner zone</h2><span className="tag">LIVE MODEL DISTRIBUTION</span></div>
          <div className="fanGrid">{s.low_load.zone_fuel_tph.map((v, i) => <div className="fanCard" key={i}><b>ZONE {i + 1}</b><strong>{fmt(v)} t/h</strong><div className="bar"><i style={{ width: Math.min(100, v / Math.max(1, ...s.low_load.zone_fuel_tph) * 100) + '%' }} /></div></div>)}</div>
          <p className="hint">Model status: {s.low_load.operating_note}</p></section>
      </>}

      {tab === 'Scenarios' && <div className="grid2">
        <section className="panel"><div className="panelhead"><h2>Scenario library</h2><span className="tag">{scenarios.length} TRAINING SCENARIOS</span></div>
          <div className="filters">{['All', 'Beginner', 'Intermediate', 'Advanced'].map(x => <button key={x} className={levelFilter === x ? 'active' : ''} onClick={() => setLevelFilter(x)}>{x}</button>)}</div>
          <div className="scenarioList">{shownScenarios.map(x => <div className={'scenarioRow' + (scenario?.id === x.id ? ' current' : '')} key={x.id}><div><b>{String(x.id).padStart(2, '0')} · {x.name}</b><small>{x.objective}</small></div><span className={'level ' + x.level.toLowerCase()}>{x.level}</span><button onClick={() => start(x.id)}>Start</button></div>)}</div>
          <p className="hint">Starting a scenario resets the model, applies its disturbance or load case and clears the action log. Then open Assessment to score the response.</p>
        </section>
        <section className="panel"><div className="panelhead"><h2>Instructor disturbances</h2><span className="tag">INJECT DURING A RUN</span></div>
          {[...new Set(disturbances.map(d => d.group))].map(g => <div key={g} className="distGroup"><small>{g}</small><div className="equipbuttons">{disturbances.filter(d => d.group === g).map(d =>
            <button key={d.id} className={s.active_faults.includes(d.id) ? 'active danger-btn' : ''} onClick={() => command('disturbance', d.id)}><Zap size={12} /> {d.name}</button>)}</div></div>)}
          <div className="equipbuttons"><button onClick={() => command('clear_disturbances')}>Clear all disturbances</button></div>
          <p className="hint">Clearing disturbances removes the fault conditions; tripped mills and fans stay stopped until the trainee restarts them.</p>
        </section>
      </div>}

      {tab === 'Assessment' && <section className="panel"><div className="panelhead"><h2>Operator assessment</h2><button onClick={getReport}>Generate report</button></div>
        {report ? <>
          <div className="score"><strong className={report.score >= 80 ? '' : 'danger'}>{report.score}</strong><span>/ 100 · {report.competency}{report.scenario ? ` · ${report.scenario.name}` : ''} · {report.elapsed_s} s simulated</span></div>
          <p className="hint">{report.notice}</p>
          <h3>Deductions</h3>{report.deductions.length ? <table><tbody>{report.deductions.map(d => <tr key={d.reason}><td className="danger">−{d.points}</td><td>{d.reason}</td></tr>)}</tbody></table> : <p className="hint">No deductions.</p>}
          <div className="grid2 even">
            <div><h3>Operator actions ({report.actions.length})</h3><div className="logbox"><table><tbody>{report.actions.map((a, i) => <tr key={i}><td>{a.t}s</td><td>{a.type.replace(/_/g, ' ')}</td><td>{[a.name, a.command, a.key, a.value ?? a.load_pct, a.fault, a.scenario].filter(x => x != null && x !== '').join(' · ')}</td></tr>)}</tbody></table></div></div>
            <div><h3>Model events ({report.events.length})</h3><div className="logbox"><table><tbody>{report.events.map((e, i) => <tr key={i}><td>{e.t}s</td><td>{e.type}</td><td>{e.message}</td></tr>)}</tbody></table></div></div>
          </div>
          <details><summary>Final process conditions (raw data)</summary><pre>{JSON.stringify(report.final_state, null, 2)}</pre></details>
        </> : <p className="hint">Run a scenario, respond to it, then select Generate report. This preliminary end-state score is not a competency certification.</p>}
      </section>}

      <footer>TRAINING SIMULATOR ONLY · NO LIVE DCS CONNECTION · ILLUSTRATIVE MODEL · NOT FOR OPERATING DECISIONS</footer>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
