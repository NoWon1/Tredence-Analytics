import aiosqlite
import json
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

DB_PATH = "workflow.db"

class DatabaseManager:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    async def init_db(self):
        """Initialize the database schema."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS graphs (
                    id TEXT PRIMARY KEY,
                    definition JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    graph_id TEXT,
                    status TEXT,
                    state JSON,
                    history JSON,
                    error TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(graph_id) REFERENCES graphs(id)
                )
            """)
            await db.commit()
            logger.info("Database initialized.")

    async def save_graph(self, graph_id: str, definition: Dict[str, Any]):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO graphs (id, definition) VALUES (?, ?)",
                (graph_id, json.dumps(definition))
            )
            await db.commit()

    async def get_graph(self, graph_id: str) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("SELECT definition FROM graphs WHERE id = ?", (graph_id,)) as cursor:
                row = await cursor.fetchone()
                if row:
                    return json.loads(row[0])
        return None

    async def create_run(self, run_id: str, graph_id: str, initial_state: Dict[str, Any]):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO runs (id, graph_id, status, state, history) VALUES (?, ?, ?, ?, ?)",
                (run_id, graph_id, "pending", json.dumps(initial_state), json.dumps([]))
            )
            await db.commit()

    async def update_run(self, run_id: str, status: str, state: Dict[str, Any], history: list, error: str = None):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE runs SET status = ?, state = ?, history = ?, error = ? WHERE id = ?",
                (status, json.dumps(state), json.dumps(history), error, run_id)
            )
            await db.commit()

    async def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id, graph_id, status, state, history, error FROM runs WHERE id = ?", 
                (run_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return {
                        "run_id": row[0],
                        "graph_id": row[1],
                        "status": row[2],
                        "final_state": json.loads(row[3]) if row[3] else {},
                        "history": json.loads(row[4]) if row[4] else [],
                        "error": row[5]
                    }
        return None

db = DatabaseManager()
