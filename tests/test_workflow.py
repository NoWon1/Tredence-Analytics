import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.core.engine import WorkflowEngine
from app.workflows.code_review import create_code_review_workflow

async def test_linear_graph():
    print("\n--- Testing Linear Graph ---")
    engine = WorkflowEngine()
    
    def step1(state):
        print("Step 1")
        return {"val": state.get("val", 0) + 1}
    
    def step2(state):
        print("Step 2")
        return {"val": state.get("val", 0) * 2}
    
    engine.add_node("step1", step1)
    engine.add_node("step2", step2)
    engine.set_entry_point("step1")
    engine.add_edge("step1", "step2")
    
    result = await engine.run({"val": 1})
    print("Result:", result)
    assert result["final_state"]["val"] == 4
    print("Linear Graph Test Passed!")

async def test_code_review_workflow():
    print("\n--- Testing Code Review Workflow ---")
    engine = create_code_review_workflow()
    
    initial_state = {
        "code": "def foo():\n    print('hello')\n    if True: pass",
        "threshold": 90
    }
    
    result = await engine.run(initial_state, max_steps=50)
    
    print("Final State:", result["final_state"])
    print("History:", result["history"])
    
    # Check if quality score improved
    assert result["final_state"]["quality_score"] >= 90
    # Check if code was modified (print replaced)
    assert "logger.info" in result["final_state"]["code"]
    print("Code Review Workflow Test Passed!")

if __name__ == "__main__":
    asyncio.run(test_linear_graph())
    asyncio.run(test_code_review_workflow())
