# === 1. CẤU HÌNH KẾT NỐI ORACLE ===
import json
from pathlib import Path
import oracledb

ROOT = Path(__file__).resolve().parents[1]
# Danh sách tài khoản mà hệ thống theo dõi.
LAB = ("ADMIN", "USER01", "USER02")


# Đọc DSN và thông tin tài khoản dịch vụ từ file riêng của dự án.
def config():
    return json.loads((ROOT / ".local.json").read_text(encoding="utf-8-sig"))


# === 2. TẠO PHIÊN ORACLE ===
def connect():
    c = config()
    # Driver gửi yêu cầu xác thực tới Oracle, kết quả là đối tượng Connection.
    conn = oracledb.connect(user=c["db_user"], password=c["db_password"], dsn=c["dsn"]) # cái này lấy từ .local.json, thực tế là kết nối qua ATC_MONITOR trong FREEPDB1
    # Giới hạn mỗi lần gọi cơ sở dữ liệu ở 10000 ms.
    conn.call_timeout = 10000
    return conn


# === 3. HÀM TRUY VẤN DÙNG CHUNG ===
def query(sql, **params):
    with connect() as c, c.cursor() as cur:
        # Thực thi SQL với tham số bind; cursor.description chứa tên các cột.
        cur.execute(sql, params)
        names = [d[0].lower() for d in cur.description]

        # Chuyển LOB thành giá trị đọc được, datetime thành chuỗi ISO.
        def value(x):
            if isinstance(x, oracledb.LOB):
                return x.read()
            if hasattr(x, "isoformat"):
                return x.isoformat()
            return x

        # Ghép tên cột với giá trị tương ứng; trả về list[dict] cho store hoặc Flask.
        return [dict(zip(names, map(value, row))) for row in cur]


# === 4. METADATA VÀ PHÂN QUYỀN ===
def info():
    with connect() as c, c.cursor() as cur:
        cur.execute("select name,sys_context('USERENV','CON_NAME') from v$database")
        name, pdb = cur.fetchone()
        return dict(name=name, pdb=pdb, version=c.version, dsn=config()["dsn"])


# DBA_USERS cung cấp trạng thái, profile và thời điểm tạo của ba tài khoản.
def users():
    return query(
        "select username,account_status,profile,created from dba_users where username in ('ADMIN','USER01','USER02') order by username"
    )


# UNION ALL ghép quyền hệ thống, quyền đối tượng và role cấp trực tiếp.
def privileges(user):
    if user not in LAB:
        raise ValueError("Unknown lab user")
    return query(
        """select privilege,admin_option as grantable,'SYSTEM' as scope from dba_sys_privs where grantee=:u
      union all select privilege,grantable,owner||'.'||table_name from dba_tab_privs where grantee=:u
      union all select granted_role,admin_option,'ROLE' from dba_role_privs where grantee=:u""",
        u=user,
    )


# === 5. THU THẬP NHẬT KÝ ===
# app.sync() gọi hàm này; kết quả chuyển vào store.ingest().
# SQL lấy audit của 3 tài khoản trong 7 ngày, sắp xếp theo thời gian và ID nguồn.
def collect():
    return query(
        """select event_timestamp_utc as event_time,dbusername as username,action_name as action,
      object_schema,object_name,return_code,sql_text,sessionid,entry_id,statement_id,instance_id,dbid,userhost
      from unified_audit_trail where dbusername in ('ADMIN','USER01','USER02')
      and event_timestamp_utc >= sys_extract_utc(systimestamp)-interval '7' day
      order by event_timestamp_utc,instance_id,sessionid,entry_id,statement_id"""
    )


# === 6. GIAO TIẾP VỚI THỦ TỤC XỬ LÝ ===
# Chỉ cho phép thao tác đã định nghĩa đối với tài khoản thử nghiệm.
def prevent(user, action, priv=None):
    if user not in ("USER01", "USER02"):
        raise ValueError("Only test accounts may be modified")
    with connect() as c, c.cursor() as cur:
        # Chọn thủ tục Oracle tương ứng; quyền thực thi nằm trong Oracle.
        if action in ("lock", "unlock"):
            cur.callproc("ATC_GUARD.LOCK_LAB", [user, int(action == "lock")])
        elif action == "revoke" and priv in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            cur.callproc("ADMIN.ATC_REVOKE", [user, priv])
        else:
            raise ValueError("Unsupported operation")
        # Hoàn tất giao dịch kết nối (DDL/DCL Oracle có cơ chế commit riêng).
        c.commit()
