from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHAT_DATABASE_PATH = PROJECT_ROOT / "chat_history.db"
DEFAULT_MAX_MESSAGES = 100


def get_chat_database_path() -> Path:
    configured = os.getenv("CHAT_HISTORY_DB_PATH", "").strip()
    path = Path(configured).expanduser() if configured else DEFAULT_CHAT_DATABASE_PATH
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


def _connect(database_path: Path | None = None) -> sqlite3.Connection:
    path = (database_path or get_chat_database_path()).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            role TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_chat_messages_patient "
        "ON chat_messages(patient_id, id)"
    )
    return connection


def load_patient_chat(
    patient_id: str,
    *,
    limit: int = DEFAULT_MAX_MESSAGES,
    database_path: Path | None = None,
) -> list[dict[str, Any]]:
    bounded_limit = max(1, min(int(limit), DEFAULT_MAX_MESSAGES))
    with _connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT payload
            FROM chat_messages
            WHERE patient_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (str(patient_id), bounded_limit),
        ).fetchall()

    messages: list[dict[str, Any]] = []
    for (payload,) in reversed(rows):
        try:
            message = json.loads(payload)
        except (TypeError, json.JSONDecodeError):
            continue
        if isinstance(message, dict) and message.get("role") in {"user", "assistant"}:
            messages.append(message)
    return messages


def append_chat_message(
    patient_id: str,
    message: dict[str, Any],
    *,
    database_path: Path | None = None,
    max_messages: int = DEFAULT_MAX_MESSAGES,
) -> None:
    role = str(message.get("role") or "").strip()
    content = message.get("content")
    if role not in {"user", "assistant"} or not isinstance(content, str):
        raise ValueError("聊天消息必须包含有效的 role 和 content")

    payload = json.dumps(message, ensure_ascii=False, default=str)
    bounded_max = max(2, min(int(max_messages), DEFAULT_MAX_MESSAGES))
    with _connect(database_path) as connection:
        connection.execute(
            "INSERT INTO chat_messages(patient_id, role, payload) VALUES (?, ?, ?)",
            (str(patient_id), role, payload),
        )
        connection.execute(
            """
            DELETE FROM chat_messages
            WHERE patient_id = ?
              AND id NOT IN (
                  SELECT id
                  FROM chat_messages
                  WHERE patient_id = ?
                  ORDER BY id DESC
                  LIMIT ?
              )
            """,
            (str(patient_id), str(patient_id), bounded_max),
        )


def clear_patient_chat(
    patient_id: str,
    *,
    database_path: Path | None = None,
) -> None:
    with _connect(database_path) as connection:
        connection.execute(
            "DELETE FROM chat_messages WHERE patient_id = ?",
            (str(patient_id),),
        )
