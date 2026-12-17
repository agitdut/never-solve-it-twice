#!/usr/bin/env python3
"""Mux the recorded English narration onto the captioned demo scenes.

The narration (narration.txt -> narration-vo-v2.mp3) was rendered in one
synthetic-voice call; it is not the presenter's voice. Scene boundaries
below are the paragraph silences measured in that MP3 with ffmpeg
silencedetect (-35 dB, 0.25 s), so each still changes when its paragraph
starts. No Meko calls and no network use here.
"""
import subprocess
from pathlib import Path

from make_demo_video import scenes

HERE = Path(__file__).resolve().parent
# Speech start of scenes 1..11, then speech end, in seconds.
BOUNDARIES = [0.0, 10.370583, 25.084292, 41.015042, 54.767333, 74.926625,
              87.6505, 95.734875, 114.552375, 124.251208, 138.268375, 143.12]
TAIL = 2.0  # quiet closing beat after the last line


def srt_time(s):
    ms = round(s * 1000)
    return f"00:{ms // 60000:02d}:{(ms // 1000) % 60:02d},{ms % 1000:03d}"


def main():
    frames = HERE / "frames-vo"
    frames.mkdir(exist_ok=True)
    rendered = scenes()
    narration = [p.strip() for p in (HERE / "narration.txt").read_text().split("\n\n") if p.strip()]
    assert len(rendered) == len(narration) == len(BOUNDARIES) - 1 == 11
    durations = [b - a for a, b in zip(BOUNDARIES, BOUNDARIES[1:])]
    durations[-1] += TAIL
    concat, srt, t = [], [], 0.0
    for i, ((_, img, _cap), dur, line) in enumerate(zip(rendered, durations, narration)):
        p = frames / f"scene-{i:02d}.png"
        img.save(p)
        concat += [f"file '{p.name}'", f"duration {dur:.6f}"]
        srt.append(f"{i + 1}\n{srt_time(t)} --> {srt_time(t + dur)}\n{line}\n")
        t += dur
    concat.append("file 'scene-10.png'")
    (frames / "concat.txt").write_text("\n".join(concat) + "\n")
    (HERE / "demo-vo.srt").write_text("\n".join(srt))
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(frames / "concat.txt"),
        "-i", str(HERE / "narration-vo-v2.mp3"),
        "-t", f"{t:.6f}",
        "-vf", "fps=15,format=yuv420p",
        "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,apad=whole_dur={t:.6f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-movflags", "+faststart", str(HERE / "demo-vo.mp4"),
    ], check=True)
    print(f"demo-vo.mp4 {t:.2f}s, 11 scenes, English synthetic narration + burned-in captions")


if __name__ == "__main__":
    main()
