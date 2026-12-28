# Strata launcher and SSH tunnel templates

[English overview](../README.md) · [한국어 개요](../README.ko.md)

These scripts run the **0.1.85-g4 chat server** on one Ubuntu GPU host. Use the build with the original HTTP entry point. The High benchmark executable requires extra request fields and cannot serve ordinary chat clients. The templates install no software and do not start at boot.

## 1. Configure the Ubuntu host

Copy [the launcher](mis-un-start-mode.sh.example) and [the stop script](mis-un-stop.sh.example) into `~/Documents/` on the host, removing the `.example` suffix. Set the same absolute `STRATA_ROOT` in both files. Set `MODEL_DIR` in the launcher to the directory holding all GGUF shards. With [patch 01](../patches/01-g4.diff) and `-DNEMOCHONK_VERSION=0.1.85-g4`, the CMake target `strata-nemochonk` produces the versioned executable that both scripts expect by default.

```bash
ENGINE="$STRATA_ROOT/build/strata-0.1.85-g4"
```

If your installed binary has a different name, override `ENGINE` with the same absolute path in **both** host scripts or their environment. For example, a renamed installation might use `ENGINE="$STRATA_ROOT/build/strata-nemochonk"`. SSH sessions may lack variables exported by your interactive shell.

The example assumes Bash, a working user systemd manager, Python 3, curl, ss, taskset, NVIDIA GPU 0, logical CPUs 0–5 and 48 GiB of available RAM. Adjust the CPU settings and memory checks for your host. The service runs under your user account and listens on `127.0.0.1:8083`. Other local users may be able to access this API.

```bash
cd ~/Documents
chmod 700 mis-un-start-mode.sh mis-un-stop.sh
bash -n mis-un-start-mode.sh && bash -n mis-un-stop.sh
./mis-un-start-mode.sh 64k-q8 low
```

| Mode | Context tokens | KV | Default generation tokens | Minimum GPU expert slots |
|---|---:|---|---:|---:|
| `64k-bf16` | 65,536 | BF16 | 16,384 | 476 |
| `64k-q8` (default) | 65,536 | Q8_0 | 16,384 | 560 |
| `128k-q8` | 131,072 | Q8_0 | 32,768 | 448 |
| `256k-q8` | 262,144 | Q8_0 | 49,152 | 168 |

These are experimental presets from RTX 2070 startup and short-response checks. All use 256-token prefill chunks (`--chunk 256`), automatic expert placement and a 384 MiB reserve. The slot thresholds depend on the GPU, available VRAM and model. A passing health check does not establish quality or speed at a full context. The 600-question benchmark used 64K BF16, a fixed 1.5 GiB expert cap and a separate answer budget.

The host accepts `low` (default), `high`, `max` or `none` as its second argument. Override the default per request with `reasoning_effort`. The generation budget includes reasoning and the final answer. Request limits can override it within the remaining context.

## 2. Connect from a client

Copy [the SSH wrapper](ssh-remote-tunnel.sh.example) to the client as `ssh-remote-tunnel.sh`. It needs Bash, OpenSSH and curl. Configure at least one SSH alias or `user@hostname` for the same account on the same machine. Verify the host key for each route independently and configure key-based authentication first. The wrapper uses strict host-key checking and disables interactive prompts.

```bash
chmod 700 ssh-remote-tunnel.sh
bash -n ssh-remote-tunnel.sh
export LAN_HOST=my-gpu-lan TAIL_HOST=my-gpu-tail
./ssh-remote-tunnel.sh 64k-q8
```

The wrapper tries LAN first, then Tailscale. Use `--tailscale` to require the second route. It starts or reuses the selected mode with a Low default, checks readiness, then forwards the client loopback port to the host loopback port. Point the client at **`http://127.0.0.1:8083/v1`** using model ID `nemochonk-95b`.

- Set `LOCAL_PORT` to change the client port. Set `REMOTE_PORT` to change the host port. Both default to 8083. Use the same local port for cleanup.
- Override `REMOTE_START` and `REMOTE_STOP` for other host paths. Use absolute paths or `~/` followed by simple names without spaces.
- Run `./ssh-remote-tunnel.sh disconnect` to close only this local tunnel. Run `./ssh-remote-tunnel.sh stop` to stop the remote service and then close the tunnel. Stopping interrupts active requests. The host equivalent is `~/Documents/mis-un-stop.sh`.

## Troubleshooting

A single transient unit, `mis-un.service`, serves one configuration at a time. Stop it before changing modes or the server default. Reconnecting checks health again and leaves a pre-existing service running if the check fails. A failed SSH connection or tunnel setup can leave the remote server running. Check the host with `systemctl --user status mis-un.service` and `journalctl --user -u mis-un.service -n 30 --no-pager`.

The stop script checks the template marker, transient unit, process ID, executable and systemd invocation. It refuses unrelated or older services. Inspect those separately. The local control socket lives in `~/.cache/mis-un/`. Investigate stale sockets before removing them.

**한국어 안내** — 호스트 두 스크립트의 `STRATA_ROOT`·`ENGINE`과 시작 스크립트의 `MODEL_DIR`를 설정하세요. 클라이언트에는 같은 호스트의 SSH 주소를 등록하고 호스트 키를 먼저 확인하세요. 기본 모드는 64K Q8입니다. `disconnect`는 로컬 터널만 닫고 `stop`은 원격 서비스와 진행 중인 요청까지 종료합니다. 긴 문맥에서의 정확도와 처리량은 별도로 검증해야 합니다.
