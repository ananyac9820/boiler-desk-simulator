// In-browser simulation engine.
// Runs the exact Python model from backend/app/ inside the browser using Pyodide,
// so no server is needed: the app works as a static site (Vercel, tablet, etc.).

export const PYODIDE_VERSION = '314.0.8';
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

// Bundle the Python sources at build time.
const sources = import.meta.glob(['../../backend/app/*.py', '!../../backend/app/main.py'], { query: '?raw', import: 'default', eager: true });

const GLUE = `
import json
from app.service import SimulatorService, CommandError
_svc = SimulatorService()
_ALLOWED = {"health","configuration","state","scenarios","disturbances","step","control",
            "once_through_control","combustion_control","mill","fan","low_load_target",
            "low_load_mapping","fuel_assay","update_fuel_assay","disturbance",
            "clear_disturbances","start_scenario","reset","report"}
def dispatch(method, args_json):
    if method not in _ALLOWED:
        return json.dumps({"ok": False, "error": "Unknown command"})
    try:
        return json.dumps({"ok": True, "data": getattr(_svc, method)(*json.loads(args_json))})
    except CommandError as e:
        return json.dumps({"ok": False, "error": str(e)})
`;

export async function createEngine(onProgress = () => {}) {
  onProgress('Downloading Python runtime…');
  const { loadPyodide } = await import(/* @vite-ignore */ PYODIDE_URL + 'pyodide.mjs');
  const py = await loadPyodide({ indexURL: PYODIDE_URL });
  onProgress('Loading 660 MW boiler model…');
  py.FS.mkdirTree('/home/pyodide/app');
  for (const [path, code] of Object.entries(sources)) {
    py.FS.writeFile('/home/pyodide/app/' + path.split('/').pop(), code);
  }
  py.runPython(GLUE);
  const dispatch = py.globals.get('dispatch');
  const call = (method, ...args) => {
    const res = JSON.parse(dispatch(method, JSON.stringify(args)));
    if (!res.ok) throw new Error(res.error || 'Command rejected');
    return res.data;
  };
  onProgress('Starting simulation…');
  return { call, version: call('health').version };
}
