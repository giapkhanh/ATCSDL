# === 1. ĐỊNH NGHĨA BỘ LUẬT ===
from datetime import datetime, timedelta
from collections import defaultdict, deque

# Mỗi ID luật ánh xạ tới (tên, mức độ, điều kiện, khuyến nghị).
RULES = {
    "R01": (
        "Repeated login failures",
        "HIGH",
        "3 consecutive failures within 2 minutes",
        "Verify identity; consider locking account",
    ),
    "R02": (
        "Unauthorized access",
        "HIGH",
        "Audit code 2004 / 942 / 1031 (potential access violation)",
        "Review object privileges",
    ),
    "R03": (
        "Dangerous SQL",
        "CRITICAL",
        "DROP TABLE or TRUNCATE TABLE",
        "Check whether operation was authorized",
    ),
    "R04": (
        "Privilege abuse",
        "HIGH",
        "GRANT by USER01 or USER02",
        "Review and revoke inappropriate grants",
    ),
    "R05": (
        "Suspicious burst",
        "MEDIUM",
        "3 suspicious events within 5 minutes",
        "Investigate related activity",
    ),
}


# === 2. PHÂN TÍCH SỰ KIỆN ===
# Đầu vào events đã sắp theo thời gian; enabled là tập ID luật bật.
def detect(events, enabled):
    # failed: hàng đợi LOGON lỗi theo user; suspicious: hàng đợi sự kiện đáng ngờ.
    # alerts chứa các cặp ID sự kiện và ID luật.
    failed = defaultdict(deque)
    suspicious = defaultdict(deque)
    alerts = []
    # Duyệt từng sự kiện, lấy username, action, return_code và thời điểm.
    for e in events:
        u = e["username"]
        a = e["action"]
        code = int(e["return_code"] or 0)
        t = datetime.fromisoformat(e["event_time"])
        # Danh sách luật thỏa điều kiện ở sự kiện hiện tại.
        hits = []
        # === R01: CỬA SỔ THỜI GIAN XÁC THỰC ===
        if a == "LOGON":
            q = failed[u]
            # LOGON thành công xóa chuỗi thất bại của tài khoản này.
            if code == 0:
                q.clear()
            else:
                # Thêm thời điểm mới; loại những thời điểm cũ hơn 2 phút.
                # Chỉ phát hiện khi số phần tử còn lại bằng đúng 3.
                q.append(t)
                while q and q[0] < t - timedelta(minutes=2):
                    q.popleft()
                if len(q) == 3:
                    hits.append("R01")
        # === R02: MÃ LỖI KIỂM TOÁN LIÊN QUAN QUYỀN ===
        if code in (942, 1031, 2004):
            hits.append("R02")
        # === R03: THAO TÁC DDL CẦN RÀ SOÁT ===
        if a in ("DROP TABLE", "TRUNCATE TABLE"):
            hits.append("R03")
        # === R04: HOẠT ĐỘNG CẤP QUYỀN CỦA USER THỬ NGHIỆM ===
        if a.startswith("GRANT") and u in ("USER01", "USER02"):
            hits.append("R04")
        # === R05: TƯƠNG QUAN SỰ KIỆN ===
        # Sự kiện khớp R01-R04 hoặc LOGON thất bại được đưa vào hàng đợi 5 phút.
        # Mỗi sự kiện chỉ được tính một lần, dù khớp nhiều luật.
        if hits or (a == "LOGON" and code):
            q = suspicious[u]
            q.append(t)
            while q and q[0] < t - timedelta(minutes=5):
                q.popleft()
            if len(q) == 3:
                hits.append("R05")
        # === 3. LỌC KẾT QUẢ ===
        # Chỉ trả cảnh báo thuộc luật đang bật. Việc tắt luật không xóa điều kiện đóng góp vào R05.
        for rule in hits:
            if rule in enabled:
                alerts.append((e["id"], rule))
    # store.ingest() sẽ lưu các cặp này vào SQLite.
    return alerts
