"""End-to-end response verification on the three existing Oracle lab accounts."""

# === 1. CẤU HÌNH KIỂM THỬ TÍCH HỢP ===
# Chỉ dùng trên môi trường Oracle thử nghiệm cục bộ. Kiểm thử này thay đổi trạng thái và quyền thực tế.
from pathlib import Path
import sys, re, json, time
from playwright.sync_api import sync_playwright
import oracledb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from collector import oracle_db as oracle

OUT = ROOT / "docs" / "evidence"
OUT.mkdir(exist_ok=True, parents=True)

# Đọc thông tin xác thực của các tài khoản thử nghiệm từ file cục bộ.
src = (ROOT / "sql/001_create_users.sql").read_text(encoding="utf-8-sig")
creds = {
    m[0]: m[1] or m[2]
    for m in re.findall(
        r'CREATE\s+USER\s+(ADMIN|USER01|USER02)\s+IDENTIFIED\s+BY\s+(?:"([^"]+)"|([^\s;]+))',
        src,
        re.I,
    )
}

# Xác minh tập tài khoản và DSN trước khi thực nghiệm.
assert set(creds) == {"ADMIN", "USER01", "USER02"}
assert oracle.config()["dsn"] == "localhost:1521/FREEPDB1"


# === 2. HÀM TRUY VẤN VÀ ĐỐI CHIẾU ORACLE ===
def db(u):
    return oracledb.connect(user=u, password=creds[u], dsn="localhost:1521/FREEPDB1")


# Đọc trạng thái tài khoản trực tiếp từ Oracle.
def status(u):
    return next(x["account_status"] for x in oracle.users() if x["username"] == u)


# Kiểm tra quyền UPDATE của USER01 trên bảng mẫu.
def update_granted():
    return any(
        r["scope"] == "ADMIN.ATC_STUDENTS" and r["privilege"] == "UPDATE"
        for r in oracle.privileges("USER01")
    )


# Điều kiện đầu vào: tài khoản mở và quyền mẫu còn nguyên.
assert (
    status("USER02") == "OPEN" and update_granted()
), "Original state not suitable for test"
results = []


# === 3. HÀM KIỂM TRA KẾT QUẢ ===
# Ghi PASS/FAIL và dừng khi điều kiện không đạt.
def check(name, condition):
    results.append({"test": name, "pass": bool(condition)})
    print(("PASS " if condition else "FAIL ") + name, flush=True)
    if not condition:
        raise AssertionError(name)


# Kiểm tra Oracle từ chối một kết nối mới của tài khoản đã khóa.
def reject_login():
    try:
        with db("USER02"):
            return False
    except oracledb.DatabaseError as e:
        print("USER02 login result ORA-%05d" % e.args[0].code, flush=True)
        return e.args[0].code == 28000


# Kiểm tra Oracle từ chối thao tác khi quyền UPDATE đã bị thu hồi.
def reject_update():
    try:
        with db("USER01") as c, c.cursor() as cur:
            cur.execute("update ADMIN.ATC_STUDENTS set score=score where id=1")
            c.rollback()
            return False
    except oracledb.DatabaseError as e:
        print("USER01 update result ORA-%05d" % e.args[0].code, flush=True)
        return e.args[0].code in (942, 1031, 41900)


# Xác nhận tài khoản đăng nhập được trước khi thực nghiệm.
with db("USER02"):
    pass

# === 4. ĐĂNG NHẬP TRANG QUẢN TRỊ ===
with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        headless=True,
    )
    page = b.new_page(viewport={"width": 1440, "height": 960})
    page.goto("http://127.0.0.1:8765/login")
    page.locator("[name=username]").fill("admin")
    page.locator("[name=password]").fill(
        (ROOT / "login.txt")
        .read_text(encoding="utf-8")
        .split("Password: ", 1)[1]
        .splitlines()[0]
    )
    page.get_by_role("button", name="Sign in").click()
    assert page.locator("h1").inner_text() == "Overview"

    # Hàm thực hiện thao tác qua biểu mẫu Attack Prevention.
    def action(user, op, priv="SELECT"):
        page.goto("http://127.0.0.1:8765/prevention")
        page.locator("[name=user]").select_option(user)
        page.locator("[name=action]").select_option(op)
        page.locator("[name=priv]").select_option(priv)
        page.locator("[name=confirm]").check()
        page.get_by_role("button", name="Apply response").click()
        check(
            "Browser response " + op + " " + user,
            page.locator(".notice").filter(has_text="SUCCESS").count() > 0,
        )

    # === 5. KIỂM TRA KHÓA/MỞ KHÓA VÀ THU HỒI QUYỀN ===
    try:
        action("USER02", "lock")
        check("Oracle status LOCKED", "LOCKED" in status("USER02"))
        page.goto("http://127.0.0.1:8765/database")
        page.screenshot(path=str(OUT / "11_locked.png"), full_page=True)
        check("New Oracle login rejected ORA-28000", reject_login())

    # Khôi phục tài khoản trong khối finally.
    finally:
        if "LOCKED" in status("USER02"):
            action("USER02", "unlock")

    # Xác nhận kết nối mới hoạt động sau khi mở khóa.
    with db("USER02"):
        check("Correct Oracle login after unlock", True)
    try:

        # Kiểm tra thu hồi quyền trên bảng mẫu và đối chiếu với Oracle.
        action("USER01", "revoke", "UPDATE")
        check("Oracle UPDATE privilege absent", not update_granted())
        page.goto("http://127.0.0.1:8765/accounts/USER01")
        page.screenshot(path=str(OUT / "12_revoked.png"), full_page=True)
        check("New UPDATE operation rejected", reject_update())
    finally:

        # Khôi phục quyền ban đầu bằng tài khoản chủ sở hữu bảng.
        if not update_granted():
            with db("ADMIN") as c, c.cursor() as cur:
                cur.execute("grant update on ADMIN.ATC_STUDENTS to USER01")

    # Kiểm tra quyền đã phục hồi; rollback thay đổi dữ liệu mẫu.
    with db("USER01") as c, c.cursor() as cur:
        cur.execute("update ADMIN.ATC_STUDENTS set score=score where id=1")
        c.rollback()
        check("Restored UPDATE works", True)

    # === 6. ĐỒNG BỘ VÀ LƯU MINH CHỨNG ===
    page.goto("http://127.0.0.1:8765/activity")
    page.get_by_role("button", name="Sync now").click()
    page.goto("http://127.0.0.1:8765/incidents")
    page.screenshot(path=str(OUT / "13_response_history.png"), full_page=True)
    b.close()

# === 7. KIỂM TRA TRẠNG THÁI CUỐI VÀ LƯU KẾT QUẢ ===
check(
    "All three lab accounts OPEN",
    all(x["account_status"] == "OPEN" for x in oracle.users()),
)
check("Original UPDATE grant restored", update_granted())
(OUT / "response_results.json").write_text(
    json.dumps(
        {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results}, indent=2
    ),
    encoding="utf-8",
)
print("TOTAL:", len(results), flush=True)
