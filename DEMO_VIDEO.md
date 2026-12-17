# Demo video — final local cut

Recommended cut: `video/demo-vo.mp4`: 145.1 seconds (2:25), 1920x1080,
H.264 plus AAC English narration, burned-in English captions, and
`video/demo-vo.srt` with the full narration. The narration is a synthetic
voice, not the presenter's voice; its exact words are in
`video/narration.txt`. Scene changes follow the paragraph silences measured
in the narration MP3, with a two-second closing beat. Audio was loudness
normalised (mean -16.5 dB, max -1.5 dB in the finished file).

The earlier silent cut is kept as `video/demo.mp4`: 178 seconds (2:58),
1920x1080, H.264, no audio track, burned-in captions plus `video/demo.srt`.

Both were built locally (`video/make_demo_video.py`, then
`video/make_demo_vo.py`; Pillow + ffmpeg) entirely from
`cloud_run_2026-12-17.json`, `cross_agent_check_2026-12-17.json`, and an
offline UI screenshot. No Meko calls,
no re-run, no upload.

Every frame is labelled "Recorded Meko Cloud run · 17 Dec 2026 · synthetic
tickets · not a live re-run". Scenes: problem, the search/guard/learn loop,
cold solve T-101, repeat T-201 with Meko's recorded top score, separate search-only
cross-agent Cloud check, 6/6 (core stream itself 0/20 cross-agent; the
narration says both plainly), near-miss guard T-301,
unknown escalation T-501, recorded metrics and score ranges, offline UI,
architecture/setup/limits, close.
