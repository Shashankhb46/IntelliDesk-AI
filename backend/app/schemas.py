from pydantic import BaseModel, Field, ConfigDict
from typing import Optional

class TicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=10, max_length=10000)
    customer_impact: int = Field(default=1, ge=1, le=5)
    affected_customers: int = Field(default=1, ge=1, le=1000000)

class TicketUpdate(BaseModel):
    status: Optional[str] = None
    severity: Optional[str] = None
    team_id: Optional[int] = None
    agent_id: Optional[int] = None

class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_key: str
    subject: str
    description: str
    category: str
    category_confidence: float
    severity: str
    severity_reason: str
    status: str
    team_id: Optional[int]
    agent_id: Optional[int]
    created_at: str
    due_at: str
    sla_risk: float
    sla_risk_label: str
    escalated: bool
