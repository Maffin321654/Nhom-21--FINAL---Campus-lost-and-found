"""Bài kiểm tra từng mảnh, không cần bật cả web.

Chạy: python tests/test_units.py
"""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "user-service"))

from pydantic import ValidationError

from app.core.security import (
    generate_otp,
    hash_otp,
    hash_password,
    verify_otp,
    verify_password,
)
from app.schemas.user import RegisterRequest

passed = 0
failed = 0


def check(name, condition):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


def load_retry():
    path = ROOT / "services" / "item-service" / "app" / "clients" / "http_retry.py"
    spec = importlib.util.spec_from_file_location("item_http_retry", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    encoded = hash_password("secret123")
    check("đúng mật khẩu thì khớp", verify_password("secret123", encoded))
    check("sai mật khẩu thì không khớp", not verify_password("nope", encoded))
    check("mật khẩu hỏng định dạng thì không khớp", not verify_password("x", "not-a-hash"))

    code = generate_otp()
    check("mã OTP đủ 6 số", len(code) == 6 and code.isdigit())
    stored = hash_otp(code)
    check("đúng mã OTP thì khớp", verify_otp(code, stored))
    check("sai mã OTP thì không khớp", not verify_otp("000000", stored))
    check("sổ không lưu mã gốc", stored != code)

    try:
        RegisterRequest(username="ab", email="not-an-email", password="123")
        check("đơn đăng ký sai thì bị từ chối", False)
    except ValidationError:
        check("đơn đăng ký sai thì bị từ chối", True)

    import httpx

    retry = load_retry()
    retry.reset()
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json={"ok": True})

    response = retry.call("item-service", flaky, tries=3, pause=0, fail_limit=3, rest_seconds=15)
    check("hỏng hai lần rồi thành công", response.status_code == 200 and calls["n"] == 3)

    retry.reset()

    def missing():
        return httpx.Response(404)

    missed = retry.call("item-service", missing, tries=3, pause=0)
    check("404 không bị gọi lại", missed.status_code == 404)

    retry.reset()

    def down():
        raise httpx.ConnectError("down")

    for _ in range(3):
        try:
            retry.call("claim-service", down, tries=1, pause=0, fail_limit=3, rest_seconds=30)
        except httpx.ConnectError:
            pass
    rested = False
    try:
        retry.call("claim-service", down, tries=1, pause=0, fail_limit=3, rest_seconds=30)
    except httpx.ConnectError as exc:
        rested = "resting" in str(exc)
    check("hỏng liên tiếp thì nghỉ, không gọi dồn", rested)

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
