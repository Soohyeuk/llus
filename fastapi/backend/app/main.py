from pathlib import Path

from fastapi import FastAPI, status
from fastapi.staticfiles import StaticFiles

from .database import init_db

app = FastAPI(title="FastAPI Todo Starter")


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/todos")
def read_todos():
    # TODO(learner): Implement list todos using SQLite queries in this file.
    pass


@app.get("/api/todos/{todo_id}")
def read_todo(todo_id):
    # TODO(learner): Implement get one todo by id.
    pass


@app.post("/api/todos", status_code=status.HTTP_201_CREATED)
def add_todo(payload: dict):
    # TODO(learner): Implement create todo from payload dict.
    pass


@app.put("/api/todos/{todo_id}")
def edit_todo(todo_id, payload: dict):
    # TODO(learner): Implement update todo by id using payload dict.
    pass


@app.delete("/api/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_todo(todo_id):
    # TODO(learner): Implement delete todo by id.
    pass


frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
