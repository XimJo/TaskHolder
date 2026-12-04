import os

import psycopg2
import psycopg2.extras
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DB = dict(
    host=os.getenv("DB_HOST", "db"),
    dbname=os.getenv("DB_NAME", "notifications_db"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "postgres"),
)

app = FastAPI(title="notification-service", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


def get_conn():
    return psycopg2.connect(**DB)


class NotificationIn(BaseModel):
    user_id: int
    text: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "notification-service"}


@app.get("/notifications")
def list_notifications(user_id: int | None = None):
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        if user_id is None:
            cur.execute("SELECT * FROM notifications ORDER BY id")
        else:
            cur.execute("SELECT * FROM notifications WHERE user_id=%s ORDER BY id", (user_id,))
        return cur.fetchall()


@app.get("/notifications/user/{user_id}")
def list_for_user(user_id: int):
    with get_conn() as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM notifications WHERE user_id=%s ORDER BY id", (user_id,))
        return cur.fetchall()


@app.post("/notifications", status_code=201)
def create_notification(data: NotificationIn):
    with get_conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO notifications (user_id, text) VALUES (%s,%s) RETURNING id",
            (data.user_id, data.text),
        )
        new_id = cur.fetchone()[0]
    return {"id": new_id, "user_id": data.user_id, "text": data.text}
