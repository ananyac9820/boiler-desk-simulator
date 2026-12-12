# Backend

`python -m venv .venv && source .venv/bin/activate` (Windows: `.venv\\Scripts\\activate`)

`pip install -r requirements.txt`

From the `backend` directory: `uvicorn app.main:app --reload`

API docs: http://localhost:8000/docs

**Safety:** This is an illustrative training model. It is not OEM validated, does not implement real protection logic, and must never connect to or control a live DCS. All numerical values are placeholders.
