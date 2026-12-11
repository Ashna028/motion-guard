"""MotionGuard web app.

Upload a fixed-camera video. MotionGuard finds the moments where
something moved. It saves an annotated snapshot for every event.
"""

import csv
import io
import os
import sqlite3
import tempfile
from datetime import datetime

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

from motion_engine import analyze_video, create_demo_video

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_DIR = os.path.join(BASE_DIR, "snapshots")
DB_PATH = os.path.join(BASE_DIR, "motionguard.db")
ALLOWED = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 80 * 1024 * 1024


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
    with db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT NOT NULL,
                event_count INTEGER NOT NULL,
                duration_sec REAL NOT NULL,
                motion_seconds REAL NOT NULL,
                peak_motion_percent REAL NOT NULL,
                sensitivity INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def save_scan(file_name, result):
    with db() as conn:
        conn.execute(
            """INSERT INTO scans
               (file_name, event_count, duration_sec, motion_seconds,
                peak_motion_percent, sensitivity, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                file_name, result["event_count"], result["duration_sec"],
                result["motion_seconds"], result["peak_motion_percent"],
                result["sensitivity"], datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )


def run_scan(path, display_name, sensitivity):
    result = analyze_video(path, SNAPSHOT_DIR, sensitivity=sensitivity)
    save_scan(display_name, result)
    result["file_name"] = display_name
    for event in result["events"]:
        event["snapshot_url"] = f"/snapshot/{event['snapshot']}"
    return result


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/analyze", methods=["POST"])
def analyze():
    upload = request.files.get("video")
    if upload is None or not upload.filename:
        return jsonify(error="Please choose a video file first."), 400
    name = secure_filename(upload.filename)
    ext = os.path.splitext(name)[1].lower()
    if ext not in ALLOWED:
        return jsonify(error="Please upload an MP4, AVI, MOV, MKV or WebM video."), 400
    try:
        sensitivity = int(request.form.get("sensitivity", 5))
    except ValueError:
        sensitivity = 5
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    try:
        upload.save(tmp.name)
        tmp.close()
        return jsonify(run_scan(tmp.name, name, sensitivity))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    finally:
        if os.path.exists(tmp.name):
            os.remove(tmp.name)


@app.route("/api/demo", methods=["POST"])
def demo():
    try:
        sensitivity = int((request.get_json(silent=True) or {}).get("sensitivity", 5))
    except (TypeError, ValueError):
        sensitivity = 5
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
    tmp.close()
    try:
        create_demo_video(tmp.name)
        return jsonify(run_scan(tmp.name, "demo-warehouse-aisle.mp4", sensitivity))
    finally:
        if os.path.exists(tmp.name):
            os.remove(tmp.name)


@app.route("/snapshot/<name>")
def snapshot(name):
    return send_from_directory(SNAPSHOT_DIR, secure_filename(name))


@app.route("/api/history")
def history():
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM scans ORDER BY id DESC LIMIT 20"
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/api/export.csv")
def export_csv():
    with db() as conn:
        rows = conn.execute("SELECT * FROM scans ORDER BY id DESC").fetchall()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["File", "Events", "Duration (sec)", "Motion (sec)",
                     "Peak motion (%)", "Sensitivity", "Scanned at"])
    for row in rows:
        writer.writerow([row["file_name"], row["event_count"], row["duration_sec"],
                         row["motion_seconds"], row["peak_motion_percent"],
                         row["sensitivity"], row["created_at"]])
    return send_file(
        io.BytesIO(buffer.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="motionguard-history.csv",
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
