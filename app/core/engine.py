import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional, Union

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Type definitions
WorkflowState = Dict[str, Any]
NodeFunction = Callable[[WorkflowState], WorkflowState]
AsyncNodeFunction = Callable[[WorkflowState], Any] # Can be awaitable

class WorkflowEngine:
    def __init__(self):
        self.nodes: Dict[str, NodeFunction] = {}
        self.edges: Dict[str, str] = {}  # simple edges: from -> to
        self.conditional_edges: Dict[str, Callable[[WorkflowState], str]] = {}
        self.start_node: Optional[str] = None

    def add_node(self, name: str, func: NodeFunction):
        """Register a node with a name and a function."""
        self.nodes[name] = func

    def set_entry_point(self, node_name: str):
        """Set the starting node of the workflow."""
        if node_name not in self.nodes:
            raise ValueError(f"Node {node_name} not found.")
        self.start_node = node_name

    def add_edge(self, from_node: str, to_node: str):
        """Add a direct edge between two nodes."""
        if from_node not in self.nodes or to_node not in self.nodes:
            raise ValueError("Both nodes must exist.")
        self.edges[from_node] = to_node

    def add_conditional_edge(self, from_node: str, router: Callable[[WorkflowState], str]):
        """
        Add a conditional edge.
        The router function takes the state and returns the name of the next node.
        """
        if from_node not in self.nodes:
            raise ValueError(f"Node {from_node} not found.")
        self.conditional_edges[from_node] = router

    async def run(self, initial_state: WorkflowState, max_steps: int = 50) -> Dict[str, Any]:
        """
        Execute the workflow.
        Returns the final state and execution history.
        """
        if not self.start_node:
            raise ValueError("Entry point not set.")

        current_node_name = self.start_node
        state = initial_state.copy()
        steps = 0
        history = []

        logger.info(f"Starting workflow at {current_node_name}")

        while current_node_name and steps < max_steps:
            steps += 1
            history.append(f"Step {steps}: Executing {current_node_name}")
            
            # Execute Node
            node_func = self.nodes[current_node_name]
            
            try:
                # Handle both sync and async functions
                if asyncio.iscoroutinefunction(node_func):
                    result = await node_func(state)
                else:
                    result = node_func(state)
                
                # Update state (assuming nodes return a dict to merge or modify state in place)
                # If the node returns a dict, we merge it. If it returns None, we assume in-place mod.
                if isinstance(result, dict):
                    state.update(result)
                
            except Exception as e:
                logger.error(f"Error in node {current_node_name}: {e}")
                history.append(f"Error: {str(e)}")
                raise e

            # Determine next node
            next_node = None
            
            # 1. Check conditional edges first
            if current_node_name in self.conditional_edges:
                router = self.conditional_edges[current_node_name]
                try:
                    next_node = router(state)
                except Exception as e:
                    logger.error(f"Routing error at {current_node_name}: {e}")
                    raise e
            
            # 2. Fallback to direct edges
            elif current_node_name in self.edges:
                next_node = self.edges[current_node_name]
            
            # 3. If no edge, we stop (End of workflow)
            else:
                logger.info("End of workflow reached.")
                break

            current_node_name = next_node
        
        if steps >= max_steps:
            history.append("Max steps reached. Terminating.")
            logger.warning("Max steps reached.")

        return {
            "final_state": state,
            "history": history,
            "steps_executed": steps
        }
