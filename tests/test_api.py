from fastapi.testclient import TestClient
import time
import sys
import os
import pytest

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_read_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Welcome" in response.json()["message"]

def test_list_tools(client):
    response = client.get("/tools")
    assert response.status_code == 200
    tools = response.json()
    assert "cyclomatic_complexity" in tools
    assert "linter" in tools

def test_run_preloaded_workflow(client):
    # Test the hardcoded 'code-review-agent'
    payload = {
        "graph_id": "code-review-agent",
        "initial_state": {
            "code": "def foo():\n    print('hello')",
            "threshold": 80
        }
    }
    response = client.post("/graph/run", json=payload)
    assert response.status_code == 200
    data = response.json()
    run_id = data["run_id"]
    assert data["status"] == "pending"

    # Poll for completion
    for _ in range(10):
        time.sleep(0.5)
        state_res = client.get(f"/graph/state/{run_id}")
        assert state_res.status_code == 200
        state_data = state_res.json()
        if state_data["status"] == "completed":
            final_state = state_data["final_state"]
            assert final_state["quality_score"] >= 80
            assert "logger.info" in final_state["code"] # Check modification
            break
    else:
        assert False, "Workflow did not complete in time"

def test_create_and_run_dynamic_graph(client):
    from app.core.registry import registry
    
    # Register test tools dynamically
    @registry.register("test_node_1")
    def test_node_1(state):
        return {"step1": True}
        
    @registry.register("test_node_2")
    def test_node_2(state):
        return {"step2": True}
        
    # Now create graph
    graph_def = {
        "nodes": ["test_node_1", "test_node_2"],
        "edges": [{"from_node": "test_node_1", "to_node": "test_node_2"}],
        "entry_point": "test_node_1"
    }
    
    res = client.post("/graph/create", json=graph_def)
    assert res.status_code == 200
    graph_id = res.json()["graph_id"]
    
    # Run it
    run_res = client.post("/graph/run", json={"graph_id": graph_id, "initial_state": {}})
    run_id = run_res.json()["run_id"]
    
    # Poll
    for _ in range(5):
        time.sleep(0.1)
        state_res = client.get(f"/graph/state/{run_id}")
        if state_res.json()["status"] == "completed":
            final = state_res.json()["final_state"]
            assert final.get("step1") is True
            assert final.get("step2") is True
            break
    else:
        assert False, "Dynamic graph failed"

def test_websocket_logs(client):
    # Run the preloaded workflow again
    payload = {
        "graph_id": "code-review-agent",
        "initial_state": {
            "code": "def foo(): pass",
            "threshold": 0 # Should finish quickly
        }
    }
    run_res = client.post("/graph/run", json=payload)
    run_id = run_res.json()["run_id"]
    
    # Connect to WebSocket
    with client.websocket_connect(f"/ws/run/{run_id}") as websocket:
        messages = []
        while True:
            data = websocket.receive_json()
            messages.append(data)
            if data.get("type") == "status" and data.get("status") in ["completed", "failed"]:
                break
        
        # Verify we got logs
        log_msgs = [m for m in messages if m.get("type") == "logs"]
        assert len(log_msgs) > 0
        assert "logs" in log_msgs[0]
        
        # Verify completion
        status_msg = messages[-1]
        assert status_msg["status"] == "completed"
