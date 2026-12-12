"""Generate a limited set of real audit events in FREEPDB1 only."""

# === 1. CHUẨN BỊ MÔI TRƯỜNG THỰC NGHIỆM ===
# Script dùng các tài khoản Oracle thử nghiệm hiện có, không dùng SQL Developer.
import re, secrets, time
from pathlib import Path
import oracledb
from collector.oracle_db import config, users

ROOT = Path(__file__).resolve().parent

# Đọc thông tin tài khoản thử nghiệm từ script thiết lập cục bộ.
source = (ROOT / "sql/001_create_users.sql").read_text(encoding="utf-8-sig")
creds = {
    m[0]: m[1] or m[2]
    for m in re.findall(
        r'CREATE\s+USER\s+(ADMIN|USER01|USER02)\s+IDENTIFIED\s+BY\s+(?:"([^"]+)"|([^\s;]+))',
        source,
        re.I,
    )
}

# Dừng nếu thiếu tài khoản hoặc cấu hình không trỏ đúng môi trường FREEPDB1 cục bộ.
if set(creds) != {"ADMIN", "USER01", "USER02"}:
    raise SystemExit("Cannot read the three lab credentials from the original script.")
if config()["dsn"] != "localhost:1521/FREEPDB1":
    raise SystemExit("Refusing non-lab DSN.")


# === 2. HÀM HỖ TRỢ ===
# Tạo kết nối trực tiếp tới Oracle bằng python-oracledb.
def conn(u, p=None):
    return oracledb.connect(
        user=u, password=creds[u] if p is None else p, dsn=config()["dsn"]
    )


# Thực thi SQL, đọc kết quả nếu có và đối chiếu lỗi dự kiến.
def execute(c, stmt, expected=None):
    try:
        with c.cursor() as cur:
            cur.execute(stmt)
            if cur.description:
                cur.fetchall()
        if expected:
            raise AssertionError("Expected failure: " + stmt)
        print("OK:", stmt)
    except oracledb.DatabaseError as e:
        code = e.args[0].code
        if code not in (expected or ()):
            raise
        print("EXPECTED ORA-%05d:" % code, stmt)


# === 3. THỰC NGHIỆM HOẠT ĐỘNG ORACLE ===
# Mở phiên riêng cho ba tài khoản thử nghiệm.
with conn("ADMIN") as a, conn("USER01") as u, conn("USER02") as v:

    # Kiểm tra truy vấn được cấp quyền.
    execute(u, "select * from ADMIN.ATC_STUDENTS")

    # Kiểm tra Oracle từ chối truy vấn khi thiếu quyền.
    execute(v, "select * from ADMIN.ATC_STUDENTS", expected=(942, 1031))

    # Thực nghiệm UPDATE; rollback để giữ nguyên dữ liệu mẫu.
    execute(u, "update ADMIN.ATC_STUDENTS set score=score where id=1")
    u.rollback()

    # Kiểm tra việc cấp quyền và phục hồi trạng thái quyền ban đầu.
    execute(u, "grant select on ADMIN.ATC_STUDENTS to USER02")
    try:
        execute(v, "select * from ADMIN.ATC_STUDENTS")
    finally:
        execute(u, "revoke select on ADMIN.ATC_STUDENTS from USER02")

    # Dùng một bảng riêng cho nhóm kiểm thử DML/DDL, không xóa bảng dữ liệu mẫu.
    scratch = "ATC_DEMO_" + secrets.token_hex(4).upper()
    execute(a, "create table " + scratch + "(id number)")
    try:
        execute(a, "insert into " + scratch + " values(1)")
        execute(a, "update " + scratch + " set id=2")
        execute(a, "delete from " + scratch + " where id=2")
        execute(a, "truncate table " + scratch)

    # Dọn bảng riêng sau thực nghiệm, kể cả khi một thao tác trước đó thất bại.
    finally:
        execute(a, "drop table " + scratch + " purge")

# === 4. KIỂM THỬ XÁC THỰC ===
# Ca kiểm thử giới hạn trên USER02 cục bộ; Oracle tự ghi nhật ký.
# Bounded negative-authentication test; no guessing or external targets.
# Only three intentionally wrong passwords; successful login beforehand resets failure counter.
for _ in range(3):
    try:
        with conn("USER02", "WrongLabOnly_" + secrets.token_hex(8)):
            raise AssertionError("Unexpected successful login")
    except oracledb.DatabaseError as e:
        if e.args[0].code != 1017:
            raise
        print("EXPECTED ORA-01017: USER02 failed login")

# === 5. KẾT THÚC ===
# Collector sẽ đọc nhật ký Oracle ở vòng đồng bộ kế tiếp.
print("Demo finished. Use Sync now in the Activity page.")
