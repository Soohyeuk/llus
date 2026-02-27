from datetime import datetime, timezone   # dates & times
from pathlib import Path                  # file paths
from typing import Optional              # optional parameters

from fastapi import FastAPI, HTTPException, Query, Response, status
from fastapi.staticfiles import StaticFiles

from .database import get_connection, init_db

app = FastAPI(title="FastAPI Todo Starter (Solution)")


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ──────────────────────────────────────────────────────────
# HELPER – convert a database row to a dictionary
# ──────────────────────────────────────────────────────────
def _row_to_todo(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "completed": bool(row["completed"]),
        "due_date": row["due_date"],
    }


@app.get("/api/todos")
def read_todos():
    connection = get_connection()
    rows = connection.execute("SELECT * FROM todos ORDER BY id DESC").fetchall()
    return [_row_to_todo(row) for row in rows]


# ══════════════════════════════════════════════════════════
# DELETE /api/todos/completed  –  bulk-delete completed todos
# ══════════════════════════════════════════════════════════
@app.delete("/api/todos/completed")
def remove_completed_todos():
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM todos WHERE completed = 1")
        connection.commit()
    return {"deleted": cursor.rowcount}


# ══════════════════════════════════════════════════════════
# GET /api/todos/stats  –  summary counts
# ══════════════════════════════════════════════════════════
@app.get("/api/todos/stats")
def todo_stats():
    connection = get_connection()
    now = datetime.now(timezone.utc).isoformat()

    total = connection.execute("SELECT COUNT(*) FROM todos").fetchone()[0]
    completed_count = connection.execute(
        "SELECT COUNT(*) FROM todos WHERE completed = 1"
    ).fetchone()[0]
    pending = connection.execute(
        "SELECT COUNT(*) FROM todos WHERE completed = 0"
    ).fetchone()[0]
    overdue = connection.execute(
        """
        SELECT COUNT(*) FROM todos
        WHERE due_date IS NOT NULL
          AND due_date < ?
          AND completed = 0
        """,
        (now,),
    ).fetchone()[0]

    return {
        "total": total,
        "completed": completed_count,
        "pending": pending,
        "overdue": overdue,
    }


# ══════════════════════════════════════════════════════════
# GET /api/todos/{todo_id}  –  get one todo
# ══════════════════════════════════════════════════════════
@app.get("/api/todos/{todo_id}")
def read_todo(todo_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM todos WHERE id = ?", (todo_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Todo not found")

    return _row_to_todo(row)


# ══════════════════════════════════════════════════════════
# POST /api/todos  –  create a new todo
# ══════════════════════════════════════════════════════════
@app.post("/api/todos", status_code=status.HTTP_201_CREATED)
def add_todo(payload: dict):
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    due_date = payload.get("due_date")

    if not title:
        raise HTTPException(status_code=400, detail="title is required")

    if due_date is not None:
        due_date = str(due_date).strip()
        try:
            datetime.fromisoformat(due_date)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="due_date must be a valid ISO 8601 datetime string"
            )

    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO todos (title, description, completed, due_date) VALUES (?, ?, 0, ?)",
            (title, description, due_date),
        )
        connection.commit()
        todo_id = cursor.lastrowid

        row = connection.execute(
            "SELECT * FROM todos WHERE id = ?", (todo_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Failed to create todo")

    return _row_to_todo(row)


# ══════════════════════════════════════════════════════════
# PUT /api/todos/{todo_id}  –  update a todo
# ══════════════════════════════════════════════════════════
@app.put("/api/todos/{todo_id}")
def edit_todo(todo_id, payload: dict):
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    completed = bool(payload.get("completed", False))
    due_date = payload.get("due_date")

    if not title:
        raise HTTPException(status_code=400, detail="title is required")

    if due_date is not None:
        due_date = str(due_date).strip()
        try:
            datetime.fromisoformat(due_date)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="due_date must be a valid ISO 8601 datetime string"
            )

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE todos
            SET title = ?, description = ?, completed = ?, due_date = ?
            WHERE id = ?
            """,
            (title, description, int(completed), due_date, todo_id),
        )
        connection.commit()

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Todo not found")

        row = connection.execute(
            "SELECT * FROM todos WHERE id = ?", (todo_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Todo not found")

    return _row_to_todo(row)


# ══════════════════════════════════════════════════════════
# DELETE /api/todos/{todo_id}  –  delete one todo
# ══════════════════════════════════════════════════════════
@app.delete("/api/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_todo(todo_id):
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        connection.commit()

    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Todo not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ──────────────────────────────────────────────────────────
# Serve the frontend (HTML/CSS/JS)
# ──────────────────────────────────────────────────────────
frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
