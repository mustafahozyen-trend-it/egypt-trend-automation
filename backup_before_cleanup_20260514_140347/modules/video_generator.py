from pathlib import Path

def generate_fake_video(run_id):
    output = Path(f"artifacts/runs/{run_id}/video.txt")
    output.write_text("FAKE VIDEO GENERATED")
    return str(output)
