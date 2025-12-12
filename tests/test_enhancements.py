import pytest
import asyncio
import os
import sys
from fastapi.testclient import TestClient

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.main import app
from app.core.db import db
from app.core.engine import WorkflowEngine

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

@pytest.mark.asyncio
async def test_persistence():
    # Initialize DB (since we are running async test directly, lifespan might not trigger if we don't use TestClient context properly for async calls inside)
    # But TestClient handles lifespan.
    # We want to check if data is actually in the DB file.
    
    # Run a workflow via API
    with TestClient(app) as client:
        payload = {
            "graph_id": "code-review-agent",
            "initial_state": {"code": "pass", "threshold": 0}
        }
        res = client.post("/graph/run", json=payload)
        run_id = res.json()["run_id"]
        
        # Wait for completion
        await asyncio.sleep(2)
        
        # Check DB directly
        run_data = await db.get_run(run_id)
        assert run_data is not None
        assert run_data["status"] == "completed"
        print("Persistence Test Passed!")

@pytest.mark.asyncio
async def test_retry_logic():
    engine = WorkflowEngine()
    
    # Create a failing node
    attempts = 0
    def failing_node(state):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ValueError("Transient error")
        return {"success": True}
    
    # Add node with retries
    engine.add_node("fail_node", failing_node, retries=3)
    engine.set_entry_point("fail_node")
    
    # Run
    result = await engine.run({})
    
    assert result["final_state"]["success"] is True
    assert attempts == 3 # Failed twice, succeeded on 3rd attempt
    print("Retry Logic Test Passed!")
