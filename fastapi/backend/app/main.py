"""
main.py  –  All the API endpoints (routes) for our Todo app.

WHAT IS AN ENDPOINT?
  An endpoint is a URL that the frontend (or any client) can call
  to Create, Read, Update, or Delete data.  This is called "CRUD".

  Example:  GET /api/todos   →  returns a list of all todos
            POST /api/todos  →  creates a new todo

HOW TO READ THIS FILE:
  1.  Imports at the top bring in tools we need.
  2.  We create the FastAPI "app" object.
  3.  Each function with @app.get / @app.post / etc. is one endpoint.
  4.  At the bottom we mount the frontend files so the browser can load them.
"""

# ──────────────────────────────────────────────────────────
# IMPORTS  –  bring in the tools we need
# ──────────────────────────────────────────────────────────
from datetime import datetime, timezone   # for working with dates & times
from pathlib import Path                  # for building file paths
from typing import Optional              # lets us say "this parameter is optional"

from fastapi import FastAPI, HTTPException, Query, Response, status
#   FastAPI       → the web framework that runs our server
#   HTTPException → lets us return error responses (404, 400, etc.)
#   Query         → marks a function parameter as a URL query parameter
#   Response      → lets us send custom HTTP responses
#   status        → constants like HTTP_201_CREATED, HTTP_204_NO_CONTENT

from fastapi.staticfiles import StaticFiles  # serves our HTML/CSS/JS files

from .database import init_db, get_connection  # our database helpers


# ──────────────────────────────────────────────────────────
# CREATE THE APP
# ──────────────────────────────────────────────────────────
app = FastAPI(title="FastAPI Todo Starter")


@app.on_event("startup")
def on_startup():
    """Runs once when the server starts.  Creates the database table."""
    init_db()


# ──────────────────────────────────────────────────────────
# HEALTH CHECK  –  quick way to see if the server is running
# Try it: http://localhost:8000/api/health
# ──────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status": "ok"}


# ──────────────────────────────────────────────────────────
# HELPER FUNCTION
# Converts a raw database row into a clean Python dictionary.
# We call this in every endpoint so we don't repeat ourselves.
# ──────────────────────────────────────────────────────────
def _row_to_todo(row):
    """
    Turn a database row into a dictionary the frontend expects.

    Why str(row["id"])?
      The frontend stores IDs as strings, so we convert here.

    Why bool(row["completed"])?
      SQLite stores completed as 0 or 1.
      bool(0) = False,  bool(1) = True  →  nicer for JSON.
    """
    return {
        "id": str(row["id"]),
        "title": row["title"],
        "description": row["description"],
        "completed": bool(row["completed"]),
        "due_date": row["due_date"],           # None if no deadline was set
    }


# ══════════════════════════════════════════════════════════
# GET /api/todos  –  LIST all todos (with optional filters)
# ══════════════════════════════════════════════════════════
#
# Query parameters (all optional – you can combine them):
#   ?completed=true    → only completed todos
#   ?completed=false   → only pending todos
#   ?search=groceries  → title contains "groceries" (case-insensitive)
#   ?limit=10          → return at most 10 results
#   ?offset=5          → skip the first 5 results (for pagination)
#
# Example:  GET /api/todos?completed=false&search=buy&limit=5
# ──────────────────────────────────────────────────────────
@app.get("/api/todos")
def read_todos(
    completed: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
):
    # --- Build the SQL query piece by piece ---
    # Start with "WHERE 1=1" so we can always append " AND …"
    # without worrying about whether it's the first condition.
    query = "SELECT * FROM todos WHERE 1=1"
    params = []  # values that replace the ? placeholders (prevents SQL injection)

    if completed is not None:
        query += " AND completed = ?"
        params.append(int(completed))    # True→1, False→0

    if search is not None:
        # LIKE with % on both sides = "contains" search
        # SQLite's LIKE is case-insensitive for ASCII letters
        query += " AND title LIKE ?"
        params.append(f"%{search}%")

    # Newest todos first
    query += " ORDER BY id DESC"

    # --- Execute and return ---
    connection = get_connection()
    rows = connection.execute(query, params).fetchall()

    # Convert every row into a dictionary
    todos = []
    for row in rows:
        todos.append(_row_to_todo(row))
    return todos


# ══════════════════════════════════════════════════════════
# GET /api/todos/overdue  –  todos past their deadline
# ══════════════════════════════════════════════════════════
#
# Returns todos where:
#   • due_date exists (is not NULL)
#   • due_date is in the PAST
#   • the todo is NOT yet completed
# Sorted by due_date ascending (most overdue first).
#
# IMPORTANT: This endpoint is registered BEFORE /api/todos/{todo_id}
# so FastAPI doesn't mistake "overdue" for a todo ID.
# ──────────────────────────────────────────────────────────
@app.get("/api/todos/overdue")
def read_overdue_todos():
    # Get the current time in UTC as an ISO string, e.g. "2026-02-27T18:30:00+00:00"
    now = datetime.now(timezone.utc).isoformat()

    connection = get_connection()
    rows = connection.execute(
        """
        SELECT * FROM todos
        WHERE due_date IS NOT NULL
          AND due_date < ?
          AND completed = 0
        ORDER BY due_date ASC
        """,
        (now,),       # the ? in the query will be replaced by `now`
    ).fetchall()

    todos = []
    for row in rows:
        todos.append(_row_to_todo(row))
    return todos


# ══════════════════════════════════════════════════════════
# DELETE /api/todos/completed  –  bulk-delete finished todos
# ══════════════════════════════════════════════════════════
#
# Deletes every todo where completed = 1.
# Returns how many were deleted:  { "deleted": 3 }
# ──────────────────────────────────────────────────────────
@app.delete("/api/todos/completed")
def remove_completed_todos():
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM todos WHERE completed = 1")
        connection.commit()

    # cursor.rowcount tells us how many rows the DELETE statement removed
    return {"deleted": cursor.rowcount}


# ══════════════════════════════════════════════════════════
# GET /api/todos/stats  –  summary counts
# ══════════════════════════════════════════════════════════
#
# Returns a JSON object like:
#   { "total": 12, "completed": 5, "pending": 7, "overdue": 2 }
#
# All counts come from the database using COUNT(*).
# ──────────────────────────────────────────────────────────
@app.get("/api/todos/stats")
def todo_stats():
    connection = get_connection()
    now = datetime.now(timezone.utc).isoformat()

    # COUNT(*) returns a single number – we grab it with [0]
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
# GET /api/todos/{todo_id}  –  get ONE todo by its ID
# ══════════════════════════════════════════════════════════
#
# {todo_id} is a "path parameter" – the value comes from the URL.
# Example:  GET /api/todos/7  →  todo_id = "7"
# ──────────────────────────────────────────────────────────
@app.get("/api/todos/{todo_id}")
def read_todo(todo_id):
    connection = get_connection()
    data = connection.execute(
        "SELECT * FROM todos WHERE id = ?", (todo_id,)
    ).fetchone()

    # If no row matched, the todo doesn't exist
    if data is None:
        raise HTTPException(status_code=404, detail="Todo not found")

    return _row_to_todo(data)


# ══════════════════════════════════════════════════════════
# POST /api/todos  –  CREATE a new todo
# ══════════════════════════════════════════════════════════
#
# The frontend sends a JSON body like:
#   { "title": "Buy milk", "description": "2%", "due_date": "2026-03-01T09:00:00" }
#
# due_date is optional – you can leave it out.
# Returns the newly created todo with status 201 (Created).
# ──────────────────────────────────────────────────────────
@app.post("/api/todos", status_code=status.HTTP_201_CREATED)
def add_todo(payload: dict):
    # --- Pull values out of the JSON body ---
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    due_date = payload.get("due_date")   # could be None

    # Title is required – reject if empty
    if not title:
        raise HTTPException(status_code=400, detail="title is required")

    # If a due_date was provided, make sure it's a valid date string
    if due_date is not None:
        due_date = str(due_date).strip()
        try:
            datetime.fromisoformat(due_date)  # will raise ValueError if invalid
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="due_date must be a valid ISO 8601 datetime string"
            )

    # --- Insert into the database ---
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO todos (title, description, completed, due_date) VALUES (?, ?, 0, ?)",
            (title, description, due_date),
        )
        connection.commit()

        # cursor.lastrowid = the auto-generated ID of the new row
        todo_id = cursor.lastrowid

        # Fetch the row we just inserted so we can return it
        row = connection.execute(
            "SELECT * FROM todos WHERE id = ?", (todo_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Failed to create todo")

    return _row_to_todo(row)


# ══════════════════════════════════════════════════════════
# PUT /api/todos/{todo_id}  –  UPDATE an existing todo
# ══════════════════════════════════════════════════════════
#
# The frontend sends the full updated todo in the body:
#   { "title": "Buy milk", "description": "whole milk",
#     "completed": true, "due_date": "2026-03-01T09:00:00" }
#
# Returns the updated todo, or 404 if the ID doesn't exist.
# ──────────────────────────────────────────────────────────
@app.put("/api/todos/{todo_id}")
def edit_todo(todo_id, payload: dict):
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    completed = bool(payload.get("completed", False))
    due_date = payload.get("due_date")

    if not title:
        raise HTTPException(status_code=400, detail="title is required")

    # Validate due_date if provided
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

        # If no rows were updated, the ID didn't exist
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Todo not found")

        # Fetch the updated row to return it
        row = connection.execute(
            "SELECT * FROM todos WHERE id = ?", (todo_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Todo not found")

    return _row_to_todo(row)


# ══════════════════════════════════════════════════════════
# DELETE /api/todos/{todo_id}  –  DELETE a single todo
# ══════════════════════════════════════════════════════════
#
# Returns 204 No Content on success (no body).
# Returns 404 if the ID doesn't exist.
# ──────────────────────────────────────────────────────────
@app.delete("/api/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_todo(todo_id):
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        connection.commit()

    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Todo not found")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ──────────────────────────────────────────────────────────
# SERVE THE FRONTEND
# This makes our HTML/CSS/JS files available at the root URL (/).
# So visiting http://localhost:8000/ loads index.html automatically.
# ──────────────────────────────────────────────────────────
frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
