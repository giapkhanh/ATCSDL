# === 1. CHUẨN BỊ UNIT TEST ===
# Chỉ kiểm tra thuật toán Python bằng dữ liệu giả lập; không kết nối Oracle hay ghi SQLite.
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection import detect, RULES


# === 2. TẠO DỮ LIỆU ĐẦU VÀO ===
# Hàm tạo một sự kiện mẫu với tài khoản, thời gian, hành động và mã kết quả.
def ev(i, a, code=0, u="USER01", minute=0):
    return dict(
        id=str(i),
        username=u,
        action=a,
        return_code=code,
        event_time=f"2026-12-07T10:{minute:02d}:{i:02d}",
    )


# === 3. CÁC CA KIỂM THỬ BỘ LUẬT ===
class RulesTest(unittest.TestCase):

    # Kiểm tra tập dữ liệu có thể kích hoạt đủ năm luật.
    def test_all(self):
        events = [
            ev(1, "LOGON", 1017),
            ev(2, "LOGON", 1017),
            ev(3, "LOGON", 1017),
            ev(4, "SELECT", 942),
            ev(5, "DROP TABLE"),
            ev(6, "GRANT"),
        ]
        self.assertEqual({r for _, r in detect(events, RULES)}, set(RULES))

    # Kiểm tra R02 với mã RETURN_CODE = 2004 quan sát trong Oracle.
    def test_oracle_audit_violation(self):
        self.assertIn(("1", "R02"), detect([ev(1, "SELECT", 2004)], RULES))

    # Kiểm tra LOGON thành công làm đặt lại chuỗi thất bại của R01.
    def test_reset(self):
        events = [
            ev(1, "LOGON", 1017),
            ev(2, "LOGON"),
            ev(3, "LOGON", 1017),
            ev(4, "LOGON", 1017),
        ]
        self.assertNotIn("R01", {r for _, r in detect(events, RULES)})

    # Kiểm tra không trả cảnh báo khi tập luật enabled rỗng.
    def test_disabled(self):
        self.assertEqual(detect([ev(1, "DROP TABLE")], set()), [])

    # Kiểm tra các lần thất bại cách nhau quá hai phút không kích hoạt R01.
    def test_window(self):
        self.assertNotIn(
            "R01",
            {
                r
                for _, r in detect(
                    [
                        ev(1, "LOGON", 1017, minute=0),
                        ev(2, "LOGON", 1017, minute=3),
                        ev(3, "LOGON", 1017, minute=6),
                    ],
                    RULES,
                )
            },
        )


# === 4. CHẠY UNIT TEST TRỰC TIẾP ===
if __name__ == "__main__":
    unittest.main()
