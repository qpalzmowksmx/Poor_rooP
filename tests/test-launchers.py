#!/usr/bin/env python3
"""Offline launcher tests for Bash on Linux and macOS.

The shell resolves commands only from a temporary directory. The service,
HTTP and SSH commands are local stubs, and /proc is simulated.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
STUB = r"""#!/bin/bash
cmd=${0##*/}
echo "$cmd $*" >> "$HOME/log"
case "$cmd" in
  ss|taskset) exit 0 ;;
  systemctl)
    if [[ $2 == stop ]]; then echo yes > "$HOME/stopped"; exit; fi
    case "$5" in
      ActiveState) if [[ -f "$HOME/stopped" ]]; then echo inactive; else echo "${STATE:-active}"; fi ;;
      MainPID) if [[ -f "$HOME/stopped" ]]; then echo 0; else echo "${PID:-123}"; fi ;;
      Transient) echo "${TRANSIENT:-yes}" ;;
      Description) echo "${DESC:-mis-un-template-v1 64k-q8 low nemochonk-95b port=8083}" ;;
      InvocationID) echo abc123 ;;
      *) exit 1 ;;
    esac ;;
  systemd-run) [[ -z $SYSTEMD_FAIL ]] ;;
  ssh)
    case " $* " in
      *" lan true "*) [[ -z $LAN_FAIL ]] ;;
      *" PORT="*) [[ -z $START_FAIL ]] ;;
      *" -L "*) [[ -z $TUNNEL_FAIL ]] ;;
      *) exit 0 ;;
    esac ;;
  curl)
    if [[ $* == *http_code* ]]; then echo "${CODE:-200}"; else echo "$HEALTH"; fi ;;
  *) exit 2 ;;
esac
"""


def check():
    with tempfile.TemporaryDirectory() as wd:
        t = Path(wd)
        env = dict(HOME=wd, PATH=wd, STRATA_ROOT=wd, MODEL_DIR=wd)
        for name in ("mkdir", "chmod", "awk", "sleep"):
            (t / name).symlink_to(shutil.which(name))
        (t / "python3").symlink_to(sys.executable)
        (t / "model.gguf").write_text("mock")
        (t / "build").mkdir()
        engine = t / "build/strata-0.1.85-g4"
        engine.touch(mode=0o755)
        (t / "proc/123").mkdir(parents=True)
        (t / "proc/123/exe").symlink_to(engine)
        (t / "proc/meminfo").write_text("MemAvailable: 54000000 kB\n")
        for name in ("systemctl", "systemd-run", "ss", "taskset", "ssh", "curl"):
            f = t / name
            f.write_text(STUB)
            f.chmod(0o700)
        files = ["mis-un-start-mode.sh.example", "mis-un-stop.sh.example",
                 "ssh-remote-tunnel.sh.example"]
        n = 0

        def run(which, args=(), ok=False, forbid=None, require=None, **config):
            nonlocal n
            n += 1
            (t/'stopped').unlink(missing_ok=True)
            (t/'log').write_text('')
            script = (SCRIPTS / files[which]).read_text().replace('/proc/', str(t / 'proc') + '/')
            health = json.dumps(dict(status="ok", model="nemochonk-95b", gpus=1,
                                     mtp=False, vram_experts=588, max_ctx=65536))
            ret = subprocess.run(
                ["/bin/bash", "-c", script, "template", *args],
                text=True, capture_output=True, timeout=7,
                env={**env, "HEALTH": health, **config},
            )
            log = (t / 'log').read_text()
            if ((ret.returncode == 0) != ok or (forbid and forbid in log)
                    or (require and require not in log)):
                raise AssertionError((n, args, config, ret.stderr, ret.stdout, log))

        # Launch, reconnect and health checks.
        run(0, ok=True, require='curl ', forbid='systemd-run')
        run(0, STATE='inactive', ok=True, require='--ctx 65536 --chunk 256 --kv q8_0')
        run(0, STATE='inactive', HEALTH='{}', require='systemctl --user stop')
        run(0, HEALTH='{}', forbid='systemctl --user stop')
        run(0, TRANSIENT='no', forbid='curl ')
        run(0, DESC='unrelated', forbid='curl ')
        run(0, PID='0', forbid='curl ')
        run(0, STATE='inactive', SYSTEMD_FAIL='1', forbid='systemctl --user stop')
        run(0, PORT='65536', forbid='systemctl ')
        run(0, ['x'], forbid='systemctl ')
        run(
            0,
            ['128k-q8', 'high'],
            ok=True,
            STATE='inactive',
            DESC='mis-un-template-v1 128k-q8 high nemochonk-95b port=8083',
            HEALTH=json.dumps(dict(status='ok', model='nemochonk-95b', gpus=1, mtp=False, vram_experts=476, max_ctx=131072)),
            require='--ctx 131072 --chunk 256 --kv q8_0',
        )

        # Stop checks and an alternate executable name.
        run(1, ok=True, require='systemctl --user stop')
        versioned = t / 'build/strata-nemochonk'
        engine.rename(versioned)
        (t/'proc/123/exe').unlink()
        (t/'proc/123/exe').symlink_to(versioned)
        run(
            0,
            ok=True,
            STATE='inactive',
            ENGINE=str(versioned),
            require='/build/strata-nemochonk --model',
        )
        run(1, ok=True, ENGINE=str(versioned), require='systemctl --user stop')
        run(1, forbid='systemctl --user stop')
        run(0, ENGINE='relative', forbid='systemctl ')
        versioned.rename(engine)
        (t/'proc/123/exe').unlink()
        (t/'proc/123/exe').symlink_to(engine)
        run(1, ok=True, STATE='inactive', forbid='systemctl --user stop')
        run(1, TRANSIENT='no', forbid='systemctl --user stop')
        run(1, DESC='unrelated', forbid='systemctl --user stop')
        run(1, PID='0', forbid='systemctl --user stop')
        run(1, ['stop'], forbid='systemctl ')

        # Client wrapper and connection failures.
        run(2, forbid='ssh ')
        run(2, ['bad;foo'], LAN_HOST='lan', forbid='ssh ')
        run(2, LAN_HOST='-p', forbid='ssh ')
        run(2, LAN_HOST='lan', REMOTE_START='~/foo;bad', forbid='ssh ')
        run(2, LAN_HOST='lan', LOCAL_PORT='../foo', forbid='ssh ')
        run(2, LAN_HOST='lan', START_FAIL='1', forbid=' -L ')
        run(2, LAN_HOST='lan', TUNNEL_FAIL='1', forbid='curl ')
        run(2, LAN_HOST='lan', ok=True, require='PORT=8083 ~/Documents/mis-un-start-mode.sh 64k-q8 low')
        run(
            2,
            ['--tailscale'],
            LAN_HOST='lan',
            TAIL_HOST='tail',
            forbid=' lan true',
            ok=True,
            require='tail true',
        )
        run(
            2,
            ['128k-q8'],
            LAN_HOST='lan',
            LAN_FAIL='1',
            TAIL_HOST='tail',
            ok=True,
            LOCAL_PORT='8001',
            REMOTE_PORT='8002',
            require='-L 127.0.0.1:8001:127.0.0.1:8002 tail',
        )
        run(2, ['stop'], LAN_HOST='lan', ok=True, require='lan ~/Documents/mis-un-stop.sh')
        run(2, ['disconnect'], ok=True, forbid='ssh ')
        (t/'.cache/mis-un/8083.sock').write_text('other file')
        run(2, ['disconnect'], forbid='ssh ')
        if (t / ".cache/mis-un/8083.sock").read_text() != "other file":
            raise AssertionError("unexpected replacement of unrelated file")
        print(n, 'offline tests passed')


if __name__ == "__main__":
    check()
