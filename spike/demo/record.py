#!/usr/bin/env python3
"""Record the README demo: one real Claude Code session with the real Readback plugin.

Nothing plays aloud. bin/say and bin/afplay write Readback's speech and tone to files at the
moment they would play; the microphone is a recorded "Go ahead." fed to the real listener
(READBACK_CAPTURE_CMD). The terminal output is saved with timestamps for render.py.

Usage: python3 spike/demo/record.py <out-dir>
"""
import fcntl, json, os, pty, select, signal, struct, subprocess, sys, termios, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = Path(sys.argv[1]).resolve()
WORK = Path("/Users/Shared/readback-demo/api")   # no user name in any path Claude prints
COLS, ROWS = 100, 28
PROMPT = "Add a TODO.md with three steps for adding rate limiting to the login route."

if OUT.exists():
    sys.exit(f"{OUT} exists: use a new directory for each recording")
OUT.mkdir(parents=True)
WORK.mkdir(parents=True, exist_ok=True)
(WORK / "TODO.md").unlink(missing_ok=True)
(WORK / "src" / "routes").mkdir(parents=True, exist_ok=True)
(WORK / "src" / "routes" / "login.js").write_text("""import { Router } from 'express';
import { checkPassword, issueToken } from '../auth.js';

export const login = Router();

login.post('/login', async (req, res) => {
  const { email, password } = req.body;
  if (!(await checkPassword(email, password))) return res.status(401).json({ error: 'invalid' });
  res.json({ token: issueToken(email) });
});
""")
(OUT / "events.jsonl").write_text("")
(OUT / "config.toml").write_text('mode = "brief"\nmin_turn_seconds = 0\n')

# The spoken answer: a different voice from Readback's, with a short pause before it.
ans = OUT / "answer"
subprocess.run(["/usr/bin/say", "-v", "Daniel", "-o", f"{ans}.aiff", "Go ahead."], check=True)
subprocess.run(["sox", f"{ans}.aiff", "-r", "16000", "-c", "1", "-b", "16", "-e", "signed", "-t", "raw", f"{ans}.raw", "pad", "0.7", "0"], check=True)

env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC_"))}
env.update(TERM="xterm-256color", PATH=f"{HERE / 'bin'}:{env['PATH']}", DEMO_AUDIO=str(OUT),
           # The socket path must stay under 104 bytes, so not in OUT.
           READBACK_SOCKET=str(WORK.parent / "rb.sock"), READBACK_DATA_DIR=str(OUT / "data"),
           READBACK_CONFIG=str(OUT / "config.toml"),
           READBACK_MODEL=str(Path.home() / ".cache/readback-dev/models/ggml-base.en.bin"),
           READBACK_CAPTURE_CMD=str(REPO / "test/audio/replay.mjs"), REPLAY_RAW=f"{ans}.raw")
argv = ["claude", "--plugin-dir", str(REPO), "--permission-mode", "default", "--model", "haiku",
        "--settings", json.dumps({"permissions": {"allow": ["Read", "Glob", "Grep"], "deny": ["Bash"], "ask": ["Write", "Edit"]}})]

pid, fd = pty.fork()
if pid == 0:
    os.chdir(WORK)
    os.execvpe(argv[0], argv, env)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
tty = open(OUT / "tty.jsonl", "w")
t0 = time.time()

def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                data = os.read(fd, 65536)
            except OSError:
                return
            tty.write(json.dumps({"t": time.time(), "b": data.decode("latin1")}) + "\n")
            tty.flush()

def log():
    f = OUT / "data" / "readback.log"
    return [json.loads(l) for l in f.read_text().splitlines() if l] if f.exists() else []

def wait(pred, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        pump(0.2)
    return False

def screen():
    return "".join(json.loads(l)["b"] for l in open(OUT / "tty.jsonl"))

pump(5)
if "trust" in screen():           # first run in the demo folder (we created it)
    os.write(fd, b"\x1b[B"); pump(0.3); os.write(fd, b"\r"); pump(5)
tty.flush()
t_start = time.time()                         # the video starts here
for ch in PROMPT:
    os.write(fd, ch.encode()); pump(0.035)
pump(0.4); os.write(fd, b"\r")
ok = wait(lambda: any(e["ev"] == "turn" for e in log()), 90)
pump(1)
said = [json.loads(l) for l in (OUT / "events.jsonl").read_text().splitlines() if l]
pump(max(1.5, (said[-1]["t"] + said[-1]["dur"] + 1.5 - time.time()) if said else 1.5))
json.dump({"t0": t0, "t_start": t_start, "t_end": time.time(), "cols": COLS, "rows": ROWS, "turn": ok,
           "permission": [e for e in log() if e["ev"] == "permission"]}, open(OUT / "meta.json", "w"))
for _ in range(2):
    try:
        os.write(fd, b"\x03"); pump(0.4)
    except OSError:
        break
try:
    os.kill(pid, signal.SIGTERM); time.sleep(2); os.kill(pid, signal.SIGKILL)
except ProcessLookupError:
    pass
# Stop this recording's daemon only (matched by its socket), never a user's own Readback.
ps = subprocess.run(["ps", "-E", "-axo", "pid,command"], capture_output=True, text=True).stdout
for line in ps.splitlines():
    if f"READBACK_SOCKET={WORK.parent / 'rb.sock'}" in line and "daemon/main.mjs" in line:
        try:
            os.kill(int(line.split()[0]), signal.SIGTERM)
        except (ProcessLookupError, ValueError):
            pass
print(json.dumps(json.load(open(OUT / "meta.json")), indent=1))
print((OUT / "events.jsonl").read_text())
