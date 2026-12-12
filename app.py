# === 1. THƯ VIỆN VÀ KHỞI TẠO ỨNG DỤNG ===
# Flask xử lý HTTP; oracle_db giao tiếp Oracle; store quản lý SQLite.
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    abort,
    Response,
)
from werkzeug.security import check_password_hash
import secrets, hmac, threading, time, csv, io
from collector import oracle_db as oracle
from detection import RULES
import store
from pathlib import Path

# Tạo ứng dụng và cấu hình cookie phiên đăng nhập.
app = Flask(__name__)
app.config.update(
    SECRET_KEY=oracle.config()["secret"],
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
)

# Tạo các bảng SQLite và luật mặc định nếu chưa có.
store.init()

# Khóa đồng bộ dùng chung giữa luồng nền và nút Sync now.
sync_lock = threading.Lock()
health = {"last": "Not synchronized", "error": ""}


# === 2. THU THẬP LOG VÀ PHÁT HIỆN ===
# Một vòng đồng bộ: đọc Oracle, lưu SQLite và chạy bộ luật trong store.ingest().
def sync():
    with sync_lock:
        try:
            store.ingest(oracle.collect())
            health.update(last=time.strftime("%Y-%m-%d %H:%M:%S"), error="")

        # Lưu lỗi kết nối/thu thập để hiển thị trên giao diện.
        except Exception as e:
            health["error"] = str(e)


# Luồng nền lặp lại sau 10 giây kể từ khi hoàn tất mỗi lần đồng bộ.
def collector_loop():
    while True:
        sync()
        time.sleep(10)


# === 3. KIỂM TRA PHIÊN VÀ CSRF ===
# Mọi route ngoài login/static cần phiên quản trị; POST cần token hợp lệ.
@app.before_request
def auth():
    if request.endpoint not in ("login", "static") and not session.get("admin"):
        return redirect(url_for("login"))
    if request.method == "POST":
        token = session.get("csrf", "")
        if not token or not hmac.compare_digest(token, request.form.get("csrf", "")):
            abort(400)


# Cung cấp token, trạng thái collector và thông tin luật cho template HTML.
@app.context_processor
def context():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return dict(csrf=session["csrf"], health=health, rules=RULES)


# === 4. ĐĂNG NHẬP VÀ ĐĂNG XUẤT WEBSITE ===
# Tài khoản admin của Flask khác với tài khoản ADMIN trong Oracle.
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        # So sánh mật khẩu nhập vào với giá trị băm trong cấu hình cục bộ.
        if request.form.get("username") == "admin" and check_password_hash(
            oracle.config()["web_hash"], request.form.get("password", "")
        ):
            session.clear()
            session["admin"] = "admin"
            return redirect(url_for("dashboard"))
        flash("Invalid credentials")
    return render_template("login.html")


# Xóa phiên đăng nhập để buộc xác thực lại khi mở trang quản trị.
@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# === 5. HÀM HỖ TRỢ VÀ DASHBOARD ===
# Đọc một giá trị thống kê từ SQLite.
def scalar(sql):
    return store.rows(sql)[0]["n"]


# Đọc trạng thái tài khoản Oracle tại thời điểm truy vấn.
def accounts():
    try:
        return oracle.users()
    except Exception as e:
        flash("Oracle: " + str(e))
        return []


# Tổng hợp số liệu từ SQLite và trạng thái tài khoản từ Oracle.
@app.get("/")
def dashboard():
    users = accounts()

    # Các thẻ thống kê ở đầu Dashboard.
    counts = [
        ("Recorded events", scalar("select count(*) n from events")),
        ("Alerts", scalar("select count(*) n from alerts")),
        ("Critical", scalar("select count(*) n from alerts where rule='R03'")),
        ("Open accounts", sum(x["account_status"] == "OPEN" for x in users)),
        ("Locked accounts", sum("LOCKED" in x["account_status"] for x in users)),
    ]

    # Dữ liệu biểu đồ theo ngày, phân bố cảnh báo và danh sách cảnh báo gần đây.
    timeline = store.rows(
        "select substr(event_time,1,10) day,count(*) n from events group by day order by day desc limit 14"
    )[::-1]
    distribution = store.rows("select rule,count(*) n from alerts group by rule")
    recent = store.rows(store.ALERTS + " order by a.id desc limit 8")
    return render_template(
        "dashboard.html",
        title="Overview",
        counts=counts,
        timeline=timeline,
        distribution=distribution,
        recent=recent,
    )


# Hàm dùng chung để render các trang dạng bảng.
def table(title, records, columns, **kw):
    return render_template(
        "table.html", title=title, records=records, columns=columns, **kw
    )


# === 6. QUẢN LÝ DATABASE VÀ QUYỀN ===
# Đọc metadata và trạng thái tài khoản trực tiếp từ Oracle.
@app.get("/database")
def database():
    try:
        details = oracle.info()
    except Exception as e:
        details = {"error": str(e)}
    return render_template(
        "database.html", title="Database management", details=details, users=accounts()
    )


# Chỉ hiển thị quyền của ba tài khoản được giám sát.
@app.get("/accounts/<user>")
def account(user):
    if user not in oracle.LAB:
        abort(404)
    try:
        p = oracle.privileges(user)
    except Exception as e:
        flash(str(e))
        p = []
    return table("Privileges / " + user, p, ["privilege", "grantable", "scope"])


# === 7. NHẬT KÝ HOẠT ĐỘNG ===
# Lọc theo tên tài khoản hoặc hành động; truy vấn events trong SQLite.
@app.get("/activity")
def activity():
    q = request.args.get("q", "").upper()
    return table(
        "Activity monitoring",
        store.rows(
            "select * from events where username like ? or action like ? order by event_time desc limit 500",
            ("%" + q + "%", "%" + q + "%"),
        ),
        [
            "event_time",
            "username",
            "action",
            "object_schema",
            "object_name",
            "return_code",
            "sql_text",
        ],
        search=True,
    )


# === 8. QUẢN LÝ LUẬT PHÁT HIỆN ===
# Đọc danh sách luật và trạng thái enabled.
@app.get("/rules")
def rules_page():
    return render_template(
        "rules.html",
        title="Detection rules",
        items=store.rows("select * from rules order by id"),
    )


# Đảo trạng thái bật/tắt của luật đã được định nghĩa.
@app.post("/rules/<rule>")
def toggle(rule):
    if rule not in RULES:
        abort(404)
    store.change("update rules set enabled=1-enabled where id=?", (rule,))
    return redirect(url_for("rules_page"))


# === 9. CẢNH BÁO BẢO MẬT ===
# Kết hợp bảng alerts và events để lấy thông tin sự kiện liên quan.
@app.get("/alerts")
def alerts():
    return table(
        "Security alerts",
        store.rows(store.ALERTS + " order by a.id desc limit 500"),
        [
            "id",
            "rule",
            "status",
            "event_time",
            "username",
            "action",
            "return_code",
            "sql_text",
        ],
        alert=True,
    )


# Đánh dấu cảnh báo OPEN thành RESOLVED và ghi lịch sử Review.
@app.post("/alerts/<int:aid>/resolve")
def resolve(aid):
    with store.db() as db:
        cur = db.execute(
            "update alerts set status='RESOLVED' where id=? and status='OPEN'", (aid,)
        )
        if cur.rowcount:
            db.execute(
                "insert into incidents(alert_id,username,action,operator,result) select a.id,e.username,'Review',?,'Resolved' from alerts a join events e on e.id=a.event_id where a.id=?",
                (session["admin"], aid),
            )
    return redirect(url_for("alerts"))


# === 10. XỬ LÝ SỰ CỐ ===
# GET hiển thị biểu mẫu; POST kiểm tra và xử lý yêu cầu đã xác nhận.
@app.get("/prevention")
def prevention():
    return render_template(
        "prevention.html",
        title="Attack prevention",
        users=accounts(),
        alerts=store.rows(
            store.ALERTS + " where a.status='OPEN' order by a.id desc limit 100"
        ),
    )


@app.post("/prevention")
def action():

    # Lấy thông tin từ biểu mẫu quản trị.
    user = request.form.get("user")
    op = request.form.get("action")
    priv = request.form.get("priv")

    # Kiểm tra xác nhận, tài khoản thử nghiệm và hành động được phép.
    if request.form.get("confirm") != "yes":
        abort(400)
    if user not in ("USER01", "USER02") or op not in ("lock", "unlock", "revoke"):
        abort(400)
    if op == "revoke" and priv not in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        abort(400)

    # Nếu có liên kết cảnh báo, kiểm tra cảnh báo thuộc tài khoản mục tiêu.
    aid = request.form.get("alert_id", type=int)
    if aid and not store.rows(
        "select a.id from alerts a join events e on a.event_id=e.id where a.id=? and e.username=?",
        (aid, user),
    ):
        abort(400)
    try:

        # Gọi lớp kết nối Oracle; việc thay đổi quyền/trạng thái xảy ra tại Oracle.
        oracle.prevent(user, op, priv)
        result = "SUCCESS"
        if aid:
            store.change("update alerts set status='RESOLVED' where id=?", (aid,))
    except Exception as e:
        result = "FAILED: " + str(e)

    # Ghi kết quả xử lý vào SQLite, kể cả khi Oracle trả lỗi.
    store.change(
        "insert into incidents(alert_id,username,action,operator,result) values(?,?,?,?,?)",
        (
            aid,
            user,
            op + (" " + priv if op == "revoke" and priv else ""),
            session["admin"],
            result,
        ),
    )
    flash(result)
    return redirect(url_for("prevention"))


# === 11. LỊCH SỬ VÀ XUẤT BÁO CÁO ===
# Hiển thị các thao tác quản trị đã lưu.
@app.get("/incidents")
def incidents():
    return table(
        "Incident history",
        store.rows("select * from incidents order by id desc"),
        ["id", "alert_id", "username", "action", "operator", "created", "result"],
    )


@app.get("/reports")
def reports():
    return render_template("reports.html", title="Reports")


# Chọn tập dữ liệu theo loại báo cáo và chuyển thành CSV.
@app.get("/reports/<kind>.csv")
def export(kind):
    queries = {
        "activity": "select * from events order by event_time",
        "alerts": store.ALERTS + " order by a.id",
        "incidents": "select * from incidents order by id",
    }
    if kind not in queries:
        abort(404)
    data = store.rows(queries[kind])
    f = io.StringIO()
    if data:
        w = csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()

        # Thêm dấu nháy trước chuỗi có tiền tố công thức bảng tính.
        for row in data:
            w.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str)
                        and v.startswith(("=", "+", "-", "@", "\t", "\r"))
                        else v
                    )
                    for k, v in row.items()
                }
            )
    return Response(
        "\ufeff" + f.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={kind}.csv"},
    )


# === 12. ĐỒNG BỘ THỦ CÔNG ===
# Nút Sync now gọi cùng hàm sync() với luồng nền.
@app.post("/sync")
def refresh():
    sync()
    flash("Synchronization complete" if not health["error"] else health["error"])
    return redirect(url_for("activity"))


# === 13. ĐIỂM KHỞI CHẠY WEB SERVER ===
# Chạy collector trong daemon thread và Waitress trên localhost.
if __name__ == "__main__":
    from waitress import serve

    threading.Thread(target=collector_loop, daemon=True).start()
    print("ATCSDL monitor: http://127.0.0.1:8765", flush=True)
    serve(app, host="127.0.0.1", port=8765, threads=4)
