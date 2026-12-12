# === 1. KHO DỮ LIỆU GIÁM SÁT ===
# Oracle giữ audit gốc, SQLite lưu bản sao và trạng thái ứng dụng.
import sqlite3, json, hashlib
from pathlib import Path
from detection import RULES, detect

ROOT = Path(__file__).resolve().parent


# Mở file monitor.sqlite3; timeout là thời gian chờ khóa SQLite.
def db():
    c = sqlite3.connect(ROOT / "monitor.sqlite3", timeout=20)
    # Cho phép đọc giá trị cột theo tên; bật kiểm tra khóa ngoại.
    c.row_factory = sqlite3.Row
    c.execute("pragma foreign_keys=on")
    return c


# === 2. KHỞI TẠO SCHEMA ===
# CREATE IF NOT EXISTS giữ nguyên dữ liệu nếu bảng đã tồn tại.
# events: audit; rules: bật/tắt; alerts: cặp sự kiện-luật; incidents: lịch sử xử lý.
def init():
    with db() as c:
        c.executescript("""
        create table if not exists events(id text primary key,event_time text not null,username text,action text,object_schema text,object_name text,return_code integer,sql_text text,userhost text);
        create table if not exists rules(id text primary key,enabled integer not null default 1);
        create table if not exists alerts(id integer primary key,event_id text references events(id),rule text references rules(id),status text default 'OPEN',unique(event_id,rule));
        create table if not exists incidents(id integer primary key,alert_id integer references alerts(id),username text,action text,operator text,created text default current_timestamp,result text);
        """)
        # Bổ sung ID luật mặc định, giữ trạng thái luật đã có.
        c.executemany("insert or ignore into rules(id) values(?)", [(r,) for r in RULES])


# === 3. NHẬP AUDIT VÀ CHẠY BỘ PHÁT HIỆN ===
# rows là danh sách dictionary do oracle.collect() trả về.
def ingest(rows):
    with db() as c:
        # Duyệt từng bản ghi, chỉ giữ tài khoản thuộc lab.
        for r in rows:
            if r["username"] not in ("ADMIN", "USER01", "USER02"):
                continue
            # Tạo ID SHA-256 từ các trường định danh và nội dung sự kiện.
            # ID giúp nhận ra cùng bản ghi ở lần đồng bộ tiếp theo; không phải chữ ký số.
            key = hashlib.sha256(
                json.dumps(
                    [
                        r[k]
                        for k in (
                            "event_time",
                            "dbid",
                            "instance_id",
                            "sessionid",
                            "entry_id",
                            "statement_id",
                            "action",
                            "username",
                            "object_schema",
                            "object_name",
                            "return_code",
                        )
                    ],
                    default=str,
                ).encode()
            ).hexdigest()
            # Thêm sự kiện mới; khóa chính id ngăn trùng.
            # Không lưu SQL_TEXT của LOGON/ALTER USER.
            c.execute(
                "insert or ignore into events values(?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    r["event_time"],
                    r["username"],
                    r["action"],
                    r["object_schema"],
                    r["object_name"],
                    r["return_code"],
                    None if r["action"] in ("LOGON", "ALTER USER") else r["sql_text"],
                    r["userhost"],
                ),
            )
        # Đọc lại toàn bộ sự kiện đã lưu, sắp thứ tự để tính cửa sổ thời gian.
        events = [dict(r) for r in c.execute("select * from events order by event_time,id")]
        # Lấy tập ID luật đang bật từ bảng rules.
        enabled = {r[0] for r in c.execute("select id from rules where enabled=1")}
        # detect() trả về (event_id, rule); UNIQUE ngăn trùng cảnh báo.
        c.executemany(
            "insert or ignore into alerts(event_id,rule) values(?,?)",
            detect(events, enabled),
        )


# === 4. TRUY VẤN CHO GIAO DIỆN ===
# Đọc dữ liệu SQLite, trả list[dict].
def rows(sql, params=()):
    with db() as c:
        return [dict(r) for r in c.execute(sql, params)]


# Thực thi truy vấn ghi; context manager commit khi thành công, rollback khi lỗi.
def change(sql, params=()):
    with db() as c:
        c.execute(sql, params)


# SQL dùng chung để ghép thông tin cảnh báo với sự kiện nguồn.
ALERTS = "select a.id,a.rule,a.status,e.* from alerts a join events e on e.id=a.event_id"
