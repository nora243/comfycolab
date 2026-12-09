"""Multi-profile Google Colab & ComfyUI connection lifecycle manager."""

from __future__ import annotations

import dataclasses
import json
import math
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import sysconfig
import threading
import time
from typing import Any, Callable

from .colab_proxy import LocalColabProxy
from .comfy_client import ComfyClient, ServerCapabilities

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GPU_TIERS = ("AUTO", "G4", "A100", "L4")
GPU_AUTO_ORDER = ("G4", "L4", "A100")


@dataclasses.dataclass
class ConnectionProfile:
    """Saved connection profile for a Colab account or direct ComfyUI endpoint."""

    id: str
    name: str
    kind: str = "colab_adc"  # "colab_default" | "colab_adc" | "custom_url"
    gpu_choice: str = "AUTO"  # "AUTO" | "G4" | "A100" | "L4"
    preferred_port: int = 8188
    custom_url: str = ""
    email: str = ""

    def cache_dir(self, project_root: pathlib.Path) -> pathlib.Path:
        if self.kind == "colab_default":
            return project_root / ".cache"
        return project_root / ".cache" / self.id

    @property
    def session_name(self) -> str:
        if self.kind == "colab_default":
            return "comfy-h3"
        return f"comfy-h3-{self.id}"

    @property
    def ssh_host(self) -> str:
        if self.kind == "colab_default":
            return "colab-h3"
        return f"colab-h3-{self.id}"

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ConnectionProfile":
        return cls(
            id=str(raw["id"]),
            name=str(raw.get("name") or raw["id"]),
            kind=str(raw.get("kind") or "colab_adc"),
            gpu_choice=str(raw.get("gpu_choice") or "AUTO"),
            preferred_port=int(raw.get("preferred_port") or 8188),
            custom_url=str(raw.get("custom_url") or ""),
            email=str(raw.get("email") or ""),
        )


@dataclasses.dataclass
class ProfileRuntime:
    """Live runtime state of a connection profile."""

    profile_id: str
    status: str = "offline"  # "offline" | "connecting" | "ready" | "busy" | "stopping" | "error"
    url: str = ""
    gpu_name: str = ""
    vram_gb: float = 0.0
    current_task: str = ""
    last_error: str = ""
    client: ComfyClient | None = None
    caps: ServerCapabilities | None = None
    ssh_proc: subprocess.Popen | None = None
    proxy_server: LocalColabProxy | None = None
    connect_attempts: int = 0
    compute_units: float | None = None
    usage_rate_hourly: float | None = None
    active_assignments: int | None = None
    usage_updated_at: str = ""
    keepalive_stop: threading.Event | None = None
    keepalive_proc: subprocess.Popen | None = None
    keepalive_thread: threading.Thread | None = None


def resolve_colab_exe() -> pathlib.Path | None:
    """Locate `colab.exe` on Windows."""
    found = shutil.which("colab")
    if found:
        return pathlib.Path(found)

    home = pathlib.Path.home()
    appdata = pathlib.Path(os.environ.get("APPDATA", ""))
    localapp = pathlib.Path(os.environ.get("LOCALAPPDATA", ""))
    candidates: list[pathlib.Path] = [
        home / ".local" / "bin" / "colab.exe",
        appdata / "uv" / "tools" / "google-colab-cli" / "Scripts" / "colab.exe",
        localapp / "uv" / "tools" / "google-colab-cli" / "Scripts" / "colab.exe",
    ]
    for base in (appdata / "Python", localapp / "Programs" / "Python"):
        if base.is_dir():
            for p in base.glob("Python*/Scripts/colab.exe"):
                candidates.append(p)
    for scheme in ("nt_user", None):
        try:
            sp = sysconfig.get_path("scripts", scheme) if scheme else sysconfig.get_path("scripts")
            if sp:
                candidates.append(pathlib.Path(sp) / "colab.exe")
        except Exception:
            pass

    for c in candidates:
        if c.is_file():
            return c
    return None


_CACHED_COLAB_PYTHON: pathlib.Path | None = None


def resolve_colab_python(colab_exe: pathlib.Path | None = None) -> pathlib.Path | None:
    """Locate the Python interpreter that has `colab_cli`, `google.auth`, and `google_auth_oauthlib`."""
    global _CACHED_COLAB_PYTHON
    if _CACHED_COLAB_PYTHON is not None and _CACHED_COLAB_PYTHON.is_file():
        return _CACHED_COLAB_PYTHON

    appdata = pathlib.Path(os.environ.get("APPDATA", ""))
    localapp = pathlib.Path(os.environ.get("LOCALAPPDATA", ""))
    candidates: list[pathlib.Path] = [
        appdata / "uv" / "tools" / "google-colab-cli" / "Scripts" / "python.exe",
        localapp / "uv" / "tools" / "google-colab-cli" / "Scripts" / "python.exe",
    ]
    if colab_exe:
        exe_dir = colab_exe.parent
        parent_dir = exe_dir.parent
        candidates.extend(
            [
                exe_dir / "python.exe",
                parent_dir / "python.exe",
                parent_dir / "Scripts" / "python.exe",
            ]
        )
    if sys.executable:
        candidates.append(pathlib.Path(sys.executable))

    seen: set[pathlib.Path] = set()
    for py in candidates:
        if not py.is_file():
            continue
        rp = py.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        try:
            proc = subprocess.run(
                [str(py), "-c", "import colab_cli, google.auth, google_auth_oauthlib"],
                capture_output=True,
                timeout=8,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            if proc.returncode == 0:
                _CACHED_COLAB_PYTHON = py
                return py
        except Exception:
            continue
    return None


def ensure_ssh_key() -> pathlib.Path | None:
    """Ensure an SSH private/public keypair exists in ~/.ssh for Colab tunneling."""
    ssh_dir = pathlib.Path.home() / ".ssh"
    for name in ("id_ed25519", "id_ecdsa"):
        priv = ssh_dir / name
        pub = ssh_dir / f"{name}.pub"
        if priv.is_file() and pub.is_file():
            return priv

    keygen = shutil.which("ssh-keygen")
    if not keygen:
        return None
    ssh_dir.mkdir(parents=True, exist_ok=True)
    ed_priv = ssh_dir / "id_ed25519"
    ed_pub = ssh_dir / "id_ed25519.pub"

    if ed_priv.is_file():
        proc = subprocess.run(
            [keygen, "-y", "-f", str(ed_priv)],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            ed_pub.write_text(proc.stdout.strip().splitlines()[0] + "\n", encoding="utf-8")
            if ed_pub.is_file():
                return ed_priv
        return None

    subprocess.run(
        [keygen, "-t", "ed25519", "-N", "", "-f", str(ed_priv), "-q"],
        capture_output=True,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
    if ed_priv.is_file() and ed_pub.is_file():
        return ed_priv
    return None


def get_free_local_port(start_port: int = 8188, excluded: set[int] | None = None) -> int:
    """Find an available localhost TCP port starting from `start_port`."""
    excl = excluded or set()
    for p in range(max(1024, start_port), 8299):
        if p in excl:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    return start_port


def _format_win_arg(val: str) -> str:
    if not val:
        return '""'
    if re.search(r"\s", val):
        return f'"{val}"'
    return val


def _is_fatal_auth_error(output: str) -> bool:
    """Return True if Colab CLI output indicates an unrecoverable auth/credential failure."""
    low = (output or "").lower()
    markers = (
        "invalid_grant",
        "refresherror",
        "not logged in",
        "authentication failed",
        "unauthorized",
        "permission denied",
        "adc_credentials",
    )
    return any(m in low for m in markers)


def _kill_proc_tree(proc: subprocess.Popen) -> None:
    """Terminate a process and all its children (Windows `taskkill /T /F`)."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill.exe", "/T", "/F", "/PID", str(proc.pid)],
                capture_output=True,
                creationflags=CREATE_NO_WINDOW,
                timeout=5,
                check=False,
            )
            return
        except Exception:
            pass
    try:
        proc.terminate()
        proc.wait(timeout=2.0)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


class ColabProfileManager:
    """Manages multi-account Colab profiles, OAuth logins, tunnels, and GPU lifecycles."""

    def __init__(self, project_root: pathlib.Path) -> None:
        self.project_root = pathlib.Path(project_root)
        self.cache_root = self.project_root / ".cache"
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.profiles_path = self.cache_root / "profiles.json"

        self.lock = threading.RLock()
        self._profiles: dict[str, ConnectionProfile] = {}
        self._runtimes: dict[str, ProfileRuntime] = {}
        self._connect_cancels: dict[str, threading.Event] = {}
        self._new_vm_warmup_sec = 4.0
        self._bootstrap_retry_sec = 5.0
        self._load_or_seed_profiles()

    def _load_or_seed_profiles(self) -> None:
        with self.lock:
            if self.profiles_path.is_file():
                try:
                    raw = json.loads(self.profiles_path.read_text(encoding="utf-8"))
                    for item in raw.get("profiles") or []:
                        p = ConnectionProfile.from_dict(item)
                        self._profiles[p.id] = p
                        self._runtimes[p.id] = ProfileRuntime(profile_id=p.id)
                except Exception:
                    self._profiles.clear()
                    self._runtimes.clear()

            if "acc1" not in self._profiles:
                p1 = ConnectionProfile(
                    id="acc1",
                    name="Tài khoản 1 (Mặc định)",
                    kind="colab_default",
                    gpu_choice="AUTO",
                    preferred_port=8188,
                )
                self._profiles["acc1"] = p1
                self._runtimes["acc1"] = ProfileRuntime(profile_id="acc1")

            # Auto-discover legacy acc2 folder if present
            acc2_dir = self.cache_root / "acc2"
            if "acc2" not in self._profiles and (
                acc2_dir.is_dir() or (acc2_dir / "adc_credentials.json").is_file()
            ):
                email2 = ""
                ef = acc2_dir / "account_email.txt"
                if ef.is_file():
                    email2 = ef.read_text(encoding="utf-8", errors="ignore").strip()
                p2 = ConnectionProfile(
                    id="acc2",
                    name=f"Tài khoản 2 ({email2})" if email2 else "Tài khoản 2",
                    kind="colab_adc",
                    gpu_choice="AUTO",
                    preferred_port=8189,
                    email=email2,
                )
                self._profiles["acc2"] = p2
                self._runtimes["acc2"] = ProfileRuntime(profile_id="acc2")

            self._save_profiles_locked()

    def _save_profiles_locked(self) -> None:
        payload = {"profiles": [p.to_dict() for p in self._profiles.values()]}
        self.profiles_path.parent.mkdir(parents=True, exist_ok=True)
        self.profiles_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def list_profiles(self) -> list[ConnectionProfile]:
        with self.lock:
            return [dataclasses.replace(p) for p in self._profiles.values()]

    def get_profile(self, profile_id: str) -> ConnectionProfile | None:
        with self.lock:
            p = self._profiles.get(profile_id)
            return dataclasses.replace(p) if p else None

    def get_runtime(self, profile_id: str) -> ProfileRuntime:
        with self.lock:
            rt = self._runtimes.get(profile_id)
            if rt is None:
                rt = ProfileRuntime(profile_id=profile_id)
                self._runtimes[profile_id] = rt
            return rt

    def list_runtimes(self) -> list[ProfileRuntime]:
        with self.lock:
            return [self.get_runtime(pid) for pid in self._profiles]

    def cancel_connect(self, profile_id: str) -> bool:
        """Signal an active `start_and_connect` loop for `profile_id` to abort."""
        with self.lock:
            ev = self._connect_cancels.get(profile_id)
        if ev is not None:
            ev.set()
            return True
        return False

    def cancel_all_connects(self) -> None:
        """Signal all active GPU connection/retry loops to abort."""
        with self.lock:
            events = list(self._connect_cancels.values())
        for ev in events:
            ev.set()

    def is_authenticated(self, profile_id: str) -> bool:
        p = self.get_profile(profile_id)
        if p is None:
            return False
        if p.kind == "custom_url":
            return True
        if p.kind == "colab_default":
            # Default profile uses user's colab-cli global login
            return True
        cred = p.cache_dir(self.project_root) / "adc_credentials.json"
        return cred.is_file()

    @staticmethod
    def _parse_usage_output(output: str) -> tuple[float | None, float | None, int | None]:
        """Parse balance, hourly rate, and active assignments from `colab usage` output."""
        bal_m = re.search(r"Current balance:\s*([-+]?\d+(?:\.\d+)?)", output or "")
        rate_m = re.search(r"Usage rate:\s*([-+]?\d+(?:\.\d+)?)", output or "")
        cnt_m = re.search(r"Active assignments:\s*(\d+)", output or "")
        balance = float(bal_m.group(1)) if bal_m else None
        rate = float(rate_m.group(1)) if rate_m else None
        active = int(cnt_m.group(1)) if cnt_m else None
        return balance, rate, active

    def fetch_usage(self, profile_id: str, timeout_sec: float = 20.0) -> dict[str, Any]:
        """Query remaining Colab Compute Units and burn rate for `profile_id`."""
        p = self.get_profile(profile_id)
        if not p:
            raise KeyError(f"Profile '{profile_id}' không tồn tại.")
        if p.kind == "custom_url":
            return {
                "supported": False,
                "compute_units": None,
                "usage_rate_hourly": None,
                "active_assignments": None,
                "updated_at": "",
            }
        if p.kind == "colab_adc" and not self.is_authenticated(profile_id):
            raise RuntimeError(f"Profile '{p.name}' chưa đăng nhập Google.")

        colab_exe = resolve_colab_exe()
        if not colab_exe:
            raise RuntimeError("Không tìm thấy colab.exe. Hãy chạy Setup-FirstTime.bat trước.")

        env, global_args = self._colab_env_and_args(p)
        code, out = self._run_colab_cmd(
            colab_exe,
            p,
            ["usage"],
            env,
            global_args,
            timeout_sec=timeout_sec,
        )
        balance, rate, active_n = self._parse_usage_output(out)
        if code != 0 or balance is None:
            raise RuntimeError(
                f"[{p.id}] Không lấy được thông tin đơn vị điện toán.\n{out.strip()}"
            )

        updated_at = time.strftime("%H:%M:%S")
        rt = self.get_runtime(profile_id)
        with self.lock:
            rt.compute_units = balance
            rt.usage_rate_hourly = rate
            rt.active_assignments = active_n
            rt.usage_updated_at = updated_at
        return {
            "supported": True,
            "compute_units": balance,
            "usage_rate_hourly": rate,
            "active_assignments": active_n,
            "updated_at": updated_at,
        }

    def add_profile(
        self,
        name: str,
        kind: str = "colab_adc",
        gpu_choice: str = "AUTO",
        custom_url: str = "",
        preferred_port: int | None = None,
    ) -> ConnectionProfile:
        with self.lock:
            existing_ids = set(self._profiles.keys())
            if kind == "custom_url":
                n = 1
                while f"local_{n}" in existing_ids:
                    n += 1
                pid = f"local_{n}"
            else:
                n = 2
                while f"acc{n}" in existing_ids:
                    n += 1
                pid = f"acc{n}"

            used_ports = {p.preferred_port for p in self._profiles.values()}
            if preferred_port is None:
                port = 8188
                while port in used_ports:
                    port += 1
            else:
                port = int(preferred_port)

            prof = ConnectionProfile(
                id=pid,
                name=name.strip() or pid,
                kind=kind,
                gpu_choice=gpu_choice if gpu_choice in GPU_TIERS else "AUTO",
                preferred_port=port,
                custom_url=custom_url.strip().rstrip("/"),
            )
            if prof.kind != "custom_url":
                prof.cache_dir(self.project_root).mkdir(parents=True, exist_ok=True)
            self._profiles[pid] = prof
            self._runtimes[pid] = ProfileRuntime(profile_id=pid)
            self._save_profiles_locked()
            return dataclasses.replace(prof)

    def update_profile(
        self,
        profile_id: str,
        name: str | None = None,
        gpu_choice: str | None = None,
        custom_url: str | None = None,
        preferred_port: int | None = None,
        email: str | None = None,
    ) -> ConnectionProfile:
        with self.lock:
            p = self._profiles.get(profile_id)
            if not p:
                raise KeyError(f"Profile '{profile_id}' không tồn tại.")
            if name is not None:
                p.name = name.strip() or p.id
            if gpu_choice is not None and gpu_choice in GPU_TIERS:
                p.gpu_choice = gpu_choice
            if custom_url is not None:
                p.custom_url = custom_url.strip().rstrip("/")
            if preferred_port is not None:
                p.preferred_port = int(preferred_port)
            if email is not None:
                p.email = email.strip()
            self._save_profiles_locked()
            return dataclasses.replace(p)

    def delete_profile(self, profile_id: str) -> None:
        if profile_id == "acc1":
            raise ValueError("Không thể xóa Profile mặc định 'acc1'.")
        rt = self.get_runtime(profile_id)
        if rt.status in ("ready", "busy", "connecting"):
            self.disconnect(profile_id, stop_colab_gpu=False)
        with self.lock:
            self._profiles.pop(profile_id, None)
            self._runtimes.pop(profile_id, None)
            self._save_profiles_locked()

    # ------------------------------------------------------------------
    # OAuth Login Process (for colab_adc profiles)
    # ------------------------------------------------------------------
    def start_oauth_login_process(self, profile_id: str) -> tuple[subprocess.Popen, pathlib.Path, pathlib.Path]:
        """Launch `scripts/login_profile.py` interactively so the GUI can drive Google OAuth."""
        p = self.get_profile(profile_id)
        if not p or p.kind != "colab_adc":
            raise ValueError("Chỉ profile loại Colab OAuth (colab_adc) mới cần đăng nhập riêng.")

        colab_exe = resolve_colab_exe()
        colab_py = resolve_colab_python(colab_exe)
        if not colab_py:
            raise RuntimeError(
                "Không tìm thấy Python của google-colab-cli. Hãy chạy Setup-FirstTime.bat trước."
            )
        login_script = self.project_root / "scripts" / "login_profile.py"
        if not login_script.is_file():
            raise FileNotFoundError(f"Thiếu script đăng nhập: {login_script}")

        cdir = p.cache_dir(self.project_root)
        cdir.mkdir(parents=True, exist_ok=True)
        cred_path = cdir / "adc_credentials.json"
        email_path = cdir / "account_email.txt"

        proc = subprocess.Popen(
            [str(colab_py), "-u", str(login_script), str(cred_path), str(email_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="ignore",
            bufsize=1,
            creationflags=CREATE_NO_WINDOW,
        )
        return proc, cred_path, email_path

    # ------------------------------------------------------------------
    # Colab CLI Helpers & Tunnel Management
    # ------------------------------------------------------------------
    def _colab_env_and_args(self, p: ConnectionProfile) -> tuple[dict[str, str], list[str]]:
        env = dict(os.environ)
        cdir = p.cache_dir(self.project_root)
        cdir.mkdir(parents=True, exist_ok=True)
        if p.kind == "colab_adc":
            cred = cdir / "adc_credentials.json"
            if not cred.is_file():
                raise RuntimeError(
                    f"Profile '{p.name}' chưa đăng nhập Google. Hãy bấm 'Đăng nhập Google' trước."
                )
            sess_cfg = cdir / "sessions.json"
            if not sess_cfg.is_file():
                sess_cfg.write_text("{}", encoding="utf-8")
            env["GOOGLE_APPLICATION_CREDENTIALS"] = str(cred)
            return env, ["--auth=adc", "--config", str(sess_cfg)]
        env.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
        return env, []

    def _run_colab_cmd(
        self,
        colab_exe: pathlib.Path,
        p: ConnectionProfile,
        args: list[str],
        env: dict[str, str],
        global_args: list[str],
        extra_env: dict[str, str] | None = None,
        on_line: Callable[[str], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout_sec: float = 1800.0,
    ) -> tuple[int, str]:
        run_env = dict(env)
        if extra_env:
            run_env.update(extra_env)

        cmd = [str(colab_exe), *global_args, *args]
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="ignore",
            bufsize=1,
            env=run_env,
            creationflags=CREATE_NO_WINDOW,
        )
        lines: list[str] = []
        deadline = time.monotonic() + timeout_sec
        state_box: dict[str, float | None] = {"fatal_at": None}

        def _reader() -> None:
            assert proc.stdout is not None
            for line in proc.stdout:
                clean = line.rstrip("\r\n")
                lines.append(clean)
                if "RuntimeError: Connection was lost." in clean and state_box["fatal_at"] is None:
                    state_box["fatal_at"] = time.monotonic()
                if on_line and clean.strip():
                    on_line(clean)

        t = threading.Thread(target=_reader, daemon=True)
        t.start()

        while proc.poll() is None:
            if cancel_event and cancel_event.is_set():
                _kill_proc_tree(proc)
                t.join(timeout=1.5)
                raise InterruptedError("Đã hủy thao tác kết nối.")
            if time.monotonic() > deadline:
                _kill_proc_tree(proc)
                t.join(timeout=1.5)
                raise TimeoutError(f"Quá thời gian chờ lệnh Colab ({timeout_sec}s).")
            fatal_at = state_box["fatal_at"]
            if fatal_at is not None and (time.monotonic() - fatal_at) >= 3.0:
                _kill_proc_tree(proc)
                t.join(timeout=1.5)
                return 1, "\n".join(lines)
            time.sleep(0.3)

        t.join(timeout=2.0)
        return int(proc.returncode or 0), "\n".join(lines)

    def _stop_keepalive(self, rt: ProfileRuntime) -> None:
        ev = rt.keepalive_stop
        proc = rt.keepalive_proc
        th = rt.keepalive_thread
        rt.keepalive_stop = None
        rt.keepalive_proc = None
        rt.keepalive_thread = None
        if ev is not None:
            ev.set()
        if proc is not None:
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
            if proc.poll() is None:
                try:
                    proc.wait(timeout=0.5)
                except Exception:
                    _kill_proc_tree(proc)
        if th is not None and th.is_alive() and th is not threading.current_thread():
            th.join(timeout=0.3)

    def _send_colab_keepalive(self, p: ConnectionProfile, env: dict[str, str]) -> dict[str, Any]:
        """Send one Tunnel Frontend keep-alive ping for `p` via `scripts/keep_alive_colab.py`."""
        colab_exe = resolve_colab_exe()
        colab_py = resolve_colab_python(colab_exe)
        if not colab_py:
            return {
                "ok": False,
                "gone": False,
                "status": 0,
                "error": "Không tìm thấy Python của google-colab-cli để giữ phiên Colab.",
            }
        helper_py = self.project_root / "scripts" / "keep_alive_colab.py"
        if not helper_py.is_file():
            return {
                "ok": False,
                "gone": False,
                "status": 0,
                "error": f"Thiếu helper keep-alive: {helper_py}",
            }

        auth_mode = "adc" if p.kind == "colab_adc" else "oauth2"
        sess_arg = str(p.cache_dir(self.project_root) / "sessions.json") if p.kind == "colab_adc" else ""
        try:
            proc = subprocess.run(
                [str(colab_py), str(helper_py), auth_mode, sess_arg, p.session_name],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                env=env,
                timeout=25,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            raw_out = (proc.stdout or "").strip()
            last_line = raw_out.splitlines()[-1] if raw_out else ""
            payload = json.loads(last_line)
            if isinstance(payload, dict):
                return payload
        except Exception as exc:
            return {"ok": False, "gone": False, "status": 0, "error": str(exc)}
        return {"ok": False, "gone": False, "status": 0, "error": "Phản hồi keep-alive không hợp lệ."}

    def _start_keepalive(
        self,
        p: ConnectionProfile,
        rt: ProfileRuntime,
        on_log: Callable[[str], None] | None = None,
        interval_sec: float = 180.0,
    ) -> None:
        """Start a persistent Jupyter Kernel WebSocket + heartbeat daemon while `rt` is connected."""
        if p.kind == "custom_url":
            return
        self._stop_keepalive(rt)

        colab_exe = resolve_colab_exe()
        colab_py = resolve_colab_python(colab_exe)
        if not colab_py:
            if on_log:
                on_log(
                    f"[{p.id}] Cảnh báo Keep-Alive: không tìm thấy Python của google-colab-cli."
                )
            return
        helper_py = self.project_root / "scripts" / "keep_alive_colab.py"
        if not helper_py.is_file():
            if on_log:
                on_log(f"[{p.id}] Cảnh báo Keep-Alive: thiếu helper {helper_py}.")
            return

        env, _ = self._colab_env_and_args(p)
        auth_mode = "adc" if p.kind == "colab_adc" else "oauth2"
        sess_arg = (
            str(p.cache_dir(self.project_root) / "sessions.json")
            if p.kind == "colab_adc"
            else ""
        )
        stop_ev = threading.Event()
        hb_interval = max(15, int(round(float(interval_sec))))

        def _runner() -> None:
            restarts = 0
            logged_connect = False
            last_err_log = 0.0
            while not stop_ev.is_set():
                with self.lock:
                    alive_status = rt.status in ("ready", "busy")
                if not alive_status:
                    break

                saw_gone = False
                proc: subprocess.Popen | None = None
                try:
                    proc = subprocess.Popen(
                        [
                            str(colab_py),
                            "-u",
                            str(helper_py),
                            "--daemon",
                            auth_mode,
                            sess_arg,
                            p.session_name,
                            "--interval",
                            str(hb_interval),
                        ],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="ignore",
                        bufsize=1,
                        env=env,
                        creationflags=CREATE_NO_WINDOW,
                    )
                    with self.lock:
                        if stop_ev.is_set():
                            try:
                                if proc.stdin is not None:
                                    proc.stdin.close()
                            except Exception:
                                pass
                            _kill_proc_tree(proc)
                            break
                        rt.keepalive_proc = proc

                    assert proc.stdout is not None
                    for raw_line in proc.stdout:
                        if stop_ev.is_set():
                            break
                        line = raw_line.strip()
                        if not line:
                            continue
                        try:
                            msg = json.loads(line)
                        except Exception:
                            continue
                        if not isinstance(msg, dict):
                            continue

                        ev_name = msg.get("event")
                        if ev_name == "connected":
                            restarts = 0
                            if on_log and not logged_connect:
                                logged_connect = True
                                on_log(
                                    f"[{p.id}] Keep-Alive Kernel đã kết nối (giữ phiên Colab liên tục, tránh tự ngắt sau 20 phút)."
                                )
                        elif ev_name == "reconnected":
                            restarts = 0
                            if on_log:
                                on_log(
                                    f"[{p.id}] Keep-Alive Kernel đã làm mới token & kết nối lại."
                                )
                        elif ev_name == "gone":
                            saw_gone = True
                            if on_log:
                                on_log(
                                    f"[{p.id}] Keep-Alive: phiên Colab đã kết thúc trên server ({msg.get('error', '')})."
                                )
                            with self.lock:
                                if rt.status == "ready":
                                    rt.status = "error"
                                    rt.last_error = "Phiên Colab đã ngắt trên server."
                            break
                        elif ev_name == "error":
                            now = time.monotonic()
                            if on_log and (now - last_err_log) >= 60.0:
                                last_err_log = now
                                on_log(
                                    f"[{p.id}] Cảnh báo Keep-Alive Kernel: {msg.get('error', '')}"
                                )
                except Exception as exc:
                    now = time.monotonic()
                    if on_log and (now - last_err_log) >= 60.0:
                        last_err_log = now
                        on_log(f"[{p.id}] Lỗi khởi chạy Keep-Alive Kernel: {exc}")
                finally:
                    if proc is not None:
                        for stream in (proc.stdin, proc.stdout):
                            if stream is not None:
                                try:
                                    stream.close()
                                except Exception:
                                    pass
                        if proc.poll() is None:
                            _kill_proc_tree(proc)
                        with self.lock:
                            if rt.keepalive_proc is proc:
                                rt.keepalive_proc = None

                if stop_ev.is_set() or saw_gone:
                    break
                with self.lock:
                    alive_status = rt.status in ("ready", "busy")
                if not alive_status:
                    break
                restarts += 1
                if restarts > 5:
                    if on_log:
                        on_log(
                            f"[{p.id}] Keep-Alive Kernel dừng sau 5 lần tự khởi động lại thất bại."
                        )
                    break
                if stop_ev.wait(timeout=10.0):
                    break

        th = threading.Thread(target=_runner, daemon=True, name=f"colab-keepalive-{p.id}")
        rt.keepalive_stop = stop_ev
        rt.keepalive_thread = th
        th.start()

    def _stop_local_tunnel(self, p: ConnectionProfile, rt: ProfileRuntime) -> None:
        self._stop_keepalive(rt)
        if rt.proxy_server is not None:
            try:
                rt.proxy_server.stop()
            except Exception:
                pass
            rt.proxy_server = None

        if rt.ssh_proc is not None:
            try:
                rt.ssh_proc.terminate()
                rt.ssh_proc.wait(timeout=2.0)
            except Exception:
                try:
                    rt.ssh_proc.kill()
                except Exception:
                    pass
            rt.ssh_proc = None

        pid_file = p.cache_dir(self.project_root) / "tunnel.pid"
        if pid_file.is_file():
            raw_pid = pid_file.read_text(encoding="utf-8", errors="ignore").strip().splitlines()
            if raw_pid and raw_pid[0].isdigit():
                subprocess.run(
                    ["taskkill.exe", "/T", "/F", "/PID", raw_pid[0]],
                    capture_output=True,
                    creationflags=CREATE_NO_WINDOW,
                    check=False,
                )
            pid_file.unlink(missing_ok=True)

    def _candidate_urls_for_profile(self, p: ConnectionProfile) -> list[str]:
        urls: list[str] = []
        if p.kind == "custom_url":
            if p.custom_url:
                urls.append(p.custom_url.rstrip("/"))
            return urls
        last_url_file = p.cache_dir(self.project_root) / "last_url.txt"
        if last_url_file.is_file():
            raw = last_url_file.read_text(encoding="utf-8", errors="ignore").strip()
            if raw.startswith(("http://", "https://")) and "trycloudflare.com" not in raw.lower():
                urls.append(raw.rstrip("/"))
        port_url = f"http://127.0.0.1:{p.preferred_port}"
        if port_url not in urls:
            urls.append(port_url)
        return urls

    def _has_recorded_session(self, p: ConnectionProfile) -> bool:
        if p.kind == "custom_url":
            return False
        if p.kind == "colab_adc":
            sess_file = p.cache_dir(self.project_root) / "sessions.json"
        else:
            sess_file = pathlib.Path.home() / ".config" / "colab-cli" / "sessions.json"
        if not sess_file.is_file():
            return False
        try:
            data = json.loads(sess_file.read_text(encoding="utf-8", errors="ignore"))
            entry = data.get(p.session_name)
            return isinstance(entry, dict) and bool(entry.get("endpoint"))
        except Exception:
            return False

    def _fetch_direct_proxy_token(
        self,
        p: ConnectionProfile,
        env: dict[str, str],
        port: int = 8188,
    ) -> tuple[str, str, float]:
        """Fetch an authenticated Google Colab runtime-proxy URL & token for `port`."""
        colab_exe = resolve_colab_exe()
        colab_py = resolve_colab_python(colab_exe)
        if not colab_py:
            raise RuntimeError(
                "Không tìm thấy Python của google-colab-cli để lấy runtime-proxy-token."
            )
        helper_py = self.project_root / "scripts" / "get_proxy_token.py"
        if not helper_py.is_file():
            raise FileNotFoundError(f"Thiếu helper lấy proxy token: {helper_py}")

        auth_mode = "adc" if p.kind == "colab_adc" else "oauth2"
        sess_arg = str(p.cache_dir(self.project_root) / "sessions.json") if p.kind == "colab_adc" else ""
        proc = subprocess.run(
            [str(colab_py), str(helper_py), auth_mode, sess_arg, p.session_name, str(port)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            env=env,
            timeout=25,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        raw_out = (proc.stdout or "").strip()
        last_line = raw_out.splitlines()[-1] if raw_out else ""
        try:
            payload = json.loads(last_line)
        except Exception:
            detail = (proc.stderr or raw_out or f"ExitCode={proc.returncode}").strip()
            raise RuntimeError(f"Không phân tích được phản hồi get_proxy_token: {detail[:300]}")
        if not payload.get("ok"):
            raise RuntimeError(str(payload.get("error") or "Không lấy được runtime-proxy-token."))
        return str(payload["url"]), str(payload["token"]), float(payload.get("expires_in") or 3600)

    def _open_direct_colab_proxy(
        self,
        p: ConnectionProfile,
        rt: ProfileRuntime,
        env: dict[str, str],
        on_log: Callable[[str], None] | None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[str | None, str]:
        """Open a fast local reverse-proxy to Colab's official port-8188 runtime-proxy endpoint."""
        self._stop_local_tunnel(p, rt)
        used_ports = set()
        with self.lock:
            for other_id, other_rt in self._runtimes.items():
                if other_id != p.id and other_rt.url.startswith("http://127.0.0.1:"):
                    try:
                        used_ports.add(int(other_rt.url.rsplit(":", 1)[-1]))
                    except ValueError:
                        pass

        local_port = get_free_local_port(p.preferred_port, excluded=used_ports)
        try:
            upstream_url, token, expires_in = self._fetch_direct_proxy_token(p, env, port=8188)
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Đã hủy mở GPU.")

            if on_log:
                on_log(
                    f"[{p.id}] Đang mở Direct Colab Port-8188 Proxy 127.0.0.1:{local_port} -> {upstream_url}..."
                )
            proxy = LocalColabProxy(
                local_port=local_port,
                upstream_url=upstream_url,
                token=token,
                expires_in=expires_in,
                token_refresher=lambda: self._fetch_direct_proxy_token(p, env, port=8188),
                on_log=on_log,
            )
            base_url = proxy.start(timeout=10.0)
            rt.proxy_server = proxy

            cli = ComfyClient(base_url)
            last_probe_err: Exception | None = None
            connected = False
            for attempt in range(3):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Đã hủy mở GPU.")
                try:
                    cli.check_connection(timeout=8.0)
                    connected = True
                    break
                except Exception as exc:
                    last_probe_err = exc
                    if attempt < 2:
                        if cancel_event:
                            cancel_event.wait(timeout=1.5)
                        else:
                            time.sleep(1.5)
            if not connected:
                raise last_probe_err or RuntimeError("ComfyUI không phản hồi qua Direct Port-8188 Proxy.")

            (p.cache_dir(self.project_root) / "last_url.txt").write_text(
                base_url, encoding="utf-8"
            )
            return base_url, ""
        except InterruptedError:
            self._stop_local_tunnel(p, rt)
            raise
        except Exception as exc:
            self._stop_local_tunnel(p, rt)
            err_str = str(exc)
            if "404" in err_str:
                err_str = (
                    "Phiên Colab trên server đã hết hạn hoặc bị thu hồi (HTTP 404). "
                    "Hãy bấm '▶ Mở GPU' để mở phiên mới."
                )
            return None, err_str

    def attach_existing(
        self,
        profile_id: str,
        on_log: Callable[[str], None] | None = None,
    ) -> ProfileRuntime:
        """Probe an already-running ComfyUI URL for `profile_id` and mark it ready if live."""
        p = self.get_profile(profile_id)
        if not p:
            raise KeyError(f"Profile '{profile_id}' không tồn tại.")

        rt = self.get_runtime(profile_id)
        for url in self._candidate_urls_for_profile(p):
            try:
                cli = ComfyClient(url)
                caps = cli.inspect_capabilities(timeout=4.0)
                with self.lock:
                    rt.status = "ready"
                    rt.url = url
                    rt.gpu_name = caps.gpu_name
                    rt.vram_gb = caps.vram_gb
                    rt.client = cli
                    rt.caps = caps
                    rt.last_error = ""
                    rt.current_task = ""
                if on_log:
                    on_log(f"[{p.id}] Kết nối nhanh OK -> {url} ({caps.gpu_name}, {caps.vram_gb} GB)")
                self._start_keepalive(p, rt, on_log=on_log)
                return rt
            except Exception:
                continue

        if p.kind != "custom_url" and self.is_authenticated(profile_id) and self._has_recorded_session(p):
            detail = ""
            try:
                env, _ = self._colab_env_and_args(p)
                proxy_url, detail = self._open_direct_colab_proxy(p, rt, env, on_log=on_log)
                if proxy_url:
                    cli = ComfyClient(proxy_url)
                    caps = cli.inspect_capabilities(timeout=15.0)
                    with self.lock:
                        rt.status = "ready"
                        rt.url = proxy_url
                        rt.gpu_name = caps.gpu_name
                        rt.vram_gb = caps.vram_gb
                        rt.client = cli
                        rt.caps = caps
                        rt.last_error = ""
                        rt.current_task = ""
                    if on_log:
                        on_log(
                            f"[{p.id}] Kết nối nhanh Direct Port-8188 OK -> {proxy_url} ({caps.gpu_name}, {caps.vram_gb} GB)"
                        )
                    self._start_keepalive(p, rt, on_log=on_log)
                    return rt
            except Exception as exc:
                detail = str(exc)
                self._stop_local_tunnel(p, rt)
            if on_log and detail:
                on_log(f"[{p.id}] Kết nối nhanh Direct Proxy chưa được: {detail}")

        raise ConnectionError(f"Không tìm thấy ComfyUI đang chạy cho profile '{p.name}'.")

    @staticmethod
    def _explain_ssh_failure(proxy_err: str, ssh_log: str) -> str:
        combined = "\n".join(part.strip() for part in (proxy_err, ssh_log) if part and part.strip())
        low = combined.lower()
        hint = ""
        if "403" in combined or "forbidden" in low:
            hint = (
                "Colab từ chối kết nối /colab/ssh (HTTP 403 Forbidden). "
                "Nguyên nhân thường gặp: tài khoản Google này chưa có gói Colab Pro/Pro+ bật quyền SSH "
                "(hoặc token runtime cũ bị từ chối). Hãy thử bấm 'Ngắt & TẮT GPU Colab' rồi mở phiên mới, "
                "hoặc kiểm tra lại gói Colab của tài khoản."
            )
        elif "429" in combined or "already-active-session" in low:
            hint = (
                "Đạt giới hạn số kết nối SSH đồng thời tới Colab (HTTP 429). "
                "Hãy đóng bớt tiến trình ssh / colab ssh khác rồi thử lại."
            )
        elif "404" in combined:
            hint = (
                "Runtime Colab này không mở endpoint /colab/ssh (HTTP 404). "
                "Hãy bấm 'Ngắt & TẮT GPU Colab' và tạo phiên mới."
            )
        elif "502" in combined:
            hint = "Dịch vụ sshd bên trong Colab tạm thời chưa phản hồi (HTTP 502)."

        tail = combined[-400:] if combined else "Không có chi tiết log SSH."
        if hint:
            return f"{hint}\nChi tiết: {tail}"
        return f"Chi tiết SSH: {tail}"

    def _open_ssh_tunnel(
        self,
        colab_exe: pathlib.Path,
        p: ConnectionProfile,
        rt: ProfileRuntime,
        identity_priv: pathlib.Path,
        env: dict[str, str],
        global_args: list[str],
        on_log: Callable[[str], None] | None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[str | None, str]:
        ssh_exe = shutil.which("ssh")
        if not ssh_exe:
            return None, "Không tìm thấy lệnh ssh.exe trên Windows (OpenSSH Client)."

        self._stop_local_tunnel(p, rt)
        used_ports = set()
        with self.lock:
            for other_id, other_rt in self._runtimes.items():
                if other_id != p.id and other_rt.url.startswith("http://127.0.0.1:"):
                    try:
                        used_ports.add(int(other_rt.url.rsplit(":", 1)[-1]))
                    except ValueError:
                        pass

        local_port = get_free_local_port(p.preferred_port, excluded=used_ports)
        cdir = p.cache_dir(self.project_root)
        ssh_cfg_path = cdir / "ssh_config"
        ssh_log_path = cdir / "ssh_tunnel.log"
        proxy_err_path = cdir / "ssh_proxy_stderr.log"
        pid_file = cdir / "tunnel.pid"
        last_url_file = cdir / "last_url.txt"

        colab_arg = _format_win_arg(str(colab_exe))
        id_arg = _format_win_arg(str(identity_priv))
        if p.kind == "colab_adc":
            sess_arg = _format_win_arg(str(cdir / "sessions.json"))
            proxy_cmd = f"{colab_arg} --auth=adc --config {sess_arg} ssh --proxy-mode -s {p.session_name} --identity {id_arg}"
        else:
            proxy_cmd = f"{colab_arg} ssh --proxy-mode -s {p.session_name} --identity {id_arg}"

        ssh_cfg = (
            f"Host {p.ssh_host}\n"
            f"    User root\n"
            f"    ProxyCommand {proxy_cmd}\n"
            f"    IdentityFile {id_arg}\n"
            f"    StrictHostKeyChecking no\n"
            f"    UserKnownHostsFile NUL\n"
            f"    BatchMode yes\n"
            f"    ServerAliveInterval 30\n"
            f"    ServerAliveCountMax 6\n"
            f"    ExitOnForwardFailure yes\n"
        )
        ssh_cfg_path.write_text(ssh_cfg, encoding="utf-8")
        ssh_log_path.unlink(missing_ok=True)
        proxy_err_path.unlink(missing_ok=True)

        if on_log:
            on_log(f"[{p.id}] Đang mở SSH Tunnel 127.0.0.1:{local_port} -> Colab:8188...")

        err_f = proxy_err_path.open("w", encoding="utf-8", errors="ignore")
        try:
            proc = subprocess.Popen(
                [
                    ssh_exe,
                    "-F",
                    str(ssh_cfg_path),
                    "-N",
                    "-o",
                    "BatchMode=yes",
                    "-E",
                    str(ssh_log_path),
                    "-L",
                    f"{local_port}:127.0.0.1:8188",
                    p.ssh_host,
                ],
                stdout=subprocess.DEVNULL,
                stderr=err_f,
                env=env,
                creationflags=CREATE_NO_WINDOW,
            )
        finally:
            err_f.close()

        rt.ssh_proc = proc
        pid_file.write_text(str(proc.pid), encoding="utf-8")

        base_url = f"http://127.0.0.1:{local_port}"
        cli = ComfyClient(base_url)
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            if cancel_event and cancel_event.is_set():
                self._stop_local_tunnel(p, rt)
                raise InterruptedError("Đã hủy mở GPU.")
            if proc.poll() is not None:
                break
            try:
                cli.check_connection(timeout=2.0)
                last_url_file.write_text(base_url, encoding="utf-8")
                return base_url, ""
            except Exception:
                if cancel_event:
                    cancel_event.wait(timeout=1.0)
                else:
                    time.sleep(1.0)

        self._stop_local_tunnel(p, rt)
        proxy_err = proxy_err_path.read_text(encoding="utf-8", errors="ignore") if proxy_err_path.is_file() else ""
        ssh_log = ssh_log_path.read_text(encoding="utf-8", errors="ignore") if ssh_log_path.is_file() else ""
        return None, self._explain_ssh_failure(proxy_err, ssh_log)

    def start_and_connect(
        self,
        profile_id: str,
        gpu_choice: str | None = None,
        on_log: Callable[[str], None] | None = None,
        cancel_event: threading.Event | None = None,
        retry_on_no_gpu: bool = True,
        retry_interval_sec: float = 10.0,
        on_status_change: Callable[[], None] | None = None,
    ) -> ProfileRuntime:
        """Start (or attach to) a Colab GPU session, bootstrap ComfyUI, open tunnel, and mark ready."""
        p = self.get_profile(profile_id)
        if not p:
            raise KeyError(f"Profile '{profile_id}' không tồn tại.")

        ev = cancel_event if cancel_event is not None else threading.Event()
        rt = self.get_runtime(profile_id)
        with self.lock:
            self._connect_cancels[profile_id] = ev
            rt.connect_attempts = 0
            rt.status = "connecting"
            rt.last_error = ""
            rt.current_task = "Đang kết nối..."

        def _notify_ui() -> None:
            if on_status_change is not None:
                try:
                    on_status_change()
                except Exception:
                    pass

        _notify_ui()

        try:
            if ev.is_set():
                raise InterruptedError("Đã hủy chờ mở GPU.")

            if p.kind == "custom_url":
                return self.attach_existing(profile_id, on_log=on_log)

            # Fast check: maybe tunnel is already open and ComfyUI is live
            try:
                return self.attach_existing(profile_id, on_log=on_log)
            except Exception:
                pass

            colab_exe = resolve_colab_exe()
            if not colab_exe:
                raise RuntimeError("Không tìm thấy colab.exe. Hãy chạy Setup-FirstTime.bat trước.")

            env, global_args = self._colab_env_and_args(p)
            cdir = p.cache_dir(self.project_root)

            if on_log:
                on_log(f"[{p.id}] Kiểm tra phiên Colab '{p.session_name}'...")

            code, sess_out = self._run_colab_cmd(
                colab_exe, p, ["sessions"], env, global_args, cancel_event=ev, timeout_sec=30
            )
            if code != 0:
                raise RuntimeError(
                    f"Lỗi xác thực Colab cho '{p.name}'. Hãy đăng nhập lại tài khoản.\n{sess_out}"
                )

            has_session = p.session_name in sess_out
            selected_gpu = "AUTO"
            chosen_tier = (gpu_choice or p.gpu_choice or "AUTO").upper()
            gpu_order = list(GPU_AUTO_ORDER) if chosen_tier == "AUTO" else [chosen_tier]

            if not has_session:
                acquired = False
                attempt = 0
                interval_s = max(0.01, float(retry_interval_sec))
                while not acquired:
                    if ev.is_set():
                        raise InterruptedError("Đã hủy chờ mở GPU.")
                    attempt += 1
                    with self.lock:
                        rt.connect_attempts = attempt
                        rt.current_task = f"Đang xin GPU ({'/'.join(gpu_order)}) - lần {attempt}..."
                    _notify_ui()

                    for gpu in gpu_order:
                        if ev.is_set():
                            raise InterruptedError("Đã hủy chờ mở GPU.")
                        if on_log:
                            on_log(
                                f"[{p.id}] [Lần {attempt}] Đang xin GPU {gpu} cho phiên '{p.session_name}'..."
                            )
                        nc, nout = self._run_colab_cmd(
                            colab_exe,
                            p,
                            ["new", "-s", p.session_name, "--gpu", gpu],
                            env,
                            global_args,
                            extra_env={"COLAB_CLI_ASSIGN_RETRIES": "0", "COLAB_CLI_RETRY_BACKOFF": "2"},
                            on_line=on_log,
                            cancel_event=ev,
                            timeout_sec=120,
                        )
                        if nc == 0:
                            selected_gpu = gpu
                            acquired = True
                            if on_log:
                                on_log(f"[{p.id}] Đã cấp GPU {gpu} thành công (lần {attempt})!")
                            break
                        if _is_fatal_auth_error(nout):
                            raise RuntimeError(
                                f"[{p.id}] Lỗi xác thực tài khoản Colab khi xin GPU:\n{nout}"
                            )
                        # Clean up partial session if created
                        _, cur_s = self._run_colab_cmd(
                            colab_exe, p, ["sessions"], env, global_args, cancel_event=ev, timeout_sec=20
                        )
                        if p.session_name in cur_s:
                            self._run_colab_cmd(
                                colab_exe,
                                p,
                                ["stop", "-s", p.session_name],
                                env,
                                global_args,
                                cancel_event=ev,
                                timeout_sec=30,
                            )

                    if acquired:
                        break
                    if not retry_on_no_gpu:
                        raise RuntimeError(
                            f"[{p.id}] Colab hiện không còn GPU ({' -> '.join(gpu_order)}). Hãy thử lại sau hoặc chọn GPU khác."
                        )

                    if on_log:
                        on_log(
                            f"[{p.id}] Chưa có GPU trống ({' -> '.join(gpu_order)}) [Lần {attempt}]. "
                            f"Tự động yêu cầu lại sau {int(round(interval_s))} giây... (Bấm 'Hủy chờ GPU' để dừng)"
                        )

                    deadline = time.monotonic() + interval_s
                    last_rem = -1
                    while True:
                        if ev.is_set():
                            raise InterruptedError("Đã hủy chờ mở GPU.")
                        left = deadline - time.monotonic()
                        if left <= 0:
                            break
                        rem = max(1, int(math.ceil(left)))
                        if rem != last_rem:
                            last_rem = rem
                            with self.lock:
                                rt.current_task = f"Hết GPU (lần {attempt}) - thử lại sau {rem}s"
                            _notify_ui()
                        ev.wait(timeout=min(0.25, left))

                    if ev.is_set():
                        raise InterruptedError("Đã hủy chờ mở GPU.")

                with self.lock:
                    rt.current_task = f"Đang khởi chạy ComfyUI ({selected_gpu})..."
                _notify_ui()
                if self._new_vm_warmup_sec > 0:
                    ev.wait(timeout=self._new_vm_warmup_sec)
                    if ev.is_set():
                        raise InterruptedError("Đã hủy chờ mở GPU.")

            # Bootstrap ComfyUI + MiniMax H3 on Colab
            self._stop_keepalive(rt)
            template_py = self.project_root / "colab" / "bootstrap_comfy_h3.py"
            if not template_py.is_file():
                raise FileNotFoundError(f"Thiếu file bootstrap: {template_py}")
            runtime_py = cdir / "bootstrap_runtime.py"
            rendered = template_py.read_text(encoding="utf-8").replace("__SELECTED_GPU__", selected_gpu)
            runtime_py.write_text(rendered, encoding="utf-8")

            if on_log:
                on_log(f"[{p.id}] Đang khởi chạy / kiểm tra ComfyUI MiniMax H3 trên Colab...")

            b_code, b_out = 1, ""
            for b_try in range(1, 4):
                if ev.is_set():
                    raise InterruptedError("Đã hủy mở GPU.")
                b_code, b_out = self._run_colab_cmd(
                    colab_exe,
                    p,
                    ["exec", "-s", p.session_name, "--timeout", "0", "-f", str(runtime_py)],
                    env,
                    global_args,
                    on_line=on_log,
                    cancel_event=ev,
                    timeout_sec=1800,
                )
                if b_code == 0 and "COMFYUI_READY" in b_out:
                    break
                if b_try < 3:
                    if on_log:
                        on_log(
                            f"[{p.id}] Kết nối kernel Colab bị gián đoạn khi khởi chạy ComfyUI "
                            f"(lần {b_try}/3), chờ {int(round(self._bootstrap_retry_sec))}s và thử lại..."
                        )
                    if b_try >= 2 or "Connection was lost" not in b_out:
                        try:
                            self._run_colab_cmd(
                                colab_exe,
                                p,
                                ["restart-kernel", "-s", p.session_name],
                                env,
                                global_args,
                                cancel_event=ev,
                                timeout_sec=30,
                            )
                        except InterruptedError:
                            raise
                        except Exception:
                            pass
                    if self._bootstrap_retry_sec > 0:
                        ev.wait(timeout=self._bootstrap_retry_sec)
                        if ev.is_set():
                            raise InterruptedError("Đã hủy mở GPU.")

            if b_code != 0 or "COMFYUI_READY" not in b_out:
                raise RuntimeError(f"[{p.id}] Khởi tạo ComfyUI trên Colab thất bại sau 3 lần thử.")

            with self.lock:
                rt.current_task = "Đang mở kết nối SSH / Direct Proxy..."
            _notify_ui()

            # Priority 1: SSH Tunnel; Priority 2: Direct Colab Port-8188 Proxy (NO Cloudflare)
            base_url: str | None = None
            last_ssh_err = ""
            id_priv = ensure_ssh_key()
            if id_priv:
                for ssh_try in range(1, 3):
                    if ev.is_set():
                        raise InterruptedError("Đã hủy chờ mở GPU.")
                    base_url, ssh_err = self._open_ssh_tunnel(
                        colab_exe, p, rt, id_priv, env, global_args, on_log, cancel_event=ev
                    )
                    if base_url:
                        break
                    last_ssh_err = ssh_err
                    if on_log and ssh_err:
                        on_log(f"[{p.id}] SSH Tunnel lần {ssh_try}/2 chưa mở được: {ssh_err}")
                    if any(code in ssh_err for code in ("403", "404", "429")):
                        break
                    if ssh_try < 2:
                        ev.wait(timeout=2.0)
            else:
                last_ssh_err = "Không tìm thấy SSH key (ed25519/ecdsa)."

            if not base_url:
                if on_log:
                    on_log(
                        f"[{p.id}] SSH bị Colab từ chối/gián đoạn -> chuyển sang "
                        "Direct Google Colab Port-8188 Proxy (tốc độ cao, không qua Cloudflare)..."
                    )
                with self.lock:
                    rt.current_task = "Đang mở Direct Colab Port-8188 Proxy..."
                _notify_ui()
                base_url, proxy_err = self._open_direct_colab_proxy(
                    p, rt, env, on_log=on_log, cancel_event=ev
                )
                if not base_url:
                    raise RuntimeError(
                        f"[{p.id}] Không mở được cả SSH Tunnel lẫn Direct Port-8188 Proxy "
                        f"(đã tắt dự phòng Cloudflare).\n- SSH: {last_ssh_err}\n- Direct Proxy: {proxy_err}"
                    )

            cli = ComfyClient(base_url)
            caps = cli.inspect_capabilities(timeout=15.0)
            with self.lock:
                rt.status = "ready"
                rt.url = base_url
                rt.gpu_name = caps.gpu_name
                rt.vram_gb = caps.vram_gb
                rt.client = cli
                rt.caps = caps
                rt.last_error = ""
                rt.current_task = ""
            if on_log:
                on_log(
                    f"[{p.id}] SẴN SÀNG -> {base_url} | GPU={caps.gpu_name} ({caps.vram_gb} GB)"
                )
            self._start_keepalive(p, rt, on_log=on_log)
            return rt
        except InterruptedError as exc:
            with self.lock:
                rt.status = "offline"
                rt.current_task = ""
                rt.last_error = ""
            if on_log:
                on_log(f"[{p.id}] {exc}")
            raise
        except Exception as exc:
            with self.lock:
                rt.status = "error"
                rt.current_task = ""
                rt.last_error = str(exc)
            raise
        finally:
            with self.lock:
                if self._connect_cancels.get(profile_id) is ev:
                    self._connect_cancels.pop(profile_id, None)

    def disconnect(
        self,
        profile_id: str,
        stop_colab_gpu: bool = True,
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        """Close local tunnel and optionally terminate the remote Colab GPU session."""
        self.cancel_connect(profile_id)
        p = self.get_profile(profile_id)
        if not p:
            return
        rt = self.get_runtime(profile_id)
        self._stop_keepalive(rt)
        with self.lock:
            rt.status = "stopping"
            rt.current_task = "Đang ngắt kết nối..."

        self._stop_local_tunnel(p, rt)

        if stop_colab_gpu and p.kind != "custom_url":
            colab_exe = resolve_colab_exe()
            if colab_exe:
                try:
                    env, global_args = self._colab_env_and_args(p)
                    if on_log:
                        on_log(f"[{p.id}] Đang tắt GPU Colab phiên '{p.session_name}'...")
                    rc, _ = self._run_colab_cmd(
                        colab_exe, p, ["stop", "-s", p.session_name], env, global_args, timeout_sec=30
                    )
                    if rc != 0:
                        self._run_colab_cmd(
                            colab_exe, p, ["stop", p.session_name], env, global_args, timeout_sec=30
                        )
                    (p.cache_dir(self.project_root) / "last_url.txt").unlink(missing_ok=True)
                    if on_log:
                        on_log(f"[{p.id}] Đã tắt GPU Colab an toàn.")
                except Exception as exc:
                    if on_log:
                        on_log(f"[{p.id}] Cảnh báo khi tắt GPU Colab: {exc}")

        with self.lock:
            rt.status = "offline"
            rt.url = ""
            rt.gpu_name = ""
            rt.vram_gb = 0.0
            rt.client = None
            rt.caps = None
            rt.current_task = ""
            rt.last_error = ""

    def shutdown_all_tunnels(self) -> None:
        """Close any child SSH tunnel or LocalColabProxy processes and abort pending connects."""
        self.cancel_all_connects()
        for p in self.list_profiles():
            rt = self.get_runtime(p.id)
            if (
                rt.ssh_proc is not None
                or rt.proxy_server is not None
                or rt.keepalive_proc is not None
                or rt.keepalive_thread is not None
            ):
                self._stop_local_tunnel(p, rt)
