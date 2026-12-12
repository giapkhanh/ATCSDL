"""Run scoped response tests through Flask's isolated test client."""

# === 1. CHUẨN BỊ FLASK TEST CLIENT ===
# Kiểm thử route trực tiếp, không cần trình duyệt.
# Lưu ý: script cũ này không tự cấp lại UPDATE sau ca thu hồi quyền.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app
from collector import oracle_db as oracle
import store

client = app.test_client()

# Tạo phiên quản trị giả lập để kiểm tra backend, không kiểm tra form login.
with client.session_transaction() as s:
    s["admin"] = "admin"
    s["csrf"] = "local-integration-test"


# === 2. HÀM HỖ TRỢ ===
# Đọc trạng thái tài khoản thử nghiệm từ Oracle.
def status(u):
    return next(r["account_status"] for r in oracle.users() if r["username"] == u)


# Gửi POST tới route xử lý và kiểm tra bản ghi lịch sử gần nhất.
def send(user, op, priv=""):
    result = client.post(
        "/prevention",
        data={
            "user": user,
            "action": op,
            "priv": priv,
            "csrf": "local-integration-test",
            "confirm": "yes",
        },
    )
    assert result.status_code == 302
    row = store.rows("select * from incidents order by id desc limit 1")[0]
    assert row["result"] == "SUCCESS", row


# === 3. KIỂM TRA GIỚI HẠN BACKEND ===
# Yêu cầu thiếu CSRF phải bị từ chối.
assert (
    client.post(
        "/prevention", data={"user": "USER02", "action": "lock", "confirm": "yes"}
    ).status_code
    == 400
)

# Tài khoản ADMIN nằm ngoài phạm vi xử lý.
assert (
    client.post(
        "/prevention",
        data={
            "user": "ADMIN",
            "action": "lock",
            "csrf": "local-integration-test",
            "confirm": "yes",
        },
    ).status_code
    == 400
)

# Kiểm tra trạng thái trước và sau khi thực hiện khóa/mở khóa.
assert status("USER02") == "OPEN"

# === 4. KIỂM TRA KHÓA VÀ MỞ KHÓA ===
try:
    send("USER02", "lock")
    assert "LOCKED" in status("USER02")
    print("PASS: Lock account via Flask")

# Khôi phục trạng thái tài khoản thử nghiệm.
finally:
    send("USER02", "unlock")
assert status("USER02") == "OPEN"
print("PASS: Unlock account via Flask")


# === 5. KIỂM TRA THU HỒI QUYỀN ===
# Ca này thay đổi quyền UPDATE thực tế. Phải phục hồi quyền sau khi chạy nếu muốn giữ cấu hình ban đầu.
def has_update():
    return any(
        r["privilege"] == "UPDATE" and r["scope"] == "ADMIN.ATC_STUDENTS"
        for r in oracle.privileges("USER01")
    )


assert has_update()
send("USER01", "revoke", "UPDATE")
assert not has_update()
print("PASS: Revoke UPDATE on lab table via Flask")
print("PASS: CSRF protection, ADMIN protection, incident persistence")
