# MotionGuard

MotionGuard finds the moments where something moved in a security video. It saves an annotated snapshot for every event. You can review a long recording in seconds instead of watching every quiet minute.

## Why I built it

Shops, gates, warehouses and offices record video all day. Most of that video shows an empty scene. The useful part is short. MotionGuard pulls that useful part out automatically.

## What it does

- Upload a fixed-camera video in MP4, AVI, MOV, MKV or WebM format
- Detects movement with OpenCV background subtraction
- Groups nearby motion frames into clean events
- Shows start time, end time and duration for every event
- Saves a snapshot with a box drawn around the movement
- Draws a motion timeline across the full video length
- Lets you tune sensitivity from 1 to 10
- Keeps a scan history in SQLite
- Exports the history as a CSV file
- Includes a one-click demo with a synthetic warehouse scene

## How it works

1. The MOG2 background subtractor learns the still scene.
2. Anything that changes stands out as foreground. Shadows are removed.
3. Small noise blobs are cleaned with morphology operations.
4. Remaining blobs become motion boxes. Nearby frames merge into one event.
5. The strongest frame of each event is saved as the snapshot.

## Tech stack

- Python
- Flask
- OpenCV
- NumPy
- SQLite
- HTML, CSS and JavaScript

## Run it locally

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. Click **Try the demo** to see two motion events without uploading anything.

## Project structure

```text
motion-guard/
├── app.py              Flask routes and scan history
├── motion_engine.py    Motion detection plus demo video maker
├── templates/
│   └── index.html      Single-page interface
├── tests/
│   └── test_motion.py  Local engine tests
└── requirements.txt
```

## Best results

- Use a fixed camera view
- Keep the first second of the video still
- Raise sensitivity for small or distant movement
- Lower sensitivity for busy scenes with fans or moving curtains

## Author

Ashna Irfan — BS Artificial Intelligence student at Green International University, Lahore.
