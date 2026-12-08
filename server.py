import json
import os
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "gtd.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")

CATEGORIES = ("A", "B", "C")
STEP = 1000.0

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN ('A', 'B', 'C')),
            position REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    db.commit()
    db.close()


def row_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "category": row["category"],
        "position": row["position"],
        "created_at": row["created_at"],
    }


def list_cards(db):
    rows = db.execute(
        "SELECT * FROM cards ORDER BY category, position, id"
    ).fetchall()
    return [row_to_dict(r) for r in rows]


def create_card(db, title, category):
    if category not in CATEGORIES:
        return None
    row = db.execute(
        "SELECT COALESCE(MAX(position), 0) AS m FROM cards WHERE category = ?",
        (category,),
    ).fetchone()
    cur = db.execute(
        "INSERT INTO cards (title, category, position) VALUES (?, ?, ?)",
        (title, category, row["m"] + STEP),
    )
    db.commit()
    return cur.lastrowid


def get_card(db, card_id):
    return db.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()


def update_title(db, card_id, title):
    db.execute("UPDATE cards SET title = ? WHERE id = ?", (title, card_id))
    db.commit()


def move_card(db, card_id, category, index):
    if category not in CATEGORIES:
        return False
    rows = db.execute(
        "SELECT id FROM cards WHERE category = ? AND id != ? ORDER BY position, id",
        (category, card_id),
    ).fetchall()
    ids = [r["id"] for r in rows]
    index = max(0, min(index, len(ids)))
    ids.insert(index, card_id)
    for i, cid in enumerate(ids):
        db.execute(
            "UPDATE cards SET category = ?, position = ? WHERE id = ?",
            (category, (i + 1) * STEP, cid),
        )
    db.commit()
    return True


def delete_card(db, card_id):
    db.execute("DELETE FROM cards WHERE id = ?", (card_id,))
    db.commit()


class Handler(BaseHTTPRequestHandler):
    server_version = "GTDApp/1.0"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, message):
        self.send_json(status, {"error": message})

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def serve_static(self, path):
        if path in ("/", ""):
            path = "/index.html"
        safe = os.path.normpath(path).lstrip("/\\")
        full = os.path.join(STATIC_DIR, safe)
        if not full.startswith(STATIC_DIR) or not os.path.isfile(full):
            self.send_error_json(404, "not found")
            return
        ext = os.path.splitext(full)[1].lower()
        ctype = CONTENT_TYPES.get(ext, "application/octet-stream")
        with open(full, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/cards":
            db = get_db()
            self.send_json(200, list_cards(db))
            db.close()
        elif path.startswith("/api/"):
            self.send_error_json(404, "not found")
        else:
            self.serve_static(path)

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/cards":
            data = self.read_body()
            if data is None:
                self.send_error_json(400, "invalid json")
                return
            title = str(data.get("title", "")).strip()
            category = str(data.get("category", "")).strip().upper()
            if not title:
                self.send_error_json(400, "title required")
                return
            if category not in CATEGORIES:
                self.send_error_json(400, "category must be A, B or C")
                return
            db = get_db()
            card_id = create_card(db, title, category)
            row = get_card(db, card_id)
            self.send_json(201, row_to_dict(row))
            db.close()
        else:
            self.send_error_json(404, "not found")

    def do_PATCH(self):
        path = urlparse(self.path).path
        m = re.fullmatch(r"/api/cards/(\d+)", path)
        if not m:
            self.send_error_json(404, "not found")
            return
        card_id = int(m.group(1))
        data = self.read_body()
        if data is None:
            self.send_error_json(400, "invalid json")
            return
        db = get_db()
        row = get_card(db, card_id)
        if row is None:
            db.close()
            self.send_error_json(404, "card not found")
            return
        title = data.get("title")
        if title is not None:
            title = str(title).strip()
            if not title:
                db.close()
                self.send_error_json(400, "title required")
                return
            update_title(db, card_id, title)
        if "category" in data and "index" in data:
            category = str(data["category"]).strip().upper()
            try:
                index = int(data["index"])
            except (TypeError, ValueError):
                index = None
            if category not in CATEGORIES or index is None:
                db.close()
                self.send_error_json(400, "category and index required")
                return
            move_card(db, card_id, category, index)
        row = get_card(db, card_id)
        self.send_json(200, row_to_dict(row))
        db.close()

    def do_DELETE(self):
        path = urlparse(self.path).path
        m = re.fullmatch(r"/api/cards/(\d+)", path)
        if not m:
            self.send_error_json(404, "not found")
            return
        card_id = int(m.group(1))
        db = get_db()
        row = get_card(db, card_id)
        if row is None:
            db.close()
            self.send_error_json(404, "card not found")
            return
        delete_card(db, card_id)
        db.close()
        self.send_json(200, {"deleted": card_id})


def main():
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"GTD app running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
