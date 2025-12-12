# AI Agent Workflow Engine

A lightweight, pure-Python workflow engine designed for building AI agents and backend pipelines. This project demonstrates a graph-based execution model where nodes (functions) modify a shared state, supporting branching, looping, and tool integration.

Built with **FastAPI** and **Python 3.10+**.

## Features

- **Graph-Based Execution**: Define workflows as nodes (steps) and edges (transitions).
- **Shared State**: State flows through the graph, modified by each node.
- **Conditional Branching**: Dynamic routing based on state values.
- **Looping**: Support for iterative refinement loops (e.g., "improve until quality met").
- **Tool Registry**: Decoupled tool registration system.
- **Async Support**: Built on `asyncio` for non-blocking execution.
- **REST API**: Create and run workflows via HTTP endpoints.

## Project Structure

```
app/
├── api/            # FastAPI routes and Pydantic models
├── core/           # Core engine logic (Graph, Node, WorkflowEngine)
├── workflows/      # Example workflow implementations
└── main.py         # Application entry point
tests/              # Unit and integration tests
```

## Setup & Running

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Server**:
   ```bash
   uvicorn app.main:app --reload
   ```

3. **Run Tests**:
   ```bash
   python tests/test_workflow.py
   ```

## Usage

### 1. Run the Sample "Code Review Agent"

The system comes with a pre-loaded Code Review workflow that:
1. Extracts code.
2. Checks complexity.
3. Detects issues (linting).
4. Suggests improvements.
5. Loops until the quality score meets the threshold.

**Endpoint**: `POST /graph/run`

**Payload**:
```json
{
  "graph_id": "code-review-agent",
  "initial_state": {
    "code": "def foo():\n    print('hello')",
    "threshold": 80
  }
}
```

### 2. Create a Custom Graph

You can compose a new graph using registered tools.

**Endpoint**: `POST /graph/create`

**Payload**:
```json
{
  "nodes": ["extract_functions", "check_complexity"],
  "edges": [
    {"from_node": "extract_functions", "to_node": "check_complexity"}
  ],
  "entry_point": "extract_functions"
}
```

## Design Decisions

- **Clean Architecture**: Separation of concerns between the Engine (logic), Registry (tools), and API (interface).
- **In-Memory Storage**: For simplicity, graphs and run states are stored in memory. In a production system, this would be replaced by Redis or Postgres.
- **Explicit State**: Nodes explicitly return state updates, which are merged into the shared state. This makes data flow predictable.

## Future Improvements

- **Persistence**: Add SQLite/Postgres support for persisting graph definitions and execution history.
- **Distributed Execution**: Use Celery or temporal.io for executing nodes on distributed workers.
- **Visualizer**: A frontend to visualize the graph topology and execution path.
- **Sandboxing**: Run code execution nodes in isolated environments (Docker/WASM).

## Author
Submitted for AI Engineering Intern Role.
