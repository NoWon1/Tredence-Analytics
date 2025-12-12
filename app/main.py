import uuid
import asyncio
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, BackgroundTasks
from contextlib import asynccontextmanager

from app.core.engine import WorkflowEngine
from app.core.registry import registry
from app.api.models import GraphDefinition, CreateGraphResponse, RunGraphRequest, RunGraphResponse
from app.workflows.code_review import create_code_review_workflow

# --- Storage ---
graphs: Dict[str, WorkflowEngine] = {}
runs: Dict[str, Dict[str, Any]] = {}

# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load pre-defined workflows
    code_review_graph = create_code_review_workflow()
    graphs["code-review-agent"] = code_review_graph
    print("Loaded default workflow: 'code-review-agent'")
    yield
    print("Shutting down...")

app = FastAPI(title="AI Agent Workflow Engine", lifespan=lifespan)

# --- Helpers ---

async def execute_workflow_task(run_id: str, graph: WorkflowEngine, initial_state: Dict[str, Any]):
    """Background task to run the workflow."""
    try:
        runs[run_id]["status"] = "running"
        result = await graph.run(initial_state)
        runs[run_id]["status"] = "completed"
        runs[run_id]["final_state"] = result["final_state"]
        runs[run_id]["history"] = result["history"]
    except Exception as e:
        runs[run_id]["status"] = "failed"
        runs[run_id]["error"] = str(e)

# --- Endpoints ---

@app.get("/")
def read_root():
    return {"message": "Welcome to the AI Agent Workflow Engine. Visit /docs for API docs."}

@app.post("/graph/create", response_model=CreateGraphResponse)
def create_graph(definition: GraphDefinition):
    """
    Create a new graph dynamically using registered tools as nodes.
    """
    engine = WorkflowEngine()
    
    # Add Nodes
    for node_name in definition.nodes:
        func = registry.get_tool(node_name)
        if not func:
            raise HTTPException(status_code=400, detail=f"Tool/Node '{node_name}' not found in registry.")
        engine.add_node(node_name, func)
    
    # Add Edges
    for edge in definition.edges:
        try:
            engine.add_edge(edge.from_node, edge.to_node)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
            
    # Set Entry Point
    try:
        engine.set_entry_point(definition.entry_point)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    graph_id = str(uuid.uuid4())
    graphs[graph_id] = engine
    
    return {"graph_id": graph_id, "message": "Graph created successfully."}

@app.post("/graph/run", response_model=RunGraphResponse)
async def run_graph(request: RunGraphRequest, background_tasks: BackgroundTasks):
    """
    Run a graph by ID.
    """
    graph_id = request.graph_id
    if graph_id not in graphs:
        raise HTTPException(status_code=404, detail="Graph not found.")
    
    graph = graphs[graph_id]
    run_id = str(uuid.uuid4())
    
    # Initialize run state
    runs[run_id] = {
        "status": "pending",
        "final_state": None,
        "history": [],
        "error": None
    }
    
    # Run in background to support long-running workflows
    background_tasks.add_task(execute_workflow_task, run_id, graph, request.initial_state)
    
    return {
        "run_id": run_id,
        "status": "pending"
    }

@app.get("/graph/state/{run_id}", response_model=RunGraphResponse)
def get_run_state(run_id: str):
    """
    Get the status and result of a workflow run.
    """
    if run_id not in runs:
        raise HTTPException(status_code=404, detail="Run ID not found.")
    
    run_data = runs[run_id]
    return {
        "run_id": run_id,
        "status": run_data["status"],
        "final_state": run_data.get("final_state"),
        "history": run_data.get("history"),
        "error": run_data.get("error")
    }

@app.get("/tools")
def list_tools():
    """List available tools/nodes that can be used in graphs."""
    return registry.list_tools()

from fastapi import WebSocket, WebSocketDisconnect

@app.websocket("/ws/run/{run_id}")
async def websocket_endpoint(websocket: WebSocket, run_id: str):
    """
    Stream the status of a workflow run via WebSocket.
    """
    await websocket.accept()
    try:
        last_step_count = 0
        while True:
            if run_id not in runs:
                await websocket.send_json({"error": "Run ID not found"})
                break
            
            run_data = runs[run_id]
            history = run_data.get("history", [])
            status = run_data.get("status")
            
            # Send new logs
            if len(history) > last_step_count:
                new_logs = history[last_step_count:]
                await websocket.send_json({"type": "logs", "logs": new_logs})
                last_step_count = len(history)
            
            if status in ["completed", "failed"]:
                await websocket.send_json({"type": "status", "status": status, "final_state": run_data.get("final_state")})
                break
            
            await asyncio.sleep(0.5)
            
    except WebSocketDisconnect:
        print(f"Client disconnected from run {run_id}")

