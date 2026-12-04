#!/usr/bin/env python3
"""Authorize an isolated Google Account into an ADC JSON credentials file."""

import importlib.resources
import json
import os
import pathlib
import sys
import urllib.request

import google.auth
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

from colab_cli.auth import PUBLIC_SCOPES, REMOTE_REDIRECT_URI


def load_oauth_client_config() -> dict:
    fallback = os.path.expanduser("~/.colab-cli-oauth-config.json")
    if os.path.exists(fallback):
        with open(fallback, "r", encoding="utf-8") as f:
            return json.load(f)
    res = importlib.resources.files("colab_cli").joinpath("oauth_config.json")
    return json.loads(res.read_text(encoding="utf-8"))


def fetch_account_email(access_token: str) -> str:
    if not access_token:
        return ""
    try:
        req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            info = json.loads(resp.read().decode("utf-8", errors="ignore"))
        return str(info.get("email") or "").strip()
    except Exception:
        return ""


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: login_profile.py <output_adc_json> [email_txt_path]")
        return 2

    out_path = pathlib.Path(sys.argv[1]).resolve()
    email_path = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) >= 3 and sys.argv[2] else None
    out_path.parent.mkdir(parents=True, exist_ok=True)

    client_config = load_oauth_client_config()
    flow = InstalledAppFlow.from_client_config(client_config, PUBLIC_SCOPES)
    flow.redirect_uri = REMOTE_REDIRECT_URI
    auth_url, _ = flow.authorization_url(prompt="select_account consent", token_usage="remote")

    print("")
    print("=== DANG NHAP TAI KHOAN GOOGLE COLAB PRO THU 2 ===")
    print("Meo: Mo link ben duoi bang cua so An danh (Incognito) hoac Profile trinh duyet cua Tai khoan 2 de tranh nham sang Tai khoan 1:")
    print("")
    print("  " + auth_url)
    print("")
    print("Sau khi dang nhap & chap thuan quyen, Google se hien ra mot doan ma (Authorization code).")
    code = input("Dan ma xac thuc vao day roi bam [Enter]: ").strip()
    if not code:
        print("[LOI] Ban chua nhap ma xac thuc.")
        return 1

    flow.fetch_token(code=code)
    data = json.loads(flow.credentials.to_json())
    data["type"] = "authorized_user"
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    loaded, _ = google.auth.load_credentials_from_file(str(out_path), scopes=list(PUBLIC_SCOPES))
    loaded.refresh(Request())

    email = fetch_account_email(getattr(loaded, "token", "") or "")
    if email_path is not None:
        email_path.parent.mkdir(parents=True, exist_ok=True)
        email_path.write_text(email, encoding="utf-8")

    label = email if email else "Tai khoan 2"
    print(f"[OK] Da dang nhap thanh cong: {label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
