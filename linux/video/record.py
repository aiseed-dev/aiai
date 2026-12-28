#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runs a video's commands for real and keeps what they answered.

    python3 linux/video/record.py <work folder> <id>

They run in bubblewrap (bwrap), in an empty home of a made-up user (hanako on a PC
called pc), without the network and without this machine's files, so no real name
can appear. The answers are written to <work>/<id>.term.json: prompt, command, output.
"""
import json
import os
import pty
import re
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import script

COLS, ROWS = 70, 12
RC = r"""
PS1='\[\]<<P\u@\h:\w\$ P>>'
PS2='<<P> P>>'
alias ls='ls --color=auto'
"""


def commands(video):
    """The commands in order, as (text, ps2)."""
    out = []
    for i, line in enumerate(video["lines"]):
        c = line.get("type") or line.get("show")
        if c:
            nxt = next((x["append"] for x in video["lines"][i + 1:i + 3] if x.get("append")), "") if line.get("hold") else ""
            out.append((c + nxt, bool(line.get("ps2")), bool(line.get("last"))))
    return out


def sandbox(home):
    etc = Path(home).parent / "etc"
    etc.mkdir()
    (etc / "passwd").write_text("root:x:0:0:root:/root:/bin/bash\nhanako:x:1000:1000:hanako:/home/hanako:/bin/bash\n")
    (etc / "group").write_text("root:x:0:\nhanako:x:1000:\n")
    (etc / "hosts").write_text("127.0.0.1 localhost\n")
    for name in ("localtime", "ld.so.cache"):
        (etc / name).write_bytes(Path("/etc", name).read_bytes())
    return ["bwrap", "--unshare-all", "--die-with-parent", "--uid", "1000", "--gid", "1000", "--hostname", "pc", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--ro-bind", str(etc), "/etc",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--bind", home, "/home/hanako", "--chdir", "/home/hanako",
            "--setenv", "HOME", "/home/hanako", "--setenv", "USER", "hanako", "--setenv", "LANG", "ja_JP.UTF-8",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "TERM", "xterm-256color"]


def main(work, vid):
    video = next(v for v in script.VIDEOS if v["id"] == vid)
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        home = os.path.join(tmp, "home")
        os.mkdir(home)
        box = sandbox(home)
        if video.get("setup"):
            subprocess.run(box + ["bash", "-c", "set -e\n" + "\n".join(video["setup"])], check=True)
        Path(home, ".rc").write_text(RC)
        master, slave = pty.openpty()
        subprocess.run(["stty", "-echo", "cols", str(COLS), "rows", str(ROWS)], stdin=slave, check=True)
        p = subprocess.Popen(box + ["--chdir", os.path.join("/home/hanako", video["cwd"]) if video.get("cwd") else "/home/hanako", "bash", "--noprofile", "--rcfile", "/home/hanako/.rc", "--noediting", "-i"],
                             stdin=slave, stdout=slave, stderr=slave, start_new_session=True,
                             preexec_fn=lambda: __import__("fcntl").ioctl(0, __import__("termios").TIOCSCTTY, 0))
        os.close(slave)

        def answer():
            """What came before the next prompt, and that prompt (None when the shell ended)."""
            buf, end = b"", time.time() + 20
            while time.time() < end:
                if select.select([master], [], [], .2)[0]:
                    try:
                        buf += os.read(master, 65536)
                    except OSError:
                        return buf.decode(), None
                m = re.search(rb"<<P(.*?)P>>$", buf, re.S)
                if m:
                    return buf[:m.start()].decode(), m.group(1).decode()
            raise SystemExit(f"no prompt after 20 seconds: {buf!r}")

        said, prompt = answer()
        if prompt is None:
            raise SystemExit(f"the shell did not start: {said}")
        steps = []
        for cmd, ps2, last in commands(video):
            time.sleep(video.get("wait", 0))
            os.write(master, cmd.encode() + b"\n")
            out, after = answer()
            steps.append({"prompt": prompt, "cmd": cmd, "out": out.replace("\r\n", "\n").rstrip("\n")})
            if ps2:
                steps[-1]["ps2"] = after
                os.write(master, b"\x03")
                _, after = answer()
            if last:
                break
            prompt = after
        p.kill()
    (work / f"{vid}.term.json").write_text(json.dumps(steps, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in steps:
        print(s["prompt"] + s["cmd"] + "\n" + s["out"] + ("\n" + s["ps2"] if "ps2" in s else ""))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2])
