# IntelliDesk AI

Local-first AI-powered customer complaint and ticket management MVP.
No paid APIs, API keys, cloud services, or hosted AI inference are required.

## Features
- Complaint intake and ticket creation
- TF-IDF + Logistic Regression category classifier
- Rule-assisted severity scoring with human override
- Workload-aware team/agent recommendation
- Random Forest SLA-breach risk model trained on synthetic history
- Configurable SLA targets
- Ticket status updates, escalation, audit timeline
- Dashboard analytics
- PII masking in displayed complaint text
- Synthetic dataset generator, model training and tests

## Requirements
- Windows 10/11
- Python 3.10–3.12 recommended
- Node.js 20+ and npm
- Internet is only needed once to install packages; runtime is local.

## Windows startup

### 1. Backend
Open PowerShell in this folder:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts\generate_data.py
python scripts\train_models.py
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000  
API docs: http://127.0.0.1:8000/docs

If PowerShell blocks activation:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.scripts.generate_data
```
Use the activated environment for the remaining commands.

### 2. Frontend (new PowerShell window)
```powershell
cd frontend
npm install
npm run dev
```
Open the local URL printed by Vite (normally http://localhost:5173).

## Re-train
From `backend` with the virtual environment active:
```powershell
python scripts\generate_data.py
python scripts\train_models.py
```

## Demo flow
1. Create a complaint using the New Ticket form.
2. Review predicted category, severity, team, agent and SLA risk.
3. Save the ticket.
4. Open Tickets, change status, assign an agent or escalate.
5. Review dashboard metrics and ticket timeline.

## Model and data notes
- The bundled training data is synthetic and intended for an MVP demonstration.
- Metrics from synthetic data are not evidence of real-world performance.
- The classifier and SLA predictor are lightweight scikit-learn models.
- SLA risk is a model estimate; deterministic deadline checks remain authoritative.
- All AI recommendations can be overridden by an authorized operator.
- Demo records use fictional identities. PII masking is applied to complaint text returned by the API.

## Project layout
```text
backend/app/       FastAPI app, routes, services, database
backend/ml/        saved models and evaluation metrics
backend/data/      synthetic training data
backend/scripts/   dataset generation and model training
backend/tests/     API and service tests
frontend/src/      React UI
```

## Hackathon demo data (optional)

To populate the dashboard with fictional tickets, open PowerShell in `backend` with the virtual environment active and run:

```powershell
python scripts\seed_demo.py
```

The script is safe to re-run: it detects existing `[DEMO]` tickets and does not duplicate them. It never deletes existing records. The demo records contain no real customer PII.

## Final presentation checklist

1. Start the API and frontend in separate terminals.
2. Open the Overview page and explain the ticket metrics.
3. Create a new complaint and show the AI analysis preview before creating it.
4. Open the ticket and explain category confidence, severity reason, owner recommendation and SLA risk.
5. Override severity or assignment, save, and show the activity timeline.
6. Escalate a ticket and show the escalation event.
7. Change an SLA target in SLA Settings and explain that future ticket deadlines use the configured rule.
8. Explain that the ML training data is synthetic and model scores are demonstration estimates, not validated production performance.
