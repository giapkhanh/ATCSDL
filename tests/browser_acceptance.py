"""Headless browser acceptance test; only the existing loopback lab."""

# === 1. CẤU HÌNH KIỂM THỬ GIAO DIỆN ===
# Dùng Chrome headless trên website cục bộ; ảnh và kết quả lưu trong docs/evidence.
from pathlib import Path
import sys, json, time, csv, io, sqlite3
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence"
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:8765"
results = []


# === 2. HÀM HỖ TRỢ ===
# Ghi PASS/FAIL cho từng điều kiện kiểm thử.
def check(name, condition):
    results.append({"test": name, "pass": bool(condition)})
    print(("PASS " if condition else "FAIL ") + name, flush=True)


# Lưu ảnh minh chứng trực tiếp từ trình duyệt.
def shot(page, name):
    page.screenshot(path=str(OUT / (name + ".png")), full_page=True)


# Đọc số lượng bản ghi SQLite để đối chiếu trước và sau đồng bộ.
def counts():
    with sqlite3.connect(ROOT / "monitor.sqlite3") as c:
        return {
            t: c.execute("select count(*) from " + t).fetchone()[0]
            for t in ("events", "alerts", "incidents")
        }


# === 3. MỞ TRÌNH DUYỆT THỬ NGHIỆM ===
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        headless=True,
    )
    ctx = browser.new_context(
        viewport={"width": 1440, "height": 960},
        device_scale_factor=1,
        accept_downloads=True,
    )
    page = ctx.new_page()

    # Thu thập lỗi JavaScript trong quá trình kiểm tra.
    js_errors = []
    page.on("pageerror", lambda e: js_errors.append(str(e)))

    # === 4. KIỂM THỬ XÁC THỰC WEB ===
    # Truy cập khi chưa đăng nhập phải chuyển về trang login.
    page.goto(URL + "/")
    check("Anonymous redirect", page.url.endswith("/login"))
    shot(page, "01_login")
    page.locator("[name=username]").fill("admin")

    # Kiểm tra từ chối mật khẩu không hợp lệ.
    page.locator("[name=password]").fill("incorrect-test-password")
    page.get_by_role("button", name="Sign in").click()
    check("Reject wrong web password", page.get_by_text("Invalid credentials").is_visible())

    # Đọc mật khẩu quản trị tại máy để kiểm tra đăng nhập hợp lệ.
    password = (
        (ROOT / "login.txt")
        .read_text(encoding="utf-8")
        .split("Password: ", 1)[1]
        .splitlines()[0]
    )
    page.locator("[name=username]").fill("admin")
    page.locator("[name=password]").fill(password)
    page.get_by_role("button", name="Sign in").click()
    check("Real web login", page.locator("h1").inner_text() == "Overview")

    # === 5. KIỂM TRA CÁC TRANG VÀ BIỂU ĐỒ ===
    # Mỗi route phải trả HTTP 200 và có tiêu đề; chụp ảnh minh chứng.
    for route, name in [
        ("/", "02_dashboard"),
        ("/database", "03_database"),
        ("/accounts/USER01", "04_privileges"),
        ("/activity", "05_activity"),
        ("/rules", "06_rules"),
        ("/alerts", "07_alerts"),
        ("/prevention", "08_prevention"),
        ("/incidents", "09_incidents"),
        ("/reports", "10_reports"),
    ]:
        resp = page.goto(URL + route)
        page.wait_for_timeout(600)
        check("Page " + route, resp.status == 200 and page.locator("h1").count() == 1)
        shot(page, name)
        if route == "/":
            check(
                "Chart.js renders both charts",
                page.evaluate(
                    "typeof Chart !== 'undefined' && !!Chart.getChart('timeline') && !!Chart.getChart('distribution')"
                ),
            )

    # === 6. KIỂM TRA BẬT/TẮT LUẬT ===
    # Đổi trạng thái rồi đổi lại để phục hồi cấu hình.
    page.goto(URL + "/rules")
    first = page.locator("form[action='/rules/R01'] button")
    initial = first.inner_text()
    first.click()
    check("Rule toggle", first.inner_text() != initial)
    first.click()
    check("Rule restored", first.inner_text() == initial)

    # === 7. KIỂM TRA TÌM KIẾM VÀ ĐỒNG BỘ ===
    page.goto(URL + "/activity")
    page.locator("[name=q]").fill("USER02")
    page.get_by_role("button", name="Search", exact=True).click()
    check("Activity search", "USER02" in page.locator("table").inner_text())

    # Đối chiếu số bản ghi khi đồng bộ liên tiếp; giả thiết không có sự kiện mới phát sinh.
    before = counts()
    page.get_by_role("button", name="Sync now").click()
    page.get_by_role("button", name="Sync now").click()
    after = counts()
    check("Repeated sync no duplicate counts", before == after)

    # === 8. KIỂM TRA XUẤT CSV ===
    # Tải báo cáo hoạt động và đối chiếu số dòng dữ liệu.
    page.goto(URL + "/reports")
    with page.expect_download() as d:
        page.get_by_role("link", name="Export activity").click()
    path = OUT / "activity.csv"
    d.value.save_as(str(path))
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    check("CSV data matches event count", len(rows) == after["events"])
    # CSV is retained locally as evidence, not shared.

    # === 9. KIỂM TRA ĐĂNG XUẤT VÀ LỖI JS ===
    page.get_by_role("button", name="Sign out").click()
    page.goto(URL + "/alerts")
    check("Logout invalidates web session", page.url.endswith("/login"))
    check("No JavaScript runtime errors", not js_errors)
    browser.close()

# === 10. TỔNG HỢP KẾT QUẢ ===
# Lưu JSON minh chứng và trả mã thoát khác 0 nếu có ca FAIL.
summary = {
    "results": results,
    "counts": counts(),
    "javascript_errors": js_errors,
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
}
(OUT / "browser_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary), flush=True)
sys.exit(0 if all(r["pass"] for r in results) else 1)
