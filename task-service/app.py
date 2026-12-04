import os
import shutil

import httpx
import psycopg2
import psycopg2.extras
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

DB = dict(
    host=os.getenv("DB_HOST", "db"),
    dbname=os.getenv("DB_NAME", "tasks_db"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "postgres"),
)
USERS_URL = os.getenv("USERS_URL", "http://user-service:8000")
NOTIFY_URL = os.getenv("NOTIFY_URL", "http://notification-service:8000")
FILES_DIR = os.getenv("FILES_DIR", "/data/files")

VALID_STATUSES = ["new", "in_progress", "on_review", "done"]
NEXT_STATUS = {"new": "in_progress", "in_progress": "on_review", "on_review": "done"}

app = FastAPI(title="task-service", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

os.makedirs(FILES_DIR, exist_ok=True)


def get_conn():
    return psycopg2.connect(**DB)


def notify(user_id: int, text: str) -> None:
    """Best-effort уведомление: падение соседнего сервиса не ломает основной сценарий."""
    try:
        httpx.post(f"{NOTIFY_URL}/notifications",
                   json={"user_id": user_id, "text": text}, timeout=2)
    except Exception:
        pass


class ProjectIn(BaseModel):
    name: str
    description: str = ""
    owner_id: int | None = None


class TaskIn(BaseModel):
    project_id: int
    title: str
    description: str = ""
    deadline: str | None = None  # формат YYYY-MM-DD
    assignee_id: int | None = None


class StatusIn(BaseModel):
    new_status: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "task-service"}


@app.get("/projects")
def list_projects():
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM projects ORDER BY id")
        return cur.fetchall()


@app.post("/projects", status_code=201)
def create_project(data: ProjectIn):
    with get_conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO projects (name, description, owner_id) VALUES (%s,%s,%s) RETURNING id",
            (data.name, data.description, data.owner_id),
        )
        new_id = cur.fetchone()[0]
    return {"id": new_id, "name": data.name, "description": data.description,
            "owner_id": data.owner_id}


@app.get("/tasks")
def list_tasks(project_id: int | None = None):
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        if project_id is None:
            cur.execute("SELECT * FROM tasks ORDER BY id")
        else:
            cur.execute("SELECT * FROM tasks WHERE project_id=%s ORDER BY id", (project_id,))
        tasks = cur.fetchall()
        for t in tasks:
            cur.execute(
                "SELECT id, filename, uploaded_at FROM attachments WHERE task_id=%s",
                (t["id"],),
            )
            t["attachments"] = cur.fetchall()
    return tasks


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM tasks WHERE id=%s", (task_id,))
        task = cur.fetchone()
        if not task:
            raise HTTPException(404, "task not found")
        cur.execute(
            "SELECT id, filename, uploaded_at FROM attachments WHERE task_id=%s",
            (task_id,),
        )
        task["attachments"] = cur.fetchall()
    return task


@app.post("/tasks", status_code=201)
def create_task(data: TaskIn):
    with get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM projects WHERE id=%s", (data.project_id,))
        if not cur.fetchone():
            raise HTTPException(404, "project not found")
        if data.assignee_id is not None:
            # Синхронное обращение к user-service: проверяем, что исполнитель существует
            try:
                r = httpx.get(f"{USERS_URL}/users/{data.assignee_id}", timeout=3)
                if r.status_code == 404:
                    raise HTTPException(404, "assignee not found")
                r.raise_for_status()
            except httpx.HTTPError:
                raise HTTPException(503, "user-service unavailable")
        cur.execute(
            "INSERT INTO tasks (project_id, title, description, deadline, assignee_id)"
            " VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (data.project_id, data.title, data.description, data.deadline, data.assignee_id),
        )
        new_id = cur.fetchone()[0]
    if data.assignee_id is not None:
        notify(data.assignee_id, f"Вам назначена задача «{data.title}» (id={new_id})")
    return {"id": new_id, **data.model_dump(), "status": "new"}


@app.patch("/tasks/{task_id}/status")
def change_status(task_id: int, data: StatusIn):
    if data.new_status not in VALID_STATUSES:
        raise HTTPException(400, f"status must be one of {VALID_STATUSES}")
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("UPDATE tasks SET status=%s WHERE id=%s RETURNING *",
                    (data.new_status, task_id))
        task = cur.fetchone()
        if not task:
            raise HTTPException(404, "task not found")
        owner_id = None
        if data.new_status == "on_review":
            cur.execute("SELECT owner_id FROM projects WHERE id=%s", (task["project_id"],))
            row = cur.fetchone()
            owner_id = row["owner_id"] if row else None
    if data.new_status == "on_review" and owner_id:
        notify(owner_id, f"Задача «{task['title']}» ожидает проверки (id={task_id})")
    if data.new_status == "done" and task["assignee_id"]:
        notify(task["assignee_id"], f"Задача «{task['title']}» принята (id={task_id})")
    return task


@app.post("/tasks/{task_id}/attachment", status_code=201)
def upload_attachment(task_id: int, file: UploadFile = File(...), uploaded_by: int = 1):
    with get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM tasks WHERE id=%s", (task_id,))
        if not cur.fetchone():
            raise HTTPException(404, "task not found")
    task_dir = os.path.join(FILES_DIR, f"task{task_id}")
    os.makedirs(task_dir, exist_ok=True)
    safe_name = os.path.basename(file.filename)
    path = os.path.join(task_dir, safe_name)
    with open(path, "wb") as out:
        shutil.copyfileobj(file.file, out)
    with get_conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO attachments (task_id, filename, uploaded_by) VALUES (%s,%s,%s) RETURNING id",
            (task_id, safe_name, uploaded_by),
        )
        att_id = cur.fetchone()[0]
    return {"id": att_id, "task_id": task_id, "filename": safe_name}


@app.get("/tasks/{task_id}/attachments/{attachment_id}")
def download_attachment(task_id: int, attachment_id: int):
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM attachments WHERE id=%s AND task_id=%s",
                    (attachment_id, task_id))
        att = cur.fetchone()
    if not att:
        raise HTTPException(404, "attachment not found")
    path = os.path.join(FILES_DIR, f"task{task_id}", att["filename"])
    if not os.path.exists(path):
        raise HTTPException(404, "file missing on disk")
    return FileResponse(path, filename=att["filename"])
