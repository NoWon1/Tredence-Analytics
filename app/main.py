import uuid
import asyncio
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from contextlib import asynccontextmanager

from app.core.engine import WorkflowEngine
from app.core.registry import registry
from app.core.db import db
from app.api.models import GraphDefinition, CreateGraphResponse, RunGraphRequest, RunGraphResponse
from app.workflows.code_review import create_code_review_workflow

# --- Cache for Active Engines ---
# We still need to keep active engines in memory to run them, 
# but we load their definitions from DB if not present.
active_engines: Dict[str, WorkflowEngine] = {}

# --- Lifespan ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB
    await db.init_db()
    
    # Load default workflow and save to DB if not exists
    code_review_graph = create_code_review_workflow()
    active_engines["code-review-agent"] = code_review_graph
    
    # Check if exists in DB, if not save it (mock definition for consistency)
    existing = await db.get_graph("code-review-agent")
    if not existing:
        # We construct a mock definition just to satisfy the schema
        definition = {
            "nodes": list(code_review_graph.nodes.keys()),
            "edges": [], # We don't easily serialize the full object graph here without more work
            "entry_point": code_review_graph.start_node
        }
        await db.save_graph("code-review-agent", definition)
    
    print("Loaded default workflow: 'code-review-agent'")
    yield
    print("Shutting down...")

app = FastAPI(title="AI Agent Workflow Engine", lifespan=lifespan)

# --- Helpers ---

async def execute_workflow_task(run_id: str, graph: WorkflowEngine, initial_state: Dict[str, Any]):
    """Background task to run the workflow."""
    try:
        # Update status to running
        await db.update_run(run_id, "running", initial_state, [])
        
        result = await graph.run(initial_state)
        
        # Update status to completed
        await db.update_run(
            run_id, 
            "completed", 
            result["final_state"], 
            result["history"]
        )
    except Exception as e:
        # Update status to failed
        await db.update_run(
            run_id, 
            "failed", 
            initial_state, 
            [], 
            error=str(e)
        )

# --- Endpoints ---

@app.get("/")
def read_root():
    return {"message": "Welcome to the AI Agent Workflow Engine. Visit /docs for API docs."}

@app.post("/graph/create", response_model=CreateGraphResponse)
async def create_graph(definition: GraphDefinition):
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
    active_engines[graph_id] = engine
    
    # Save to DB
    await db.save_graph(graph_id, definition.dict())
    
    return {"graph_id": graph_id, "message": "Graph created successfully."}

@app.post("/graph/run", response_model=RunGraphResponse)
async def run_graph(request: RunGraphRequest, background_tasks: BackgroundTasks):
    """
    Run a graph by ID.
    """
    graph_id = request.graph_id
    
    # Try to get from memory
    graph = active_engines.get(graph_id)
    
    # If not in memory, try to load from DB and reconstruct (Not fully implemented for dynamic reconstruction in this demo)
    # For now, we assume if it's in DB, we might need to reconstruct it.
    # But since we store 'active_engines' in memory, and this is a simple demo, we rely on memory for execution.
    # In a real system, we'd reconstruct the Engine object from the DB definition here.
    
    if not graph:
        # Check DB
        graph_def = await db.get_graph(graph_id)
        if not graph_def:
            raise HTTPException(status_code=404, detail="Graph not found.")
        # Reconstruct (Simplified: only works if we have the logic to rebuild from JSON)
        # For this assignment, we'll assume if it's not in memory, we can't run it unless we rebuild it.
        # Let's try to rebuild it if we can.
        try:
            engine = WorkflowEngine()
            for node_name in graph_def["nodes"]:
                func = registry.get_tool(node_name)
                if func: engine.add_node(node_name, func)
            for edge in graph_def["edges"]:
                engine.add_edge(edge["from_node"], edge["to_node"])
            engine.set_entry_point(graph_def["entry_point"])
            active_engines[graph_id] = engine
            graph = engine
        except Exception:
             raise HTTPException(status_code=500, detail="Could not reconstruct graph from storage.")

    run_id = str(uuid.uuid4())
    
    # Create run in DB
    await db.create_run(run_id, graph_id, request.initial_state)
    
    # Run in background
    background_tasks.add_task(execute_workflow_task, run_id, graph, request.initial_state)
    
    return {
        "run_id": run_id,
        "status": "pending"
    }

@app.get("/graph/state/{run_id}", response_model=RunGraphResponse)
async def get_run_state(run_id: str):
    """
    Get the status and result of a workflow run.
    """
    run_data = await db.get_run(run_id)
    if not run_data:
        raise HTTPException(status_code=404, detail="Run ID not found.")
    
    return run_data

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
            run_data = await db.get_run(run_id)
            if not run_data:
                await websocket.send_json({"error": "Run ID not found"})
                break
            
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

