"""Motion detection engine for MotionGuard.

Uses OpenCV background subtraction to find movement in a fixed-camera
video. Consecutive motion frames are grouped into events. Each event
keeps its strongest frame as an annotated snapshot.
"""

from __future__ import annotations

import os
import uuid

import cv2
import numpy as np


def _annotate(frame, boxes):
    out = frame.copy()
    for x, y, w, h in boxes:
        cv2.rectangle(out, (x, y), (x + w, y + h), (45, 212, 191), 3)
        cv2.putText(
            out, "MOTION", (x, max(22, y - 8)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (45, 212, 191), 2,
            cv2.LINE_AA,
        )
    return out


def analyze_video(video_path, snapshot_dir, sensitivity=5, min_area_ratio=0.002):
    """Analyze a video file and return a summary dict.

    sensitivity: 1 (only large movement) to 10 (very sensitive).
    min_area_ratio: smallest motion blob, as a share of frame area.
    """
    sensitivity = max(1, min(10, int(sensitivity)))
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("This video could not be opened. Try an MP4 file.")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    if fps <= 0 or fps > 240:
        fps = 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if width == 0 or height == 0:
        cap.release()
        raise ValueError("This video has no readable frames.")

    # Higher sensitivity means a lower pixel-change threshold.
    var_threshold = 60 - sensitivity * 5  # 55 down to 10
    subtractor = cv2.createBackgroundSubtractorMOG2(
        history=120, varThreshold=var_threshold, detectShadows=True
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    frame_area = float(width * height)
    min_area = max(300.0, frame_area * float(min_area_ratio) * (11 - sensitivity) / 6)

    os.makedirs(snapshot_dir, exist_ok=True)
    run_id = uuid.uuid4().hex[:10]

    events = []
    current = None
    frame_index = 0
    motion_frames = 0
    peak_ratio = 0.0
    gap_frames = max(5, int(fps))  # one quiet second closes an event
    quiet_run = 0
    warmup = min(15, max(3, int(fps // 2)))

    def close_event():
        nonlocal current
        if current is None:
            return
        snapshot_name = f"{run_id}-event-{len(events) + 1}.jpg"
        cv2.imwrite(
            os.path.join(snapshot_dir, snapshot_name),
            current["best_frame"],
            [cv2.IMWRITE_JPEG_QUALITY, 88],
        )
        events.append({
            "number": len(events) + 1,
            "start_sec": round(current["start"] / fps, 2),
            "end_sec": round(current["end"] / fps, 2),
            "duration_sec": round(max(0.0, (current["end"] - current["start"]) / fps), 2),
            "peak_motion_percent": round(current["peak_ratio"] * 100, 2),
            "snapshot": snapshot_name,
        })
        current = None

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame_index += 1
        mask = subtractor.apply(frame)
        if frame_index <= warmup:
            continue
        # Shadows come back as grey (127). Keep only real foreground.
        _, mask = cv2.threshold(mask, 200, 255, cv2.THRESH_BINARY)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        motion_area = 0.0
        for contour in contours:
            area = cv2.contourArea(contour)
            if area >= min_area:
                boxes.append(cv2.boundingRect(contour))
                motion_area += area
        ratio = motion_area / frame_area
        peak_ratio = max(peak_ratio, ratio)

        if boxes:
            motion_frames += 1
            quiet_run = 0
            if current is None:
                current = {
                    "start": frame_index, "end": frame_index,
                    "peak_ratio": ratio, "best_frame": _annotate(frame, boxes),
                }
            else:
                current["end"] = frame_index
                if ratio > current["peak_ratio"]:
                    current["peak_ratio"] = ratio
                    current["best_frame"] = _annotate(frame, boxes)
        elif current is not None:
            quiet_run += 1
            if quiet_run >= gap_frames:
                close_event()
                quiet_run = 0

    close_event()
    cap.release()

    duration = (total_frames / fps) if total_frames else (frame_index / fps)
    return {
        "events": events,
        "event_count": len(events),
        "frames_processed": frame_index,
        "duration_sec": round(duration, 2),
        "fps": round(fps, 2),
        "resolution": f"{width} x {height}",
        "motion_seconds": round(motion_frames / fps, 2),
        "peak_motion_percent": round(peak_ratio * 100, 2),
        "sensitivity": sensitivity,
    }


def create_demo_video(path):
    """Create a small synthetic corridor scene with two motion events."""
    width, height, fps = 640, 400, 20
    writer = cv2.VideoWriter(
        path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        raise RuntimeError("Demo video could not be created.")

    def scene():
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:] = (38, 44, 58)
        cv2.rectangle(frame, (0, 300), (width, height), (52, 60, 74), -1)
        cv2.rectangle(frame, (70, 60), (210, 300), (64, 74, 92), -1)
        cv2.rectangle(frame, (430, 60), (570, 300), (64, 74, 92), -1)
        cv2.rectangle(frame, (285, 45), (355, 90), (45, 212, 191), -1)
        cv2.putText(frame, "WAREHOUSE AISLE 4", (205, 355),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (210, 220, 235), 2,
                    cv2.LINE_AA)
        for x in range(0, width, 80):
            cv2.line(frame, (x, 300), (x + 40, 400), (70, 80, 96), 2)
        return frame

    base = scene()
    # One quiet second so the background model can settle.
    for _ in range(fps):
        writer.write(base)
    # Event one: a person-sized shape crosses the aisle.
    for step in range(45):
        frame = base.copy()
        x = 20 + step * 12
        cv2.circle(frame, (x + 25, 150), 24, (80, 190, 250), -1)
        cv2.rectangle(frame, (x, 175), (x + 50, 300), (80, 190, 250), -1)
        writer.write(frame)
    for _ in range(fps * 2):
        writer.write(base)
    # Event two: a cart rolls in from the right side.
    for step in range(40):
        frame = base.copy()
        x = 580 - step * 9
        cv2.rectangle(frame, (x, 210), (x + 95, 295), (250, 170, 70), -1)
        cv2.circle(frame, (x + 22, 305), 14, (230, 230, 230), -1)
        cv2.circle(frame, (x + 75, 305), 14, (230, 230, 230), -1)
        writer.write(frame)
    for _ in range(fps):
        writer.write(base)
    writer.release()
    return path
