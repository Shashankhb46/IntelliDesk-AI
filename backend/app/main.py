import os
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from .database import Base, engine, get_db, SessionLocal
from .models import Ticket, TicketEvent, Team, Agent, SLARule
from .schemas import TicketCreate, TicketUpdate
from .services import classify, severity_for, recommend_assignment, sla_risk, mask_pii, seed_defaults, DEFAULT_RULES

Base.metadata.create_all(bind=engine)
app = FastAPI(title="IntelliDesk AI API", version="1.0.0",
              description="Local-first AI complaint ticketing MVP")
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

allowed_origins += [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    db = SessionLocal()
    try: seed_defaults(db)
    finally: db.close()

def ticket_dict(t):
    return {
        "id": t.id, "ticket_key": t.ticket_key, "subject": t.subject,
        "description": mask_pii(t.description), "category": t.category,
        "category_confidence": round(t.category_confidence, 4),
        "severity": t.severity, "severity_reason": t.severity_reason,
        "status": t.status, "team_id": t.team_id,
        "team": t.team.name if t.team else "Unassigned",
        "agent_id": t.agent_id, "agent": t.agent.name if t.agent else "Unassigned",
        "created_at": t.created_at.isoformat(), "due_at": t.due_at.isoformat(),
        "sla_risk": round(t.sla_risk, 4), "sla_risk_label": t.sla_risk_label,
        "escalated": t.escalated
    }

@app.get("/api/health")
def health():
    return {"status":"ok","application":"IntelliDesk AI"}

@app.post("/api/tickets/analyze")
def analyze(payload: TicketCreate, db: Session = Depends(get_db)):
    category, confidence = classify(payload.description + " " + payload.subject)
    severity, reason = severity_for(payload.description, payload.customer_impact, payload.affected_customers)
    team, agent, assignment_reason = recommend_assignment(db, category)
    open_count = db.query(Ticket).filter(Ticket.status.notin_(["Resolved","Closed"])).count()
    rule = db.query(SLARule).filter(SLARule.severity == severity).first()
    minutes = rule.resolution_minutes if rule else DEFAULT_RULES[severity][1]
    risk = sla_risk((severity, open_count, minutes))
    return {"category":category, "confidence":round(confidence,4), "severity":severity,
            "severity_reason":reason, "team":team.name if team else "Unassigned",
            "agent":agent.name if agent else "Unassigned", "assignment_reason":assignment_reason,
            "sla_risk":round(risk,4), "sla_risk_label":"High" if risk >= .65 else "Medium" if risk >= .35 else "Low",
            "explanation":"Category is predicted by the local text classifier. Severity combines impact inputs and transparent urgency rules. Assignment uses category ownership and current open-ticket counts. SLA risk is a model estimate."}

@app.post("/api/tickets")
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db)):
    category, confidence = classify(payload.description + " " + payload.subject)
    severity, reason = severity_for(payload.description, payload.customer_impact, payload.affected_customers)
    team, agent, assignment_reason = recommend_assignment(db, category)
    open_count = db.query(Ticket).filter(Ticket.status.notin_(["Resolved","Closed"])).count()
    resolution_minutes = db.query(SLARule).filter(SLARule.severity == severity).first()
    resolution_minutes = resolution_minutes.resolution_minutes if resolution_minutes else DEFAULT_RULES[severity][1]
    risk = sla_risk((severity, open_count, resolution_minutes))
    now = datetime.utcnow()
    ticket = Ticket(ticket_key=f"ID-{now.strftime('%y%m%d')}-{now.strftime('%H%M%S%f')[-6:]}",
                    subject=payload.subject, description=payload.description, category=category,
                    category_confidence=confidence, severity=severity, severity_reason=reason,
                    team_id=team.id if team else None, agent_id=agent.id if agent else None,
                    created_at=now, updated_at=now, due_at=now+timedelta(minutes=resolution_minutes),
                    sla_risk=risk, sla_risk_label="High" if risk >= .65 else "Medium" if risk >= .35 else "Low")
    db.add(ticket); db.flush()
    db.add(TicketEvent(ticket_id=ticket.id, action="Created",
                       details=f"AI category: {category} ({confidence:.1%}); severity: {severity}. {assignment_reason}"))
    db.commit(); db.refresh(ticket)
    return ticket_dict(ticket)

@app.get("/api/tickets")
def list_tickets(status: str | None = None, severity: str | None = None,
                 search: str | None = None, limit: int = Query(100, ge=1, le=500),
                 offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    q = db.query(Ticket).options(joinedload(Ticket.team), joinedload(Ticket.agent))
    if status: q = q.filter(Ticket.status == status)
    if severity: q = q.filter(Ticket.severity == severity)
    if search: q = q.filter((Ticket.ticket_key.contains(search)) | (Ticket.subject.contains(search)))
    rows = q.order_by(Ticket.created_at.desc()).offset(offset).limit(limit).all()
    return [ticket_dict(t) for t in rows]

@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    t = db.query(Ticket).options(joinedload(Ticket.team), joinedload(Ticket.agent)).filter(Ticket.id == ticket_id).first()
    if not t: raise HTTPException(404, "Ticket not found")
    events = db.query(TicketEvent).filter(TicketEvent.ticket_id == ticket_id).order_by(TicketEvent.created_at.desc()).all()
    result = ticket_dict(t)
    result["events"] = [{"action":e.action,"details":e.details,"created_at":e.created_at.isoformat()} for e in events]
    result["severity_reason"] = t.severity_reason
    return result

@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: int, payload: TicketUpdate, db: Session = Depends(get_db)):
    t = db.query(Ticket).options(joinedload(Ticket.team), joinedload(Ticket.agent)).filter(Ticket.id == ticket_id).first()
    if not t: raise HTTPException(404, "Ticket not found")
    changes = []
    if payload.status:
        if payload.status not in ["Open","In Progress","Waiting","Resolved","Closed"]:
            raise HTTPException(400, "Invalid status")
        t.status = payload.status; changes.append(f"Status changed to {payload.status}")
    if payload.severity:
        if payload.severity not in ["Critical","High","Medium","Low"]: raise HTTPException(400, "Invalid severity")
        t.severity = payload.severity
        rule = db.query(SLARule).filter(SLARule.severity == payload.severity).first()
        resolution_minutes = rule.resolution_minutes if rule else DEFAULT_RULES[payload.severity][1]
        t.due_at = t.created_at + timedelta(minutes=resolution_minutes)
        changes.append(f"Severity manually overridden to {payload.severity}; SLA deadline recalculated")
    if payload.team_id is not None:
        team = db.get(Team, payload.team_id)
        if not team: raise HTTPException(404, "Team not found")
        t.team_id = team.id; changes.append(f"Team manually assigned to {team.name}")
    if payload.agent_id is not None:
        agent = db.get(Agent, payload.agent_id)
        if not agent: raise HTTPException(404, "Agent not found")
        t.agent_id = agent.id; changes.append(f"Agent manually assigned to {agent.name}")
    t.updated_at = datetime.utcnow()
    for c in changes: db.add(TicketEvent(ticket_id=t.id, action="Updated", details=c))
    if not changes: raise HTTPException(400, "No updates supplied")
    db.commit(); db.refresh(t)
    return ticket_dict(t)

@app.post("/api/tickets/{ticket_id}/escalate")
def escalate(ticket_id: int, db: Session = Depends(get_db)):
    t = db.query(Ticket).options(joinedload(Ticket.team), joinedload(Ticket.agent)).filter(Ticket.id == ticket_id).first()
    if not t: raise HTTPException(404, "Ticket not found")
    t.escalated = True; t.updated_at = datetime.utcnow()
    db.add(TicketEvent(ticket_id=t.id, action="Escalated", details="Manually escalated by support operator. Review owner and SLA immediately."))
    db.commit(); db.refresh(t)
    return ticket_dict(t)

@app.get("/api/teams")
def teams(db: Session = Depends(get_db)):
    result=[]
    for team in db.query(Team).all():
        agents=[]
        for a in team.agents:
            count=db.query(Ticket).filter(Ticket.agent_id==a.id, Ticket.status.notin_(["Resolved","Closed"])).count()
            agents.append({"id":a.id,"name":a.name,"active":a.active,"open_tickets":count})
        result.append({"id":team.id,"name":team.name,"categories":team.categories,"agents":agents})
    return result

@app.get("/api/sla-rules")
def sla_rules(db: Session = Depends(get_db)):
    return [{"severity":r.severity,"response_minutes":r.response_minutes,"resolution_minutes":r.resolution_minutes}
            for r in db.query(SLARule).order_by(SLARule.id).all()]

@app.put("/api/sla-rules/{severity}")
def update_sla_rule(severity: str, payload: dict, db: Session = Depends(get_db)):
    if severity not in DEFAULT_RULES: raise HTTPException(400,"Invalid severity")
    response=int(payload.get("response_minutes",0)); resolution=int(payload.get("resolution_minutes",0))
    if not (1 <= response <= resolution <= 43200): raise HTTPException(400,"Require 1 <= response <= resolution <= 43200")
    rule=db.query(SLARule).filter(SLARule.severity==severity).first()
    rule.response_minutes=response; rule.resolution_minutes=resolution
    db.commit()
    return {"severity":severity,"response_minutes":response,"resolution_minutes":resolution}

@app.get("/api/analytics")
def analytics(db: Session = Depends(get_db)):
    tickets=db.query(Ticket).all()
    total=len(tickets); active=sum(t.status not in ["Resolved","Closed"] for t in tickets)
    breached=sum(t.due_at < datetime.utcnow() and t.status not in ["Resolved","Closed"] for t in tickets)
    by_severity={s:sum(t.severity==s for t in tickets) for s in ["Critical","High","Medium","Low"]}
    by_category={}
    for t in tickets: by_category[t.category]=by_category.get(t.category,0)+1
    risk_count=sum(t.sla_risk >= .65 and t.status not in ["Resolved","Closed"] for t in tickets)
    return {"total":total,"active":active,"resolved":total-active,"overdue":breached,
            "high_risk":risk_count,"by_severity":by_severity,
            "by_category":[{"name":k,"value":v} for k,v in sorted(by_category.items(),key=lambda x:-x[1])],
            "recent":[ticket_dict(t) for t in sorted(tickets,key=lambda x:x.created_at,reverse=True)[:6]]}

