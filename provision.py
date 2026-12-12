"""One-time lab initialization. Run locally as an Oracle OS administrator."""

# === 1. CHUẨN BỊ THIẾT LẬP MỘT LẦN ===
# Chỉ chạy khi môi trường thử nghiệm chưa được cấu hình.
import json, secrets, subprocess, pathlib, sys
from werkzeug.security import generate_password_hash

ROOT = pathlib.Path(__file__).resolve().parent
config = ROOT / ".local.json"
# Dừng nếu đã có cấu hình, tránh ghi đè thông tin kết nối đang dùng.
if config.exists():
    sys.exit("Existing configuration found; refusing to overwrite.")
# === 2. TẠO THÔNG TIN XÁC THỰC ===
# Mật khẩu Oracle và mật khẩu web là hai giá trị độc lập.
pw = "Atc9_" + secrets.token_hex(16)
webpw = secrets.token_urlsafe(18)
# Cấu hình chứa DSN, tài khoản dịch vụ, hash mật khẩu web và secret của Flask.
settings = dict(
    dsn="localhost:1521/FREEPDB1",
    db_user="ATC_MONITOR",
    db_password=pw,
    web_hash=generate_password_hash(webpw),
    secret=secrets.token_hex(32),
)
# Keep credentials locally even if Oracle setup fails, for explicit repair.
# Lưu cấu hình cục bộ và thông tin đăng nhập web; không đưa vào bản chia sẻ.
config.write_text(json.dumps(settings, indent=2), encoding="utf-8")
(ROOT / "login.txt").write_text(
    "Username: admin\nPassword: " + webpw + "\nURL: http://127.0.0.1:8765\n",
    encoding="utf-8",
)
# === 3. ÁP DỤNG CẤU HÌNH ORACLE ===
# Thay placeholder bằng mật khẩu dịch vụ mới, chuyển SQL vào SQL*Plus.
sql = (ROOT / "sql/002_monitor_setup.sql").read_text().replace("__MONITOR_PASSWORD__", pw)
# Dùng xác thực hệ điều hành SYSDBA để thiết lập ban đầu.
result = subprocess.run(
    ["sqlplus", "-L", "-S", "/", "as", "sysdba"],
    input=sql,
    text=True,
    capture_output=True,
    encoding="utf-8",
    errors="replace",
)
# === 4. KIỂM TRA KẾT QUẢ ===
# Che mật khẩu dịch vụ khỏi đầu ra và dừng nếu SQL*Plus báo lỗi.
print(result.stdout.replace(pw, "[redacted]"))
# DDL có thể đã thành công một phần; cần kiểm tra trước khi chạy lại.
if (
    result.returncode
    or "ORA-" in result.stdout
    or "PLS-" in result.stdout
    or "SP2-" in result.stdout
):
    print(result.stderr.replace(pw, "[redacted]"))
    sys.exit("Provisioning incomplete. Inspect output; do not rerun blindly.")
print("Oracle lab initialized; web login saved in login.txt.")
