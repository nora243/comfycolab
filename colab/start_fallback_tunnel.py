#!/usr/bin/env python3
"""Start a detached Cloudflare Quick Tunnel pointing to local ComfyUI port 8188."""

import pathlib
import re
import subprocess
import sys
import time
import urllib.request

CF_BIN = pathlib.Path("/content/cloudflared")
CF_LOG = pathlib.Path("/content/cloudflared.log")
CF_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"
URL_PATTERN = re.compile(r"(https://[a-z0-9-]+\.trycloudflare\.com)")


def wait_tunnel_edge(tunnel_url: str, timeout_sec: float = 10.0) -> None:
    """Wait briefly for Cloudflare edge routing to become reachable."""
    deadline = time.time() + timeout_sec
    check_url = f"{tunnel_url}/system_stats"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(check_url, timeout=3) as resp:
                if resp.status == 200:
                    return
        except Exception:
            pass
        time.sleep(1.0)


def main() -> None:
    if not CF_BIN.exists():
        print("Dang tai cloudflared...", flush=True)
        urllib.request.urlretrieve(CF_URL, str(CF_BIN))
        CF_BIN.chmod(0o755)

    subprocess.run(["pkill", "-f", "cloudflared tunnel"], check=False)

    with CF_LOG.open("w", encoding="utf-8") as log_f:
        subprocess.Popen(
            [str(CF_BIN), "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:8188"],
            stdout=log_f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    deadline = time.time() + 30
    while time.time() < deadline:
        if CF_LOG.exists():
            text = CF_LOG.read_text(encoding="utf-8", errors="ignore")
            match = URL_PATTERN.search(text)
            if match:
                tunnel_url = match.group(1)
                wait_tunnel_edge(tunnel_url, timeout_sec=10.0)
                print(f"TUNNEL_URL={tunnel_url}", flush=True)
                return
        time.sleep(1.0)

    print("[LOI] Khong lay duoc link Cloudflare Tunnel trong 30s.", flush=True)
    if CF_LOG.exists():
        print(CF_LOG.read_text(encoding="utf-8", errors="ignore")[-1500:], flush=True)
    sys.exit(1)


if __name__ == "__main__":
    main()
