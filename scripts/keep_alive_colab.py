#!/usr/bin/env python3
"""Keep Google Colab sessions alive via Tunnel Frontend pings or a persistent Jupyter Kernel daemon."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import sys
import threading
import time
from typing import Any


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def _usage_error(msg: str) -> int:
    _emit({"ok": False, "gone": False, "status": 0, "error": msg})
    return 2


def _parse_args(argv: list[str]) -> argparse.Namespace | None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--daemon", action="store_true")
    parser.add_argument("--interval", type=float, default=180.0)
    parser.add_argument("--token-refresh", type=float, default=2400.0)
    parser.add_argument("positional", nargs="*")
    ns = parser.parse_args(argv)
    if len(ns.positional) < 3:
        return None
    return ns


def _init_colab_state(auth_mode: str, sessions_arg: str) -> None:
    from colab_cli.auth import AuthProvider
    from colab_cli.common import state

    state.auth_provider = AuthProvider.ADC if auth_mode == "adc" else AuthProvider.OAUTH2
    if sessions_arg:
        state.config_path = os.path.abspath(sessions_arg)


def _send_tfe_ping(endpoint: str) -> tuple[bool, int, str]:
    from colab_cli.client import COLAB_CLIENT_AGENT_HEADER
    from colab_cli.common import state

    try:
        resp = state.client.session.get(
            f"https://colab.research.google.com/tun/m/{endpoint}/keep-alive/",
            params={"authuser": "0"},
            headers={
                "Accept": "application/json",
                "X-Colab-Tunnel": "Google",
                COLAB_CLIENT_AGENT_HEADER["key"]: COLAB_CLIENT_AGENT_HEADER["value"],
            },
            timeout=15,
        )
        if resp.ok:
            return True, resp.status_code, ""
        return False, resp.status_code, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except Exception as exc:
        return False, 0, str(exc)


def _run_single_shot(auth_mode: str, sessions_arg: str, session_name: str) -> int:
    try:
        from colab_cli.common import state

        _init_colab_state(auth_mode, sessions_arg)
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
            _emit(
                {
                    "ok": False,
                    "gone": True,
                    "status": 404,
                    "error": f"Không tìm thấy endpoint Colab đang chạy cho phiên '{session_name}'.",
                }
            )
            return 1

        ok, status_code, err = _send_tfe_ping(endpoint)
        if ok:
            _emit({"ok": True, "gone": False, "status": status_code, "endpoint": endpoint})
            return 0

        gone = status_code in (404, 410)
        _emit(
            {
                "ok": False,
                "gone": gone,
                "status": status_code,
                "endpoint": endpoint,
                "error": err,
            }
        )
        return 1
    except Exception as exc:
        _emit({"ok": False, "gone": False, "status": 0, "error": str(exc)})
        return 1


def _watch_parent_stdin(stop_ev: threading.Event) -> None:
    def _reader() -> None:
        try:
            while not stop_ev.is_set():
                chunk = sys.stdin.read(1)
                if chunk == "":
                    break
        except Exception:
            pass
        finally:
            stop_ev.set()

    th = threading.Thread(target=_reader, daemon=True, name="stdin-eof-watcher")
    th.start()


def _is_ws_ready(rt: Any) -> bool:
    try:
        kc = getattr(rt, "_kernel_client", None)
        if kc is None:
            return False
        return bool(kc._manager.client.connection_ready.is_set())
    except Exception:
        return False


def _stop_runtime_safe(rt: Any) -> None:
    if rt is not None:
        try:
            rt.stop(shutdown_kernel=False)
        except Exception:
            pass


def _run_daemon(
    auth_mode: str,
    sessions_arg: str,
    session_name: str,
    heartbeat_interval_sec: float,
    token_refresh_sec: float,
) -> int:
    stop_ev = threading.Event()
    _watch_parent_stdin(stop_ev)

    try:
        from colab_cli.common import state
        from colab_cli.runtime import ColabRuntime
        from colab_cli.utils import is_terminal_error
    except Exception as exc:
        _emit({"event": "error", "error": f"Không import được colab_cli: {exc}"})
        return 1

    _init_colab_state(auth_mode, sessions_arg)
    heartbeat_interval_sec = max(5.0, float(heartbeat_interval_sec))
    token_refresh_sec = max(30.0, float(token_refresh_sec))

    def _load_or_refresh_session(force_refresh: bool = False) -> tuple[Any, bool]:
        s = state.store.get(session_name)
        if s is None:
            assignments = state.client.list_assignments()
            if not assignments:
                return None, True
            return None, True

        needs_refresh = force_refresh or not s.token or not s.url or not s.token_expires_at
        if not needs_refresh and s.token_expires_at is not None:
            exp = s.token_expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp - datetime.now(timezone.utc) <= timedelta(minutes=10):
                needs_refresh = True

        if needs_refresh:
            assignments = state.client.list_assignments()
            by_ep = {a.endpoint: a for a in assignments}
            if s.endpoint not in by_ep:
                return None, True
            info = by_ep[s.endpoint].runtime_proxy_info
            s.url = info.url
            s.token = info.token
            s.token_expires_at = info.expires_at()
            state.store.add(s)

        return s, False

    def _connect_runtime(s: Any) -> Any:
        def on_started(kid: str) -> None:
            if kid and s.kernel_id != kid:
                s.kernel_id = kid
                state.store.add(s)

        def on_sess_started(sid: str) -> None:
            if sid and s.session_id != sid:
                s.session_id = sid
                state.store.add(s)

        rt = ColabRuntime(
            s.url,
            s.token,
            kernel_id=s.kernel_id,
            session_id=s.session_id,
            on_kernel_started=on_started,
            on_session_started=on_sess_started,
        )
        rt.execute_code("_h3_ka_ts = __import__('time').time()", timeout=25.0)
        return rt

    runtime = None
    try:
        s, gone = _load_or_refresh_session(force_refresh=False)
        if gone or s is None:
            _emit(
                {
                    "event": "gone",
                    "endpoint": s.endpoint if s else "",
                    "error": f"Không tìm thấy phiên Colab '{session_name}' trên server.",
                }
            )
            return 1

        try:
            runtime = _connect_runtime(s)
        except Exception as first_exc:
            _stop_runtime_safe(runtime)
            runtime = None
            s, gone = _load_or_refresh_session(force_refresh=True)
            if gone or s is None:
                _emit(
                    {
                        "event": "gone",
                        "endpoint": "",
                        "error": f"Phiên Colab '{session_name}' đã kết thúc: {first_exc}",
                    }
                )
                return 1
            runtime = _connect_runtime(s)

        _emit(
            {
                "event": "connected",
                "endpoint": s.endpoint,
                "kernel_id": getattr(runtime, "kernel_id", "") or "",
            }
        )
        _send_tfe_ping(s.endpoint)

        last_heartbeat = time.monotonic()
        last_token_refresh = time.monotonic()
        consecutive_errors = 0

        while not stop_ev.is_set():
            if stop_ev.wait(timeout=5.0):
                break

            now = time.monotonic()
            exp_soon = False
            if s.token_expires_at is not None:
                exp = s.token_expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                exp_soon = (exp - datetime.now(timezone.utc)) <= timedelta(minutes=10)

            need_reconnect = (
                (now - last_token_refresh) >= token_refresh_sec
                or exp_soon
                or not _is_ws_ready(runtime)
            )
            if need_reconnect:
                _stop_runtime_safe(runtime)
                runtime = None
                try:
                    s, gone = _load_or_refresh_session(force_refresh=True)
                    if gone or s is None:
                        _emit(
                            {
                                "event": "gone",
                                "endpoint": "",
                                "error": "Phiên Colab đã kết thúc trên server.",
                            }
                        )
                        return 1
                    runtime = _connect_runtime(s)
                    last_token_refresh = time.monotonic()
                    last_heartbeat = last_token_refresh
                    consecutive_errors = 0
                    _emit(
                        {
                            "event": "reconnected",
                            "endpoint": s.endpoint,
                            "kernel_id": getattr(runtime, "kernel_id", "") or "",
                        }
                    )
                except Exception as exc:
                    consecutive_errors += 1
                    _emit({"event": "error", "error": str(exc)})
                    if consecutive_errors >= 5 or is_terminal_error(exc):
                        try:
                            _, gone2 = _load_or_refresh_session(force_refresh=True)
                        except Exception:
                            gone2 = False
                        if gone2:
                            _emit({"event": "gone", "endpoint": s.endpoint, "error": str(exc)})
                            return 1
                    if stop_ev.wait(timeout=min(30.0, 5.0 * consecutive_errors)):
                        break
                continue

            if (now - last_heartbeat) >= heartbeat_interval_sec:
                try:
                    runtime.execute_code("_h3_ka_ts = __import__('time').time()", timeout=25.0)
                    _send_tfe_ping(s.endpoint)
                    last_heartbeat = time.monotonic()
                    consecutive_errors = 0
                    _emit({"event": "heartbeat", "ok": True, "endpoint": s.endpoint})
                except Exception as exc:
                    _stop_runtime_safe(runtime)
                    runtime = None
                    try:
                        s_refreshed, gone = _load_or_refresh_session(force_refresh=True)
                        if gone or s_refreshed is None:
                            _emit(
                                {
                                    "event": "gone",
                                    "endpoint": s.endpoint,
                                    "error": str(exc),
                                }
                            )
                            return 1
                        s = s_refreshed
                        runtime = _connect_runtime(s)
                        last_token_refresh = time.monotonic()
                        last_heartbeat = last_token_refresh
                        consecutive_errors = 0
                        _emit(
                            {
                                "event": "reconnected",
                                "endpoint": s.endpoint,
                                "kernel_id": getattr(runtime, "kernel_id", "") or "",
                            }
                        )
                    except Exception as rec_exc:
                        consecutive_errors += 1
                        _emit({"event": "error", "error": str(rec_exc)})
                        if consecutive_errors >= 5 or is_terminal_error(rec_exc):
                            try:
                                _, gone2 = _load_or_refresh_session(force_refresh=True)
                            except Exception:
                                gone2 = False
                            if gone2:
                                _emit(
                                    {
                                        "event": "gone",
                                        "endpoint": s.endpoint,
                                        "error": str(rec_exc),
                                    }
                                )
                                return 1
                        if stop_ev.wait(timeout=min(30.0, 5.0 * consecutive_errors)):
                            break

        return 0
    except Exception as exc:
        _emit({"event": "error", "error": str(exc)})
        return 1
    finally:
        _stop_runtime_safe(runtime)


def main() -> int:
    ns = _parse_args(sys.argv[1:])
    if ns is None:
        return _usage_error(
            "Usage: keep_alive_colab.py [--daemon] <oauth2|adc> <sessions_json> <session_name> [--interval 180] [--token-refresh 2400]"
        )

    auth_mode = ns.positional[0].strip().lower()
    sessions_arg = ns.positional[1].strip()
    session_name = ns.positional[2].strip()

    if ns.daemon:
        return _run_daemon(
            auth_mode=auth_mode,
            sessions_arg=sessions_arg,
            session_name=session_name,
            heartbeat_interval_sec=ns.interval,
            token_refresh_sec=ns.token_refresh,
        )
    return _run_single_shot(auth_mode=auth_mode, sessions_arg=sessions_arg, session_name=session_name)


if __name__ == "__main__":
    raise SystemExit(main())
