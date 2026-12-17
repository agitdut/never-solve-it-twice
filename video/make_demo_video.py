#!/usr/bin/env python3
"""Build the captioned ContextCon demo locally from the RECORDED Cloud run.

No Meko calls, no network, no re-run: every Cloud number is read from
../cloud_run_2026-12-17.json. Requires Pillow and ffmpeg on PATH.
Output: demo.mp4 (1920x1080, burned-in English captions) + demo.srt.
"""
import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUN = json.loads((ROOT / "cloud_run_2026-12-17.json").read_text())
CROSS = json.loads((ROOT / "cross_agent_check_2026-12-17.json").read_text())
OUT = {o["ticket_id"]: o for o in RUN["outcomes"]}
M, E = RUN["cloud_metrics"], RUN["meko_retrieval_evidence"]
W, H = 1920, 1080
BG, CARD, LINE = (15, 17, 21), (23, 27, 34), (38, 44, 56)
TEXT, MUTED, TEAL, VIOLET, RED, AMBER = ((232, 234, 240), (154, 163, 178),
    (94, 234, 212), (196, 181, 253), (252, 165, 165), (252, 211, 77))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def f(size, bold=False, mono=False):
    return ImageFont.truetype(MONO if mono else BOLD if bold else FONT, size)


def wrap(draw, text, font, width):
    lines = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if draw.textlength(trial, font=font) <= width:
                cur = trial
            else:
                lines.append(cur); cur = w
        lines.append(cur)
    return lines


def text(draw, x, y, s, size=40, color=TEXT, bold=False, width=1700, gap=10, mono=False):
    font = f(size, bold, mono)
    for line in wrap(draw, s, font, width):
        draw.text((x, y), line, font=font, fill=color)
        y += size + gap
    return y


def card(draw, x, y, w, h, outline=LINE):
    draw.rounded_rectangle((x, y, x + w, y + h), 24, fill=CARD, outline=outline, width=3)


def chip(draw, x, y, s, color):
    font = f(30, True)
    w = draw.textlength(s, font=font) + 44
    draw.rounded_rectangle((x, y, x + w, y + 58), 29, fill=(28, 34, 44), outline=color, width=2)
    draw.text((x + 22, y + 11), s, font=font, fill=color)
    return x + w + 18


def base(kicker, title):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 10), fill=TEAL)
    text(d, 110, 58, kicker.upper(), 28, TEAL, True)
    text(d, 110, 104, title, 66, TEXT, True, width=1700)
    text(d, 110, 1000, "Recorded Meko Cloud run · 17 Dec 2026 · synthetic tickets · not a live re-run",
         26, MUTED)
    return img, d


def caption(img, s):
    d = ImageDraw.Draw(img)
    lines = wrap(d, s, f(38, True), 1580)
    h = 34 + len(lines) * 50
    d.rounded_rectangle((110, 985 - h, 1810, 985), 20, fill=(5, 7, 10), outline=LINE, width=2)
    y = 985 - h + 18
    for line in lines:
        d.text(((W - d.textlength(line, font=f(38, True))) / 2, y), line, font=f(38, True), fill=(255, 255, 255))
        y += 50
    return img


def ticket_scene(kicker, title, tid, quote, rows, cap, accent=TEAL):
    o = OUT[tid]
    img, d = base(kicker, title)
    card(d, 110, 225, 1700, 235, accent)
    x = chip(d, 150, 255, tid, accent)
    x = chip(d, x, 255, o["agent"], MUTED)
    chip(d, x, 255, o["mode"], accent)
    text(d, 150, 335, f'“{quote}”', 42, TEXT, width=1620)
    y = 500
    for label, value in rows:
        text(d, 140, y, label, 34, MUTED, True, width=520)
        y = max(y + 52, text(d, 690, y, value, 38, TEXT, width=1080, gap=6) + 8)
    return caption(img, cap)


def scenes():
    out = []
    img, d = base("ContextCon · Agentic support", "Never Solve It Twice")
    text(d, 110, 250, "Support teams keep paying full price for the same problem.", 54, TEXT, width=1600)
    for i, (a, b) in enumerate([("Search first", "Meko context_search"),
                                ("Learn every fix", "Meko memory_add"),
                                ("Prove it", "recorded metrics")]):
        x = 110 + i * 580
        card(d, x, 450, 540, 210, TEAL if i == 0 else LINE)
        text(d, x + 35, 490, a, 42, TEAL, True, width=470)
        text(d, x + 35, 565, b, 34, MUTED, width=470)
    out.append((14, caption(img, "Three support agents. One shared Meko memory. Search before solving."),
                "Three support agents. One shared Meko memory. Search before solving."))

    img, d = base("The loop", "Memory decides what happens next")
    rows = [("1  SEARCH", "Every ticket starts with Meko context_search."),
            ("2  GUARD", "Reuse needs a strong score and at least 3 distinct symptom terms."),
            ("3  LEARN / ESCALATE", "New cases are stored. Unknowns are never guessed."),
            ("4  AUDIT", "Verified fixes rank up; failed fixes are demoted locally.")]
    y = 235
    for a, b in rows:
        card(d, 110, y, 1700, 112)
        text(d, 150, y + 34, a, 36, TEAL, True, width=430)
        text(d, 610, y + 34, b, 38, TEXT, width=1140)
        y += 132
    cap = "Deterministic agents, auditable rules, and Meko as the context layer. No paid model."
    out.append((18, caption(img, cap), cap))

    cap = "First time, there is no memory to reuse. The full diagnosis is learned into Meko."
    out.append((18, ticket_scene("Recorded Cloud run · cold solve", "T-101 costs the full diagnosis", "T-101",
        "Since the deploy our webhook deliveries keep timing out and the provider retries for hours",
        [("Meko search", "no learned case yet"), ("Decision", "solved-and-learned · webhook-timeout"),
         ("Steps", "10"), ("Stored", "root cause + fix + learned-by, via memory_add")], cap, VIOLET), cap))

    o = OUT["T-201"]
    cap = "A reworded repeat. Meko ranks the learned case first, and the guard accepts it."
    out.append((18, ticket_scene("Recorded Cloud run · repeat", "T-201 reuses the learned fix", "T-201",
        "Webhook endpoint is slow to ack, deliveries time out and retry storms follow",
        [("Meko top hit", f"{o['meko_top_case']} · score {o['meko_top_score']:.4f} · {o['match_quality']}"),
         ("Guard", "strong hit + at least 3 symptom terms"), ("Decision", "reused"),
         ("Steps", "3, not 10")], cap), cap))

    c0 = CROSS["checks"][0]
    img, d = base("Recorded Cloud check · cross-agent, search-only", "Different agent, same memory: 6/6")
    card(d, 110, 240, 800, 250, VIOLET)
    text(d, 150, 280, "agent-a learned", 44, VIOLET, True)
    text(d, 150, 350, "webhook-timeout, stored in the core run", 38, TEXT, width=720)
    text(d, 920, 330, "→", 70, TEAL, True)
    card(d, 1010, 240, 800, 250, TEAL)
    text(d, 1050, 280, "agent-b retrieves", 44, TEAL, True)
    text(d, 1050, 350, f"fresh conversation · Meko top-1 · score {c0['meko_top_score']:.4f}", 38, TEXT, width=720)
    text(d, 110, 560, "Core stream itself: 0/20 cross-agent. Separate check: 6 searches, 0 memory adds, "
                      "every case learned by a different agent, Meko top-1 and guard accepted 6/6.", 38, TEAL, width=1700)
    cap = "Search-only cross-agent check: six of six correct, nothing new written."
    out.append((16, caption(img, cap), cap))

    o = OUT["T-301"]
    cap = "Similar words, different root cause. The guard refuses the wrong webhook fix."
    out.append((18, ticket_scene("Recorded Cloud run · near miss", "T-301 must not reuse", "T-301",
        "Webhook signature verification failing since the secret was rotated, HMAC invalid",
        [("Meko top hit", f"{o['meko_top_case']} · score {o['meko_top_score']:.4f} · {o['match_quality']}"),
         ("Guard", "refuses the neighbour's fix"),
         ("Decision", "solved fresh as webhook-signature"), ("Wrong reuse", "0 of 6 near misses")], cap, AMBER), cap))

    o = OUT["T-501"]
    cap = "No confident memory means escalate. The agent never invents a fix."
    out.append((14, ticket_scene("Recorded Cloud run · unknown", "T-501 escalates", "T-501",
        "The office printer smells like toast on Tuesdays",
        [("Meko top score", f"{o['meko_top_score']:.4f} · {o['match_quality']}"),
         ("Decision", "escalated"), ("Unknowns", "4 of 4 escalated")], cap, RED), cap))

    img, d = base("Recorded Cloud run · 36 synthetic tickets", "What Meko actually returned")
    stats = [("20 / 20", "repeats reused"), ("20 / 20", "Meko top-1 correct"),
             ("0 / 6", "near-miss wrong reuse"), ("4 / 4", "unknowns escalated"),
             ("36 + 12", "searches + memory adds"), ("8.67 → 3.0", "avg steps, step model")]
    for i, (v, k) in enumerate(stats):
        x, y = 110 + (i % 3) * 580, 225 + (i // 3) * 205
        card(d, x, y, 540, 180, TEAL if i < 2 else LINE)
        text(d, x + 35, y + 28, v, 58, TEAL, True, width=480)
        text(d, x + 35, y + 108, k, 32, MUTED, width=480)
    text(d, 110, 660, f"Meko top scores — repeats {E['repeat_top_score_range'][0]:.4f}–{E['repeat_top_score_range'][1]:.4f} · "
                      f"near misses {E['near_miss_top_score_range'][0]:.4f}–{E['near_miss_top_score_range'][1]:.4f} · "
                      f"unknowns {E['unknown_top_score_range'][0]:.4f}–{E['unknown_top_score_range'][1]:.4f}",
         34, TEXT, width=1700)
    cap = "Live retrieval separated repeats, near misses, and unknowns. Steps are a labelled model."
    out.append((20, caption(img, cap), cap))

    img, d = base("Local UI · offline replay", "The same stream, inspectable")
    ui = Image.open(HERE / "ui-offline.png").crop((90, 20, 1190, 800))
    ui.thumbnail((1320, 620))
    img.paste(ui, ((W - ui.width) // 2, 205))
    cap = "Agents, decisions, trace, and metrics in a dependency-free local UI. This screen is offline."
    out.append((14, caption(img, cap), cap))

    img, d = base("Architecture and setup", "Small, guarded, reproducible")
    lines = ["app.py          deterministic agents + synthetic stream",
             "web.py          stdlib-only local UI",
             "meko_adapter.py opt-in Meko MCP adapter, call cap, no retries",
             "cloud_run…json  sanitised recorded evidence, ids omitted", "",
             "$ python3 -m unittest discover -s tests -v",
             "$ python3 web.py"]
    y = 235
    card(d, 110, 215, 1700, 400)
    for line in lines:
        if line:
            text(d, 155, y, line, 36, TEAL if line.startswith("$") else TEXT, width=1620, mono=True)
        y += 54
    text(d, 110, 650, "Limits: synthetic tickets, one datapack, local trace, no summary or artifact written. "
                      "Do not re-run the stream into the same datapack.", 36, AMBER, width=1700)
    cap = "Offline by default. Cloud is explicit opt-in, because the free allowance does not renew."
    out.append((20, caption(img, cap), cap))

    img, d = base("ContextCon", "Never solve it twice.")
    text(d, 110, 300, "Search before solving.\nLearn from every fix.\nProve it with the recorded run.",
         58, TEXT, width=1600, gap=22)
    cap = "Never solve it twice."
    out.append((8, caption(img, cap), cap))
    return out


def srt_time(s):
    return f"00:{int(s)//60:02d}:{int(s)%60:02d},000"


def main():
    frames = HERE / "frames"; frames.mkdir(exist_ok=True)
    concat, srt, t = [], [], 0
    for i, (dur, img, cap) in enumerate(scenes()):
        p = frames / f"scene-{i:02d}.png"; img.save(p)
        concat += [f"file '{p.name}'", f"duration {dur}"]
        srt.append(f"{i+1}\n{srt_time(t)} --> {srt_time(t+dur)}\n{cap}\n"); t += dur
    concat.append(f"file 'scene-{len(srt)-1:02d}.png'")
    (frames / "concat.txt").write_text("\n".join(concat) + "\n")
    (HERE / "demo.srt").write_text("\n".join(srt))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(frames / "concat.txt"), "-t", str(t),
                    "-vf", "fps=15,format=yuv420p",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-movflags", "+faststart", str(HERE / "demo.mp4")], check=True)
    print(f"demo.mp4 {t}s, {len(srt)} scenes, captions burned in + demo.srt")


if __name__ == "__main__":
    main()
