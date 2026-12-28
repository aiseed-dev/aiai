#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Makes one of the examination videos: the voice, the 3D frames, then the mp4.

    python3 exam/video/build.py voice  <work folder> <id>               (VOICEVOX has to be running)
    python3 exam/video/build.py stills <work folder> <id> [second ...]  one picture per line, or of those seconds
    python3 exam/video/build.py frames <work folder> <id>               every frame (CHROMES=4 at a time)
    python3 exam/video/build.py join   <work folder> <id>               <work>/<id>.mp4, .jpg and .vtt (ffmpeg, or its path in FFMPEG)

The voice comes from linux/video/make.py, which this file shares.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import script  # noqa: E402

sys.path.append(str(HERE.parents[1] / "linux" / "video"))
import make  # noqa: E402  (it speaks the lines of the script imported above)

FPS = 30


def main():
    if len(sys.argv) < 4 or sys.argv[1] not in ("voice", "stills", "frames", "join"):
        raise SystemExit(__doc__)
    what, work, vid = sys.argv[1], Path(sys.argv[2]).resolve(), sys.argv[3]
    work.mkdir(parents=True, exist_ok=True)
    video = next(v for v in script.VIDEOS if v["id"] == vid)
    if what == "voice":
        return make.voice(work, video)
    times = json.loads((work / f"{vid}.times.json").read_text(encoding="utf-8"))
    if len(times["cues"]) != len(video["lines"]):
        raise SystemExit("the script changed after the voice was made: run voice again")
    movie = {"title": video["title"], "voice": script.VOICE["name"], "sources": video["sources"], "end": times["end"], "total": times["total"],
             "lines": [{**{k: x[k] for k in ("caption", "scene", "note", "step") if k in x}, "start": c["start"], "end": c["end"]} for x, c in zip(video["lines"], times["cues"])]}
    folder = work / vid
    if what in ("stills", "frames"):
        (work / f"{vid}.movie.json").write_text(json.dumps(movie, ensure_ascii=False), encoding="utf-8")
        seconds = []
        if what == "stills":
            seconds = sys.argv[4:] or [f"{c['start'] + (c['end'] - c['start']) * .8:.2f}" for c in times["cues"]] + [f"{times['total'] - 1:.2f}"]
        for old in folder.glob("s*.jpg" if seconds else "f*.jpg"):
            old.unlink()
        subprocess.run(["node", str(HERE / "shoot3d.mjs"), str(work / f"{vid}.movie.json"), str(folder), os.environ.get("CHROMES", "4"), *seconds], check=True)
        return None
    want, have = int(times["total"] * FPS + .5), len(list(folder.glob("f*.jpg")))  # rounds like Math.round in shoot3d.mjs
    if want != have:
        raise SystemExit(f"{have} frames, but {want} are needed")
    make.encode(["-framerate", str(FPS), "-i", str(folder / "f%05d.jpg")], work, vid, times["total"], ["-preset", "medium", "-crf", "21"])
    make.cover(folder / f"f{round(video['cover'] * FPS):05d}.jpg", work, vid)
    make.captions(work, video, times)
    print(f"{vid}.mp4: {round(times['total'])} s, {(work / f'{vid}.mp4').stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
