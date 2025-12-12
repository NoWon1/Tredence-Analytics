import requests
import time
import json
import sys
import subprocess
import os

BASE_URL = "http://127.0.0.1:8000"

def print_header(title):
    print(f"\n{'='*50}")
    print(f" {title}")
    print(f"{'='*50}")

def wait_for_server():
    print("Waiting for server to start...")
    for _ in range(10):
        try:
            requests.get(BASE_URL)
            print("Server is up!")
            return True
        except requests.exceptions.ConnectionError:
            time.sleep(1)
    return False

def demo_list_tools():
    print_header("1. Listing Available Tools")
    res = requests.get(f"{BASE_URL}/tools")
    print(json.dumps(res.json(), indent=2))

def demo_run_workflow():
    print_header("2. Running Code Review Workflow")
    payload = {
        "graph_id": "code-review-agent",
        "initial_state": {
            "code": "def foo():\n    print('debug')\n    if True: pass",
            "threshold": 90
        }
    }
    print("Request Payload:")
    print(json.dumps(payload, indent=2))
    
    res = requests.post(f"{BASE_URL}/graph/run", json=payload)
    if res.status_code != 200:
        print("Error:", res.text)
        return
        
    run_data = res.json()
    run_id = run_data["run_id"]
    print(f"\nWorkflow started with Run ID: {run_id}")
    
    print("\nPolling for completion...")
    while True:
        res = requests.get(f"{BASE_URL}/graph/state/{run_id}")
        state = res.json()
        status = state["status"]
        print(f"Status: {status}")
        
        if status in ["completed", "failed"]:
            print("\nFinal Result:")
            print(json.dumps(state, indent=2))
            break
        time.sleep(1)

def main():
    # Start server in background
    print("Starting FastAPI server...")
    server_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    try:
        if wait_for_server():
            demo_list_tools()
            demo_run_workflow()
        else:
            print("Failed to start server.")
    finally:
        print("\nStopping server...")
        server_process.terminate()
        server_process.wait()

if __name__ == "__main__":
    main()
