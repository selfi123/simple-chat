import os
import sqlite3
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request

import google.generativeai as genai


DB_PATH = os.path.join(os.path.dirname(__file__), "chat.db")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def load_messages(limit: int = 200):
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, role, content, created_at
            FROM messages
            ORDER BY id ASC
            LIMIT ?;
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_message(role: str, content: str):
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO messages (role, content, created_at) VALUES (?, ?, ?);",
            (role, content, utc_now_iso()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def gemini_reply(history, user_text: str) -> str:
    api_key ="AIzaSyAEwzwBQ3LsDjNGYW7gdZcolDS2riqZNUA"
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(GEMINI_MODEL)

    # Convert our DB history into Gemini chat history format
    chat_history = []
    for msg in history:
        if msg["role"] == "user":
            chat_history.append({"role": "user", "parts": [msg["content"]]})
        else:
            chat_history.append({"role": "model", "parts": [msg["content"]]})

    chat = model.start_chat(history=chat_history)
    resp = chat.send_message(user_text)
    return (resp.text or "").strip()


app = Flask(__name__)


@app.get("/")
def index():
    init_db()
    messages = load_messages()
    return render_template("index.html", messages=messages)


@app.get("/api/messages")
def api_messages():
    init_db()
    limit = int(request.args.get("limit", "200"))
    return jsonify({"messages": load_messages(limit=limit)})


@app.post("/api/message")
def api_message():
    init_db()
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    if not text:
        return jsonify({"error": "Empty message"}), 400

    user_id = save_message("user", text)
    history = load_messages(limit=200)

    try:
        reply = gemini_reply(history=history, user_text=text)
    except Exception as e:
        reply = f"Gemini error: {e}"

    assistant_id = save_message("assistant", reply or "(no response)")

    return jsonify(
        {
            "user": {"id": user_id, "role": "user", "content": text},
            "assistant": {"id": assistant_id, "role": "assistant", "content": reply},
        }
    )


@app.post("/api/clear")
def api_clear():
    init_db()
    conn = get_db()
    try:
        conn.execute("DELETE FROM messages;")
        conn.commit()
    finally:
        conn.close()
    return jsonify({"ok": True})


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)

