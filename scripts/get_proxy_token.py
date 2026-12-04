#!/usr/bin/env python3
"""Fetch a fresh Google Colab runtime-proxy token for a target port (default 8188)."""

from __future__ import annotations

import json
import os
import pathlib
import sys


def main() -> int:
    if len(sys.argv) < 4:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "Usage: get_proxy_token.py <oauth2|adc> <sessions_json> <session_name> [port]",
                }
            )
        )
        return 2

    auth_mode = sys.argv[1].strip().lower()
    sessions_arg = sys.argv[2].strip()
    session_name = sys.argv[3].strip()
    port = sys.argv[4].strip() if len(sys.argv) >= 5 and sys.argv[4].strip() else "8188"

    try:
        from colab_cli.auth import AuthProvider
        from colab_cli.client import COLAB_CLIENT_AGENT_HEADER
        from colab_cli.common import state

        state.auth_provider = AuthProvider.ADC if auth_mode == "adc" else AuthProvider.OAUTH2
        if sessions_arg:
            state.config_path = os.path.abspath(sessions_arg)

        # Look up endpoint from sessions store first, then reconcile via API if needed
        sess = state.store.get(session_name)
        endpoint = sess.endpoint if sess else ""

        if not endpoint:
            for item in state.client.list_assignments():
                endpoint = item.endpoint
                if sess and endpoint == sess.endpoint:
                    break
                if not sess:
                    break

        if not endpoint:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": f"Không tìm thấy endpoint Colab đang chạy cho phiên '{session_name}'.",
                    }
                )
            )
            return 1

        resp = state.client.session.get(
            "https://colab.research.google.com/tun/m/runtime-proxy-token",
            params={"endpoint": endpoint, "port": port, "authuser": "0"},
            headers={
                "Accept": "application/json",
                COLAB_CLIENT_AGENT_HEADER["key"]: COLAB_CLIENT_AGENT_HEADER["value"],
            },
            timeout=15,
        )
        if not resp.ok:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": f"HTTP {resp.status_code}: {resp.text[:300]}",
                    }
                )
            )
            return 1

        body = resp.text
        if body.startswith(")]}'\n"):
            body = body[5:]
        elif body.startswith(")]}'"):
            body = body[4:].lstrip("\r\n")

        data = json.loads(body)
        proxy_url = str(data.get("url") or "").strip().rstrip("/")
        proxy_tok = str(data.get("token") or "").strip()
        expires_in = float(data.get("tokenExpiresInSeconds") or 3600)
        if not proxy_url or not proxy_tok:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": f"Phản hồi runtime-proxy-token thiếu url/token: {data}",
                    }
                )
            )
            return 1

        print(
            json.dumps(
                {
                    "ok": True,
                    "endpoint": endpoint,
                    "url": proxy_url,
                    "token": proxy_tok,
                    "expires_in": expires_in,
                },
                ensure_ascii=False,
            )
        )
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
