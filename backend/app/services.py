from pathlib import Path
import re, joblib
from functools import lru_cache
from datetime import datetime, timedelta
from sqlalchemy import func
from .models import Team, Agent, Ticket, TicketEvent, SLARule

BASE = Path(__file__).resolve().parents[1]
MODEL_DIR = BASE / "ml"
CATEGORIES = [
    "Technical Support", "Payment & Billing", "Account & Login",
    "Delivery & Shipping", "Product & Service", "Refund & Cancellation",
    "Security & Fraud", "General Enquiry"
]
DEFAULT_RULES = {
    "Critical": (15, 240), "High": (60, 480),
    "Medium": (240, 1440), "Low": (1440, 4320)
}
TEAM_MAP = {
    "Technical Support": "IT Support",
    "Payment & Billing": "Finance Team",
    "Account & Login": "Account Support",
    "Delivery & Shipping": "Logistics",
    "Product & Service": "Product Support",
    "Refund & Cancellation": "Customer Relations",
    "Security & Fraud": "Security Team",
    "General Enquiry": "Customer Relations",
}
@lru_cache(maxsize=4)
def load_model(name):
    path = MODEL_DIR / name
    try:
        return joblib.load(path)
    except Exception:
        return None

def classify(text):
    model = load_model("category_model.joblib")
    if model is None:
        return "General Enquiry", 0.0
    probs = model.predict_proba([text])[0]
    idx = probs.argmax()
    return str(model.classes_[idx]), float(probs[idx])

def severity_for(text, impact=1, affected=1):
    t = text.lower()
    reasons = []
    critical_terms = ["data breach", "account hacked", "security breach", "entire system down",
                      "all customers", "service outage", "fraudulent access"]
    high_terms = ["double charged", "money deducted", "payment failed", "cannot access",
                  "unable to login", "production down", "urgent"]
    if any(x in t for x in critical_terms) or affected >= 500:
        severity = "Critical"
        reasons.append("Critical security, widespread outage, or very large customer impact signal.")
    elif impact >= 4 or affected >= 50 or any(x in t for x in high_terms):
        severity = "High"
        reasons.append("High impact, payment/access disruption, or elevated affected-customer count.")
    elif impact >= 2:
        severity = "Medium"
        reasons.append("Moderate customer impact was selected.")
    else:
        severity = "Low"
        reasons.append("No high-urgency signal detected; defaulted to routine priority.")
    return severity, " ".join(reasons)

def recommend_assignment(db, category):
    team_name = TEAM_MAP.get(category, "Customer Relations")
    team = db.query(Team).filter(Team.name == team_name).first()
    if not team:
        return None, None, "No configured team found; administrator review required."
    agents = db.query(Agent).filter(Agent.team_id == team.id, Agent.active == True).all()
    if not agents:
        return team, None, f"{team.name} recommended; no active agent is configured."
    counts = dict(db.query(Ticket.agent_id, func.count(Ticket.id))
                  .filter(Ticket.agent_id.in_([a.id for a in agents]),
                          Ticket.status.notin_(["Resolved", "Closed"]))
                  .group_by(Ticket.agent_id).all())
    agent = min(agents, key=lambda a: (counts.get(a.id, 0), a.id))
    return team, agent, f"{team.name} selected for {category}; {agent.name} has the lowest open-ticket count ({counts.get(agent.id, 0)})."

def sla_risk(features):
    model = load_model("sla_model.joblib")
    if model is None:
        # Conservative transparent fallback until the model has been trained.
        severity, workload, remaining = features
        score = min(.95, .12 + {"Low": 0, "Medium": .12, "High": .22, "Critical": .3}[severity]
                    + min(workload, 30) * .012 + (0.25 if remaining < 60 else 0))
        return score
    return float(model.predict_proba([[{"Low":0,"Medium":1,"High":2,"Critical":3}[features[0]],
                                       features[1], features[2]]])[0][1])

def mask_pii(text):
    text = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[EMAIL REDACTED]', text)
    text = re.sub(r'(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)', '[PHONE REDACTED]', text)
    return text

def seed_defaults(db):
    if db.query(Team).count() == 0:
        specs = {
            "IT Support":"Technical Support", "Finance Team":"Payment & Billing",
            "Account Support":"Account & Login", "Logistics":"Delivery & Shipping",
            "Product Support":"Product & Service", "Customer Relations":"Refund & Cancellation;General Enquiry",
            "Security Team":"Security & Fraud"
        }
        for name, cats in specs.items():
            team = Team(name=name, categories=cats); db.add(team); db.flush()
            for suffix in ["A", "B"]:
                db.add(Agent(name=f"{name} Agent {suffix}", team_id=team.id))
    if db.query(SLARule).count() == 0:
        for sev, (response, resolution) in DEFAULT_RULES.items():
            db.add(SLARule(severity=sev, response_minutes=response, resolution_minutes=resolution))
    db.commit()
