import random
from typing import List
from app.core.engine import WorkflowEngine
from app.core.registry import registry

# --- Tools (Mock implementations) ---

@registry.register("cyclomatic_complexity")
def calculate_complexity(code: str) -> int:
    """Mock complexity calculation."""
    # Simple heuristic: count 'if', 'for', 'while'
    return code.count("if ") + code.count("for ") + code.count("while ")

@registry.register("linter")
def basic_linter(code: str) -> List[str]:
    """Mock linter."""
    issues = []
    if "print(" in code:
        issues.append("Avoid using print() in production code.")
    if "except:" in code:
        issues.append("Avoid bare except clauses.")
    return issues

# --- Nodes ---

def extract_functions(state: dict) -> dict:
    """Simulate extracting functions from a file."""
    print("  [Node] Extracting functions...")
    code = state.get("code", "")
    # In a real scenario, we'd parse AST. Here we just pass through.
    return {"functions_found": 1} # Mock metadata

def check_complexity(state: dict) -> dict:
    """Check code complexity using a tool."""
    print("  [Node] Checking complexity...")
    code = state.get("code", "")
    tool = registry.get_tool("cyclomatic_complexity")
    score = tool(code)
    return {"complexity_score": score}

def detect_issues(state: dict) -> dict:
    """Run linter."""
    print("  [Node] Detecting issues...")
    code = state.get("code", "")
    tool = registry.get_tool("linter")
    issues = tool(code)
    return {"issues": issues, "issue_count": len(issues)}

def suggest_improvements(state: dict) -> dict:
    """Suggest improvements and 'refine' the code (mocking improvement)."""
    print("  [Node] Suggesting improvements...")
    issues = state.get("issues", [])
    code = state.get("code", "")
    
    # Simulate fixing the code to improve quality score
    if "print(" in code:
        code = code.replace("print(", "logger.info(")
    
    # Simulate reducing complexity randomly to eventually pass
    if state.get("complexity_score", 0) > 5:
        # Mock reduction
        pass 

    # Increment a quality score
    current_quality = state.get("quality_score", 0)
    new_quality = current_quality + 20 # Improve by 20 each loop
    
    return {"code": code, "quality_score": new_quality}

# --- Router ---

def quality_gate(state: dict) -> str:
    """Decide whether to finish or loop back."""
    score = state.get("quality_score", 0)
    threshold = state.get("threshold", 80)
    
    print(f"  [Router] Quality Score: {score}/{threshold}")
    
    if score >= threshold:
        return "end" # Special signal or just no edge
    else:
        return "suggest_improvements" # Loop back

# --- Workflow Construction ---

def create_code_review_workflow() -> WorkflowEngine:
    engine = WorkflowEngine()
    
    # Add Nodes
    engine.add_node("extract", extract_functions)
    engine.add_node("complexity", check_complexity)
    engine.add_node("issues", detect_issues)
    engine.add_node("suggest", suggest_improvements)
    
    # Set Entry Point
    engine.set_entry_point("extract")
    
    # Add Edges (Linear flow)
    engine.add_edge("extract", "complexity")
    engine.add_edge("complexity", "issues")
    engine.add_edge("issues", "suggest")
    
    # Add Conditional Edge (Loop)
    # From 'suggest', we check quality. If good -> End. If bad -> Loop back (or go to another node).
    # Wait, the prompt says: "Loop until quality_score >= threshold".
    # So 'suggest' should probably lead to a check.
    # Let's add a dedicated 'check_quality' node or just route from 'suggest'.
    # I'll route from 'suggest' back to 'complexity' to re-evaluate, or just check logic.
    # Let's route 'suggest' -> 'complexity' (to re-measure) or just end.
    
    # Actually, let's make it: suggest -> (router) -> end OR suggest (loop)
    # But usually you want to re-measure after suggestion.
    # So: suggest -> complexity -> issues -> (router)
    
    # Let's adjust the topology for a better loop:
    # Start -> Extract -> Complexity -> Issues -> Suggest -> (Router: is good?) -> End
    #                                            |
    #                                            No -> Complexity (Loop)
    
    # But 'suggest' modifies the code.
    
    engine.add_conditional_edge("suggest", quality_gate)
    
    # If quality_gate returns "end", the engine stops because "end" node doesn't exist (handled in engine logic).
    # If it returns "suggest_improvements", it loops to itself? That's infinite if no state change.
    # My 'suggest' node improves the score, so it will eventually terminate.
    # But wait, 'quality_gate' returns the NEXT node name.
    # If I want to loop, I should probably go back to 'complexity' to verify the fix?
    # For this simple assignment, I'll just loop back to 'suggest' to simulate "iterative refinement" 
    # or back to 'complexity' if I updated the code.
    # Let's loop back to 'complexity' to simulate a real re-check.
    
    # Redefine router for clarity
    def smart_router(state: dict) -> str:
        score = state.get("quality_score", 0)
        threshold = state.get("threshold", 80)
        if score >= threshold:
            return None # End
        else:
            return "complexity" # Loop back to re-check
            
    engine.add_conditional_edge("suggest", smart_router)

    return engine
