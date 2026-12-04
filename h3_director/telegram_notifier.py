"""Non-blocking Telegram Bot notifier for MiniMax H3 Director."""

from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
import threading
from typing import Any, Callable

import requests


@dataclasses.dataclass
class TelegramConfig:
    """Persistent configuration for Telegram Bot notifications."""

    enabled: bool = True
    bot_token: str = ""
    chat_id: str = ""
    bot_username: str = ""
    notify_on_done: bool = True
    notify_on_error: bool = True


class TelegramNotifier:
    """Thread-safe, non-blocking Telegram Bot API client."""

    def __init__(
        self,
        project_root: pathlib.Path,
        api_base: str = "https://api.telegram.org",
    ) -> None:
        self.config_path = pathlib.Path(project_root) / ".cache" / "telegram_config.json"
        self.api_base = api_base.rstrip("/")
        self._lock = threading.RLock()
        self.config = self.load_config()

    def load_config(self) -> TelegramConfig:
        """Load configuration from `.cache/telegram_config.json`, falling back safely."""
        with self._lock:
            if not self.config_path.is_file():
                return TelegramConfig()
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    return TelegramConfig()
            except Exception:
                return TelegramConfig()

            valid_fields = {f.name for f in dataclasses.fields(TelegramConfig)}
            filtered = {k: v for k, v in raw.items() if k in valid_fields}
            cfg = TelegramConfig(**filtered)
            cfg.bot_token = str(cfg.bot_token or "").strip()
            cfg.chat_id = str(cfg.chat_id or "").strip()
            cfg.bot_username = str(cfg.bot_username or "").strip().lstrip("@")
            cfg.enabled = bool(cfg.enabled)
            cfg.notify_on_done = bool(cfg.notify_on_done)
            cfg.notify_on_error = bool(cfg.notify_on_error)
            return cfg

    def save_config(self, cfg: TelegramConfig | None = None) -> None:
        """Persist configuration to `.cache/telegram_config.json`."""
        with self._lock:
            target = cfg if cfg is not None else self.config
            self.config = target
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            data = dataclasses.asdict(target)
            tmp_path = self.config_path.with_suffix(".tmp")
            tmp_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tmp_path.replace(self.config_path)

    def update_config(self, save: bool = True, **kwargs: Any) -> TelegramConfig:
        """Update config fields cleanly, stripping string credentials."""
        with self._lock:
            valid_fields = {f.name for f in dataclasses.fields(TelegramConfig)}
            for key, value in kwargs.items():
                if key not in valid_fields:
                    continue
                if key in ("bot_token", "chat_id"):
                    value = str(value or "").strip()
                elif key == "bot_username":
                    value = str(value or "").strip().lstrip("@")
                elif key in ("enabled", "notify_on_done", "notify_on_error"):
                    value = bool(value)
                setattr(self.config, key, value)
            if save:
                self.save_config(self.config)
            return self.config

    def _api_url(self, method: str) -> str:
        with self._lock:
            token = self.config.bot_token.strip()
        return f"{self.api_base}/bot{token}/{method}"

    def get_me(self, timeout: float = 8.0) -> tuple[bool, str]:
        """Verify bot token via `getMe` and cache bot username."""
        with self._lock:
            token = self.config.bot_token.strip()
        if not token:
            return False, "Chưa nhập Bot Token."
        try:
            resp = requests.get(self._api_url("getMe"), timeout=timeout)
            payload = resp.json()
            if not payload.get("ok"):
                desc = payload.get("description") or f"HTTP {resp.status_code}"
                return False, f"Telegram API lỗi: {desc}"
            result = payload.get("result") or {}
            username = str(result.get("username") or "").strip().lstrip("@")
            if username:
                self.update_config(save=True, bot_username=username)
                return True, f"@{username}"
            return True, str(result.get("first_name") or "OK")
        except Exception as exc:
            return False, f"Lỗi kết nối Telegram: {exc}"

    @staticmethod
    def _extract_chat(update: dict[str, Any]) -> dict[str, Any] | None:
        for key in ("message", "edited_message", "channel_post", "my_chat_member"):
            block = update.get(key)
            if isinstance(block, dict) and isinstance(block.get("chat"), dict):
                return block["chat"]
        cb = update.get("callback_query")
        if isinstance(cb, dict):
            msg = cb.get("message")
            if isinstance(msg, dict) and isinstance(msg.get("chat"), dict):
                return msg["chat"]
        return None

    def detect_chat_id(self, timeout: float = 8.0) -> tuple[str | None, str]:
        """Query `getUpdates` to auto-detect the most recent chat_id."""
        with self._lock:
            token = self.config.bot_token.strip()
            bot_user = self.config.bot_username.strip().lstrip("@")
        if not token:
            return None, "Chưa nhập Bot Token."

        try:
            resp = requests.get(
                self._api_url("getUpdates"),
                params={"offset": -20, "limit": 20},
                timeout=timeout,
            )
            payload = resp.json()
            if not payload.get("ok"):
                desc = payload.get("description") or f"HTTP {resp.status_code}"
                return None, f"Telegram API lỗi: {desc}"

            updates = payload.get("result") or []
            for upd in reversed(updates):
                if not isinstance(upd, dict):
                    continue
                chat = self._extract_chat(upd)
                if chat and chat.get("id") is not None:
                    chat_id = str(chat["id"])
                    parts = [
                        str(chat.get("title") or "").strip(),
                        str(chat.get("first_name") or "").strip(),
                        str(chat.get("last_name") or "").strip(),
                    ]
                    name = " ".join(p for p in parts if p)
                    uname = str(chat.get("username") or "").strip()
                    label = name or (f"@{uname}" if uname else str(chat.get("type") or "chat"))
                    if uname and name:
                        label = f"{name} (@{uname})"
                    self.update_config(save=True, chat_id=chat_id)
                    return chat_id, f"Đã tìm thấy Chat ID: {chat_id} ({label})"

            # Check if a webhook is blocking getUpdates
            wh_url = ""
            try:
                wh_resp = requests.get(self._api_url("getWebhookInfo"), timeout=min(timeout, 5.0))
                wh_json = wh_resp.json()
                if wh_json.get("ok"):
                    wh_url = str((wh_json.get("result") or {}).get("url") or "").strip()
            except Exception:
                pass

            if wh_url:
                return (
                    None,
                    f"Bot đang bật Webhook ({wh_url}) nên getUpdates không lấy được tin nhắn mới. "
                    "Hãy nhập Chat ID thủ công (lấy từ @userinfobot).",
                )

            bot_hint = f"@{bot_user}" if bot_user else "bot"
            return (
                None,
                f"Chưa thấy tin nhắn mới gửi tới {bot_hint}. "
                f"Hãy mở Telegram nhắn '/start' hoặc 'hi' cho {bot_hint} rồi bấm 'Tự dò Chat ID' lại "
                "(hoặc dán Chat ID lấy từ @userinfobot).",
            )
        except Exception as exc:
            return None, f"Lỗi kết nối Telegram: {exc}"

    def send_message(
        self,
        text: str,
        timeout: float = 10.0,
        force: bool = False,
    ) -> tuple[bool, str]:
        """Send a plain-text message via Telegram Bot API. Never raises."""
        with self._lock:
            cfg = dataclasses.replace(self.config)

        if not force and not cfg.enabled:
            return False, "Thông báo Telegram đang tắt."
        if not cfg.bot_token:
            return False, "Chưa cấu hình Bot Token."

        chat_id = cfg.chat_id
        if not chat_id:
            detected, detect_msg = self.detect_chat_id(timeout=min(timeout, 6.0))
            if not detected:
                return False, detect_msg
            chat_id = detected

        body = str(text or "").strip()
        if not body:
            return False, "Nội dung tin nhắn trống."
        if len(body) > 4000:
            body = body[:3997] + "..."

        try:
            resp = requests.post(
                self._api_url("sendMessage"),
                json={
                    "chat_id": chat_id,
                    "text": body,
                    "disable_web_page_preview": True,
                },
                timeout=timeout,
            )
            payload = resp.json()
            if payload.get("ok"):
                return True, "Đã gửi thông báo Telegram."
            desc = payload.get("description") or f"HTTP {resp.status_code}"
            return False, f"Telegram API lỗi: {desc}"
        except Exception as exc:
            return False, f"Lỗi gửi Telegram: {exc}"

    def send_async(
        self,
        text: str,
        on_result: Callable[[bool, str], None] | None = None,
        force: bool = False,
    ) -> threading.Thread:
        """Dispatch `send_message` on a background daemon thread."""

        def _worker() -> None:
            ok, msg = self.send_message(text, force=force)
            if on_result is not None:
                try:
                    on_result(ok, msg)
                except Exception:
                    pass

        th = threading.Thread(target=_worker, daemon=True)
        th.start()
        return th

    def notify_complete(
        self,
        title: str,
        details: str = "",
        project_name: str = "",
        on_log: Callable[[str], None] | None = None,
    ) -> threading.Thread | None:
        """Send a completion notification asynchronously if enabled."""
        with self._lock:
            if (
                not self.config.enabled
                or not self.config.notify_on_done
                or not self.config.bot_token.strip()
            ):
                return None

        now_str = datetime.datetime.now().strftime("%H:%M:%S %d/%m/%Y")
        lines = [f"✅ [H3 Director] Hoàn thành: {title}"]
        if project_name:
            lines.append(f"📁 Dự án: {project_name}")
        lines.append(f"🕒 Thời điểm: {now_str}")
        if details.strip():
            lines.append(details.strip())

        def _cb(ok: bool, msg: str) -> None:
            if on_log:
                if ok:
                    on_log("[Telegram] Đã gửi thông báo hoàn thành.")
                else:
                    on_log(f"[Telegram] Không gửi được thông báo: {msg}")

        return self.send_async("\n".join(lines), on_result=_cb)

    def notify_error(
        self,
        title: str,
        error_msg: str,
        details: str = "",
        project_name: str = "",
        on_log: Callable[[str], None] | None = None,
    ) -> threading.Thread | None:
        """Send an error-stop notification asynchronously if enabled."""
        with self._lock:
            if (
                not self.config.enabled
                or not self.config.notify_on_error
                or not self.config.bot_token.strip()
            ):
                return None

        now_str = datetime.datetime.now().strftime("%H:%M:%S %d/%m/%Y")
        lines = [f"🚨 [H3 Director] LỖI DỪNG TÁC VỤ: {title}"]
        if project_name:
            lines.append(f"📁 Dự án: {project_name}")
        lines.append(f"🕒 Thời điểm: {now_str}")
        if details.strip():
            lines.append(details.strip())
        err_clean = str(error_msg or "").strip()[:1500]
        if err_clean:
            lines.append(f"❌ Chi tiết lỗi:\n{err_clean}")

        def _cb(ok: bool, msg: str) -> None:
            if on_log:
                if ok:
                    on_log("[Telegram] Đã gửi cảnh báo lỗi.")
                else:
                    on_log(f"[Telegram] Không gửi được cảnh báo lỗi: {msg}")

        return self.send_async("\n".join(lines), on_result=_cb)
