import os

import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB = dict(
    host=os.getenv("DB_HOST", "db"),
    dbname=os.getenv("DB_NAME", "users_db"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "postgres"),
)

app = FastAPI(title="user-service", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


def get_conn():
    return psycopg2.connect(**DB)


class UserIn(BaseModel):
    name: str
    role: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "user-service"}


@app.get("/users")
def list_users():
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT id, name, role FROM users ORDER BY id")
        return cur.fetchall()


@app.get("/users/{user_id}")
def get_user(user_id: int):
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT id, name, role FROM users WHERE id=%s", (user_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(404, "user not found")
    return row


@app.post("/users", status_code=201)
def create_user(data: UserIn):
    if data.role not in ("manager", "developer"):
        raise HTTPException(400, "role must be manager or developer")
    with get_conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO users (name, role) VALUES (%s,%s) RETURNING id",
            (data.name, data.role),
        )
        new_id = cur.fetchone()[0]
    return {"id": new_id, "name": data.name, "role": data.role}
