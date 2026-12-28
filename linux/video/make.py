#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Makes a video from script.py: the voice, the terminal, the pictures, then the mp4.

    python3 linux/video/make.py voice  <work folder> <id>   the voice and the times (VOICEVOX has to be running)
    python3 linux/video/make.py shoot  <work folder> <id>   a picture for every change on the screen (Chrome, Node.js 22 or later)
    python3 linux/video/make.py join   <work folder> <id>   <work>/<id>.mp4, .jpg (cover) and .vtt (captions) (ffmpeg, or its path in FFMPEG)

Run record.py before shoot. The voice is made on this PC and nothing is sent out. The
length of the voice decides the times, so the captions always fit it. A sentence that
did not change keeps its voice from the last run.
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import script

HERE = Path(__file__).resolve().parent
ENGINE = os.environ.get("VOICEVOX", "http://127.0.0.1:50021")
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
RATE, FPS = 48000, 30
LEAD, GAP, END = .6, .45, 4.0   # seconds before the first line, between lines, and of the last screen
KEY = .12                       # seconds per typed character


def post(name, query, data=None):
    req = urllib.request.Request(f"{ENGINE}/{name}?" + urllib.parse.urlencode(query),
                                 data=json.dumps(data).encode() if data is not None else b"",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def speak(work, text):
    """The samples of one sentence and how it was read."""
    speaker = script.VOICE["speaker"]
    keep = work / "voice" / hashlib.sha256(f"{speaker} {text}".encode()).hexdigest()[:20]
    if not keep.with_suffix(".wav").exists():
        keep.parent.mkdir(parents=True, exist_ok=True)
        q = json.loads(post("audio_query", {"text": text, "speaker": speaker}))
        q.update(outputSamplingRate=RATE, outputStereo=False, prePhonemeLength=.05, postPhonemeLength=.05)
        keep.with_suffix(".kana").write_text(q["kana"], encoding="utf-8")
        keep.with_suffix(".wav").write_bytes(post("synthesis", {"speaker": speaker}, q))
    with wave.open(io.BytesIO(keep.with_suffix(".wav").read_bytes())) as w:
        return w.readframes(w.getnframes()), keep.with_suffix(".kana").read_text(encoding="utf-8")


def voice(work, video):
    t, cues, pcm = LEAD, [], bytearray()
    for line in video["lines"]:
        said, kana = speak(work, line.get("say", line["caption"]))
        pcm += b"\0" * (int(t * RATE) * 2 - len(pcm)) + said
        spoken = t + len(said) / 2 / RATE
        cues.append({"start": t, "spoken": spoken, "end": spoken + line.get("pause", 0) + GAP})
        print(f"{t:6.1f} {line['caption']}\n       {kana}")
        t = cues[-1]["end"]
    total = t + END
    pcm += b"\0" * (int(total * RATE) * 2 - len(pcm))
    with wave.open(str(work / f"{video['id']}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(pcm))
    (work / f"{video['id']}.times.json").write_text(json.dumps({"cues": cues, "end": t, "total": total}), encoding="utf-8")
    print(f"{video['id']}: {int(total // 60)}:{total % 60:04.1f}")


def states(video, cues, end, steps):
    """(time, state) for every change on the screen."""
    number = video["id"].split("-")[0].lstrip("0")
    s = {"series": f"Linux {number}", "title": video["title"], "caption": "", "card": None, "mark": None, "key": None,
         "done": [], "prompt": steps[0]["prompt"] if steps else "", "typed": "", "end": None}
    out, left = [], list(steps)

    def put(t, **k):
        s.update(k)
        out.append((round(t * FPS), json.loads(json.dumps(s))))

    def enter(t, line):
        """The answer appears, and the next prompt. Returns the time after it."""
        step = left.pop(0)
        put(t, key="Enter")
        if s["typed"] != step["cmd"]:
            raise SystemExit(f"typed {s['typed']!r}, but recorded {step['cmd']!r}")
        s["done"].append({"prompt": step["prompt"], "cmd": step["cmd"], "out": step["out"]})
        after = step.get("ps2") or (left[0]["prompt"] if left else None if line.get("last") else step["prompt"])
        put(t + .25, prompt=after, typed="")
        put(t + 1.1, key=None)
        return t + .3

    for line, cue in zip(video["lines"], cues):
        t = cue["start"]
        if "card" in line:
            s["card"] = line["card"]
        elif line.get("type") or line.get("show"):
            s["card"] = None
        put(t, caption=line["caption"], mark=None, key=None)
        if line.get("type"):
            t += .3
            for i in range(1, len(line["type"]) + 1):
                put(t, typed=line["type"][:i])
                t += KEY
        if line.get("show"):
            put(t + .8, typed=line["show"], key="↑")
            t += 1.6
            put(t, key=None)
        if line.get("append"):
            for c in line["append"]:
                put(t + .8, typed=s["typed"] + c)
                t += KEY
            t += 1
        if line.get("enter") or ((line.get("type") or line.get("show")) and not line.get("hold")):
            t = enter(t + (.8 if line.get("enter") else .35), line)
        if line.get("cancel"):
            put(t + 1.6, key="Ctrl + C")
            s["done"].append({"prompt": s["prompt"], "cmd": "^C", "out": ""})
            put(t + 1.9, prompt=left[0]["prompt"], typed="")
            t += 3
            put(t, key=None)
        if line.get("mark"):
            put(t, mark=line["mark"])
        if t > cue["end"]:
            raise SystemExit(f"the screen needs {t - cue['end']:.1f} s more than the line: {line['caption']}")
    put(end, end=[video["title"], "aiai  https://aiai.aiseed.dev/", "声 " + script.VOICE["name"]], caption="", mark=None, key=None)
    if left:
        raise SystemExit(f"recorded, but not shown: {[x['cmd'] for x in left]}")
    out.sort(key=lambda x: x[0])
    return [(0 if i == 0 else f, x) for i, (f, x) in enumerate(out)]


def shoot(work, video, only):
    times = json.loads((work / f"{video['id']}.times.json").read_text(encoding="utf-8"))
    term = work / f"{video['id']}.term.json"
    steps = json.loads(term.read_text(encoding="utf-8")) if term.exists() else []
    if len(times["cues"]) != len(video["lines"]):
        raise SystemExit("the script changed after the voice was made: run voice again")
    pictures = states(video, times["cues"], times["end"], steps)
    (work / f"{video['id']}.frames.json").write_text(json.dumps([f for f, _ in pictures]), encoding="utf-8")
    p = work / f"{video['id']}.states.json"
    p.write_text(json.dumps([x for _, x in pictures], ensure_ascii=False), encoding="utf-8")
    folder = work / video["id"]
    if not only:
        for old in folder.glob("p*.png"):
            old.unlink()
    subprocess.run(["node", str(HERE / "shoot.mjs"), str(p), str(folder), *only], check=True)
    print(f"{video['id']}: {len(only) or len(pictures)} pictures")


def ffmpeg(*args):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args], check=True)


def encode(pictures, work, vid, total, x264):
    """The mp4 out of the pictures (ffmpeg's input arguments) and the voice."""
    ffmpeg(*pictures, "-i", str(work / f"{vid}.wav"),
           "-vf", f"fps={FPS},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-af", f"loudnorm=I=-18:TP=-2:LRA=11,aresample={RATE}",
           "-c:v", "libx264", *x264, "-threads", "8", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:a", "aac", "-b:a", "96k", "-map_metadata", "-1", "-t", f"{total:.3f}", "-movflags", "+faststart", str(work / f"{vid}.mp4"))


def cover(picture, work, vid):
    ffmpeg("-i", str(picture), "-q:v", "3", str(work / f"{vid}.jpg"))


def captions(work, video, times):
    def clock(t):
        return f"{int(t // 3600):02d}:{int(t // 60) % 60:02d}:{t % 60:06.3f}"
    (work / f"{video['id']}.vtt").write_text("WEBVTT\n\n" + "\n".join(
        f"{clock(c['start'])} --> {clock(c['end'])}\n{x['caption']}\n" for c, x in zip(times["cues"], video["lines"])), encoding="utf-8")


def join(work, video):
    vid = video["id"]
    times = json.loads((work / f"{vid}.times.json").read_text(encoding="utf-8"))
    frames = json.loads((work / f"{vid}.frames.json").read_text(encoding="utf-8")) + [round(times["total"] * FPS)]
    rows = []
    for i in range(len(frames) - 1):
        if frames[i + 1] > frames[i]:   # of two changes in one frame, the later one is seen
            rows.append(f"file '{work / vid / f'p{i:04d}.png'}'\nduration {(frames[i + 1] - frames[i]) / FPS:.6f}\n")
    rows.append(rows[-1].split("\n")[0] + "\n")
    (work / f"{vid}.txt").write_text("".join(rows), encoding="utf-8")
    encode(["-f", "concat", "-safe", "0", "-i", str(work / f"{vid}.txt")], work, vid, times["total"], ["-preset", "medium", "-crf", "20", "-tune", "animation"])
    second = round(video.get("cover", 5) * FPS)
    cover(work / vid / f"p{max(i for i, f in enumerate(frames[:-1]) if f <= second):04d}.png", work, vid)
    captions(work, video, times)
    print(f"{vid}.mp4: {round(times['total'])} s, {(work / f'{vid}.mp4').stat().st_size // 1024} KB")


def main():
    if len(sys.argv) < 4 or sys.argv[1] not in ("voice", "shoot", "join"):
        raise SystemExit(__doc__)
    work = Path(sys.argv[2]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    video = next(v for v in script.VIDEOS if v["id"] == sys.argv[3])
    if sys.argv[1] == "shoot":
        shoot(work, video, sys.argv[4:])
    else:
        {"voice": voice, "join": join}[sys.argv[1]](work, video)


if __name__ == "__main__":
    main()
