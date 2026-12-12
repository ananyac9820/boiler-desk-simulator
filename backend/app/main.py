"""Optional FastAPI server for the training simulator.

The deployed web app runs the same Python model directly in the browser
(Pyodide), so this server is only needed for API access or desktop development.
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio
from .service import SimulatorService, CommandError, VERSION

app = FastAPI(title="660 MW Boiler Training Simulator", version=VERSION)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
svc = SimulatorService()


class Control(BaseModel):
    key: str
    value: float


class ScenarioRequest(BaseModel):
    scenario_id: int


class EquipmentCommand(BaseModel):
    name: str
    command: str
    value: float = 0


class FaultRequest(BaseModel):
    fault: str


def call(fn, *args):
    try:
        return fn(*args)
    except CommandError as e:
        raise HTTPException(e.status, str(e))


@app.get('/api/health')
def health(): return svc.health()
@app.get('/api/configuration')
def configuration(): return svc.configuration()
@app.get('/api/state')
def state(): return svc.state()
@app.get('/api/events')
def events(): return svc.model.events
@app.get('/api/scenarios')
def scenarios(): return svc.scenarios()
@app.get('/api/disturbances')
def disturbances(): return svc.disturbances()
@app.get('/api/subsystems/once-through')
def once_through_state(): return svc.model.once_through.snapshot()
@app.get('/api/subsystems/combustion')
def combustion_state(): return svc.model.combustion.snapshot()
@app.get('/api/subsystems/heat-transfer')
def heat_transfer_state(): return svc.model.heat_transfer.snapshot()
@app.get('/api/subsystems/low-load')
def low_load_state(): return svc.model.low_load.snapshot()
@app.post('/api/subsystems/low-load/target')
def low_load_target(req: Control): return call(svc.low_load_target, req.key, req.value)
@app.post('/api/subsystems/low-load/mapping')
def low_load_mapping(payload: dict): return call(svc.low_load_mapping, payload.get('mill_to_zone'))
@app.get('/api/fuel-assay')
def fuel_assay_state(): return svc.fuel_assay()
@app.post('/api/fuel-assay')
def update_fuel_assay(payload: dict): return call(svc.update_fuel_assay, payload)
@app.post('/api/subsystems/once-through/control')
def once_through_control(req: Control): return call(svc.once_through_control, req.key, req.value)
@app.post('/api/subsystems/combustion/control')
def combustion_control(req: Control): return call(svc.combustion_control, req.key, req.value)
@app.post('/api/control')
def control(req: Control): return call(svc.control, req.key, req.value)
@app.post('/api/mill')
def mill(req: EquipmentCommand): return call(svc.mill, req.name, req.command, req.value)
@app.post('/api/fan')
def fan(req: EquipmentCommand): return call(svc.fan, req.name, req.command, req.value)
@app.post('/api/scenario/start')
def start_scenario(req: ScenarioRequest): return call(svc.start_scenario, req.scenario_id)
@app.post('/api/disturbance')
def disturbance(req: FaultRequest): return call(svc.disturbance, req.fault)
@app.post('/api/disturbance/clear')
def clear_disturbances(): return svc.clear_disturbances()
@app.post('/api/reset')
def reset(): return svc.reset()
@app.get('/api/report')
def report(): return svc.report()


@app.websocket('/ws/trends')
async def trends(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            await asyncio.sleep(1)
            await ws.send_json(svc.step(1))
    except (WebSocketDisconnect, RuntimeError):
        pass
