import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from motion_engine import analyze_video, create_demo_video


def test_demo_finds_two_events(tmp_path=None):
    folder = tempfile.mkdtemp()
    video = os.path.join(folder, "demo.mp4")
    create_demo_video(video)
    result = analyze_video(video, os.path.join(folder, "shots"), sensitivity=5)
    assert result["event_count"] == 2, result
    assert result["frames_processed"] > 100
    for event in result["events"]:
        shot = os.path.join(folder, "shots", event["snapshot"])
        assert os.path.getsize(shot) > 1000
    print("demo events:", result["event_count"], result["events"])


def test_bad_file_is_rejected():
    folder = tempfile.mkdtemp()
    bad = os.path.join(folder, "bad.mp4")
    with open(bad, "wb") as handle:
        handle.write(b"not a video")
    try:
        analyze_video(bad, os.path.join(folder, "shots"))
    except ValueError:
        print("bad file rejected")
        return
    raise AssertionError("bad file should raise ValueError")


if __name__ == "__main__":
    test_demo_finds_two_events()
    test_bad_file_is_rejected()
    print("All MotionGuard tests passed.")
