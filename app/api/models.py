from typing import Dict, List, Any, Optional
from pydantic import BaseModel

class EdgeDefinition(BaseModel):
    from_node: str
    to_node: str

class GraphDefinition(BaseModel):
    nodes: List[str] # List of function names (must be registered)
    edges: List[EdgeDefinition]
    entry_point: str

class CreateGraphResponse(BaseModel):
    graph_id: str
    message: str

class RunGraphRequest(BaseModel):
    graph_id: str
    initial_state: Dict[str, Any]

class RunGraphResponse(BaseModel):
    run_id: str
    status: str
    final_state: Optional[Dict[str, Any]] = None
    history: Optional[List[str]] = None
    error: Optional[str] = None
