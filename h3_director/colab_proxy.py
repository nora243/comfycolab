"""Local HTTP & WebSocket reverse proxy to Google Colab's direct runtime-proxy-token URL."""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from typing import Callable

import aiohttp
from aiohttp import WSMsgType, web

_HOP_BY_HOP_REQ = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
    }
)

_HOP_BY_HOP_RESP = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
    }
)


class LocalColabProxy:
    """Forwards `http://127.0.0.1:<local_port>` directly to Colab port-8188 proxy URL with token auth."""

    def __init__(
        self,
        local_port: int,
        upstream_url: str,
        token: str,
        expires_in: float = 3600.0,
        token_refresher: Callable[[], tuple[str, str, float]] | None = None,
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        self.local_port = int(local_port)
        self._upstream_url = upstream_url.rstrip("/")
        self._token = token
        self._expires_at = time.monotonic() + max(60.0, float(expires_in))
        self._token_refresher = token_refresher
        self._on_log = on_log

        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._runner: web.AppRunner | None = None
        self._client_session: aiohttp.ClientSession | None = None
        self._refresh_lock: asyncio.Lock | None = None
        self._ready_ev = threading.Event()
        self._start_err: BaseException | None = None
        self._stopped = False

    def start(self, timeout: float = 10.0) -> str:
        """Start the background proxy server and return its `http://127.0.0.1:<port>` URL."""
        self._ready_ev.clear()
        self._start_err = None
        self._stopped = False

        def _thread_main() -> None:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop
            try:
                loop.run_until_complete(self._async_start())
            except BaseException as exc:
                self._start_err = exc
                self._ready_ev.set()
                try:
                    loop.close()
                except Exception:
                    pass
                return

            self._ready_ev.set()
            try:
                loop.run_forever()
            finally:
                try:
                    loop.run_until_complete(self._async_shutdown())
                except Exception:
                    pass
                try:
                    loop.close()
                except Exception:
                    pass

        self._thread = threading.Thread(target=_thread_main, daemon=True)
        self._thread.start()
        if not self._ready_ev.wait(timeout=timeout):
            self.stop()
            raise TimeoutError(f"Quá thời gian khởi động LocalColabProxy trên cổng {self.local_port}.")
        if self._start_err is not None:
            raise RuntimeError(f"Không khởi động được LocalColabProxy: {self._start_err}") from self._start_err
        return f"http://127.0.0.1:{self.local_port}"

    def stop(self) -> None:
        """Shut down the proxy server and wait briefly for its worker thread."""
        if self._stopped:
            return
        self._stopped = True
        loop = self._loop
        if loop and loop.is_running():
            loop.call_soon_threadsafe(loop.stop)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)

    async def _async_start(self) -> None:
        self._refresh_lock = asyncio.Lock()
        timeout_cfg = aiohttp.ClientTimeout(total=None, sock_connect=10.0, sock_read=300.0)
        connector = aiohttp.TCPConnector(limit=64, family=socket.AF_INET, keepalive_timeout=30.0)
        self._client_session = aiohttp.ClientSession(
            timeout=timeout_cfg,
            connector=connector,
            auto_decompress=False,
        )
        app = web.Application(client_max_size=0)
        app.router.add_route("*", "/{tail:.*}", self._dispatch)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", self.local_port)
        await site.start()

    async def _async_shutdown(self) -> None:
        if self._client_session is not None and not self._client_session.closed:
            await self._client_session.close()
        if self._runner is not None:
            await self._runner.cleanup()

    async def _ensure_fresh_token(self, force: bool = False) -> tuple[str, str]:
        assert self._refresh_lock is not None
        if self._stopped or self._token_refresher is None:
            return self._upstream_url, self._token
        if not force and time.monotonic() < (self._expires_at - 300.0):
            return self._upstream_url, self._token

        async with self._refresh_lock:
            if self._stopped:
                return self._upstream_url, self._token
            if not force and time.monotonic() < (self._expires_at - 300.0):
                return self._upstream_url, self._token
            loop = asyncio.get_running_loop()
            new_url, new_tok, new_exp = await loop.run_in_executor(None, self._token_refresher)
            if self._stopped:
                return self._upstream_url, self._token
            self._upstream_url = new_url.rstrip("/")
            self._token = new_tok
            self._expires_at = time.monotonic() + max(60.0, float(new_exp))
            if self._on_log:
                self._on_log("[ColabProxy] Đã tự động làm mới runtime-proxy token.")
            return self._upstream_url, self._token

    async def _dispatch(self, request: web.Request) -> web.StreamResponse:
        if request.headers.get("Upgrade", "").lower() == "websocket":
            return await self._handle_ws(request)
        return await self._handle_http(request)

    async def _handle_ws(self, request: web.Request) -> web.StreamResponse:
        assert self._client_session is not None
        try:
            upstream_url, token = await self._ensure_fresh_token(force=False)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            return web.Response(status=502, text=f"Colab Proxy token error: {exc}")
        ws_base = (
            upstream_url.replace("https://", "wss://", 1)
            if upstream_url.startswith("https://")
            else upstream_url.replace("http://", "ws://", 1)
        )
        target_ws = f"{ws_base}{request.rel_url.path_qs}"
        headers = {
            "X-Colab-Runtime-Proxy-Token": token,
            "X-Colab-Client-Agent": "colab-cli",
        }

        try:
            up_ws = await self._client_session.ws_connect(
                target_ws,
                headers=headers,
                max_msg_size=0,
                heartbeat=25.0,
            )
        except aiohttp.WSServerHandshakeError as exc:
            if exc.status in (401, 403) and self._token_refresher is not None:
                try:
                    upstream_url, token = await self._ensure_fresh_token(force=True)
                except asyncio.CancelledError:
                    raise
                except Exception as ref_exc:
                    return web.Response(status=502, text=f"Colab Proxy token error: {ref_exc}")
                ws_base = (
                    upstream_url.replace("https://", "wss://", 1)
                    if upstream_url.startswith("https://")
                    else upstream_url.replace("http://", "ws://", 1)
                )
                target_ws = f"{ws_base}{request.rel_url.path_qs}"
                headers["X-Colab-Runtime-Proxy-Token"] = token
                try:
                    up_ws = await self._client_session.ws_connect(
                        target_ws,
                        headers=headers,
                        max_msg_size=0,
                        heartbeat=25.0,
                    )
                except Exception as retry_exc:
                    return web.Response(status=502, text=f"Colab WebSocket upstream error: {retry_exc}")
            else:
                return web.Response(status=exc.status or 502, text=str(exc))
        except Exception as exc:
            return web.Response(status=502, text=f"Colab WebSocket upstream error: {exc}")

        down_ws = web.WebSocketResponse(max_msg_size=0, heartbeat=25.0)
        await down_ws.prepare(request)

        async def _up_to_down() -> None:
            async for msg in up_ws:
                if msg.type == WSMsgType.TEXT:
                    await down_ws.send_str(msg.data)
                elif msg.type == WSMsgType.BINARY:
                    await down_ws.send_bytes(msg.data)
                elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED):
                    break

        async def _down_to_up() -> None:
            async for msg in down_ws:
                if msg.type == WSMsgType.TEXT:
                    await up_ws.send_str(msg.data)
                elif msg.type == WSMsgType.BINARY:
                    await up_ws.send_bytes(msg.data)
                elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED):
                    break

        t1 = asyncio.create_task(_up_to_down())
        t2 = asyncio.create_task(_down_to_up())
        try:
            _done, pending = await asyncio.wait([t1, t2], return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
        finally:
            await up_ws.close()
            if not down_ws.closed:
                await down_ws.close()
        return down_ws

    async def _handle_http(self, request: web.Request) -> web.StreamResponse:
        assert self._client_session is not None
        body = await request.read()
        fwd_headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in _HOP_BY_HOP_REQ
        }

        force_refresh = False
        for attempt in range(2):
            if self._stopped:
                return web.Response(status=503, text="LocalColabProxy stopped.")
            try:
                upstream_url, token = await self._ensure_fresh_token(force=force_refresh)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if attempt == 0 and not self._stopped:
                    force_refresh = False
                    continue
                return web.Response(status=502, text=f"Colab Proxy token error: {exc}")
            force_refresh = False
            req_headers = dict(fwd_headers)
            req_headers["X-Colab-Runtime-Proxy-Token"] = token
            req_headers["X-Colab-Client-Agent"] = "colab-cli"
            target_url = f"{upstream_url}{request.rel_url.path_qs}"

            try:
                async with self._client_session.request(
                    request.method,
                    target_url,
                    headers=req_headers,
                    data=body if body else None,
                    allow_redirects=False,
                ) as up_resp:
                    if (
                        attempt == 0
                        and up_resp.status in (401, 403)
                        and self._token_refresher is not None
                        and not self._stopped
                    ):
                        await up_resp.release()
                        force_refresh = True
                        continue

                    resp_headers = {
                        k: v
                        for k, v in up_resp.headers.items()
                        if k.lower() not in _HOP_BY_HOP_RESP
                    }
                    out_resp = web.StreamResponse(status=up_resp.status, headers=resp_headers)
                    await out_resp.prepare(request)
                    async for chunk in up_resp.content.iter_chunked(65536):
                        await out_resp.write(chunk)
                    await out_resp.write_eof()
                    return out_resp
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if attempt == 0 and not self._stopped:
                    continue
                return web.Response(status=502, text=f"Colab Proxy upstream error: {exc}")

        return web.Response(status=502, text="Colab Proxy upstream failed.")
