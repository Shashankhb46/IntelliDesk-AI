from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)

def test_health():
    assert client.get("/api/health").json()["status"]=="ok"

def test_analyze():
    response=client.post("/api/tickets/analyze",json={
        "subject":"Duplicate payment","description":"My card was charged twice and payment was deducted twice.",
        "customer_impact":4,"affected_customers":1})
    assert response.status_code==200
    data=response.json()
    assert data["severity"] in ["Critical","High","Medium","Low"]
    assert "category" in data and "sla_risk" in data

def test_create_and_fetch():
    created=client.post("/api/tickets",json={
        "subject":"Need help with login","description":"I cannot reset my password and the login link is not arriving.",
        "customer_impact":2,"affected_customers":1})
    assert created.status_code==200
    ticket=created.json()
    fetched=client.get(f"/api/tickets/{ticket['id']}")
    assert fetched.status_code==200
    assert fetched.json()["ticket_key"]==ticket["ticket_key"]
