# ATCSDL — Giải thích kiến trúc RDBMS Security Monitor

Tài liệu đọc mã nguồn và chuẩn bị bảo vệ đề tài 34: Phát hiện và ngăn chặn các hoạt động độc hại trong các RDBMS.

Đối chiếu mã nguồn ngày 11/12/2026. Thư mục dự án: `E:\ATCSDL`.

## 1. Bài toán mà hệ thống giải quyết

Oracle có sẵn cơ chế xác thực, phân quyền và kiểm toán (auditing). Khi người dùng đăng nhập hoặc thực hiện một thao tác thuộc chính sách kiểm toán, Oracle ghi nhận hoạt động vào nhật ký. Người quản trị có thể truy vấn nhật ký này bằng SQL.

Tuy nhiên, khi số lượng bản ghi tăng lên, việc đọc từng dòng để tìm dấu hiệu bất thường rất mất thời gian. RDBMS Security Monitor tự động thu thập nhật ký, phân tích theo năm luật, hiển thị cảnh báo và hỗ trợ quản trị viên thực hiện biện pháp xử lý.

Hệ thống thực hiện ba nhiệm vụ chính:

- **Monitoring:** thu thập và hiển thị hoạt động Oracle.
- **Detection:** tìm các sự kiện hoặc chuỗi sự kiện thỏa mãn luật phát hiện.
- **Response:** hỗ trợ khóa/mở khóa tài khoản hoặc thu hồi quyền sau khi người quản trị xác nhận.

Oracle vẫn là nơi thực thi SQL, kiểm tra quyền và quyết định thao tác có được phép hay không. Python làm nhiệm vụ giám sát và điều phối.

## 2. Kiến trúc tổng thể

![Kiến trúc tổng thể](docs/architecture/01-overview.svg)

```text
                  LUỒNG HOẠT ĐỘNG CỦA ORACLE

  ADMIN / USER01 / USER02
           |
           | SQL Developer / Python
           v
  +--------------------------------------+
  | Oracle Database FREE                 |
  | Listener: localhost:1521             |
  | PDB: FREEPDB1                        |
  |                                      |
  | ADMIN.ATC_STUDENTS                   |
  | Unified Audit Trail                  |
  | Quyền, trạng thái tài khoản          |
  | LOCK_LAB / ATC_REVOKE                |
  +------------------+-------------------+
                     ^
                     | Kết nối bằng ATC_MONITOR
                     | Đọc audit, metadata / gọi procedure
                     v
  +--------------------------------------+
  | collector/oracle_db.py               |
  | Lớp giao tiếp với Oracle             |
  +------------------+-------------------+
                     |
                     | Danh sách sự kiện
                     v
  +--------------------------------------+       +------------------+
  | store.py                             | ----> | detection.py     |
  | Chuẩn hóa ID, lưu SQLite, gọi luật   | <---- | R01 - R05        |
  +------------------+-------------------+       +------------------+
                     |
                     v
  +--------------------------------------+
  | monitor.sqlite3                      |
  | events / rules / alerts / incidents  |
  +--------------------------------------+

                     GIAO DIỆN QUẢN TRỊ

  Trình duyệt (admin)
           |
           | HTTP 127.0.0.1:8765
           v
  +--------------------------------------+
  | Waitress + Flask (app.py)            |
  | Route, xác thực, đồng bộ, xử lý       |
  +---------------+----------------------+
                  |
                  +--> store.py --> SQLite
                  |
                  +--> collector/oracle_db.py --> Oracle
                  |
                  +--> templates/ + static/ --> HTML/CSS/JS
```

Có hai luồng đọc dữ liệu. Dashboard, Activity Monitoring và Security Alerts chủ yếu đọc SQLite. Database Management đọc Oracle trực tiếp để lấy trạng thái và quyền hiện thời. Khi người quản trị xử lý tài khoản, Flask cũng gọi Oracle trực tiếp qua lớp kết nối.

Đây là một ứng dụng Flask dạng monolith: collector, bộ luật, lưu trữ và giao diện được tổ chức thành các module Python trong cùng dự án. Collector chạy trong một luồng nền của tiến trình web, không phải một microservice riêng.

## 3. Các tài khoản và vai trò

| Tài khoản | Thuộc hệ thống | Chức năng |
|---|---|---|
| ADMIN | Oracle FREEPDB1 | Chủ sở hữu bảng ATC_STUDENTS và thủ tục thu hồi quyền. |
| USER01 | Oracle FREEPDB1 | Người dùng thử nghiệm, có CREATE SESSION, SELECT WITH GRANT OPTION và UPDATE trên bảng mẫu lúc thiết lập. |
| USER02 | Oracle FREEPDB1 | Người dùng thử nghiệm, ban đầu có CREATE SESSION, chưa có SELECT trên bảng mẫu. |
| ATC_MONITOR | Oracle FREEPDB1 | Tài khoản dịch vụ mà Python sử dụng để đọc nhật ký, metadata và gọi hai thủ tục xử lý. |
| ATC_GUARD | Oracle FREEPDB1 | Schema NO AUTHENTICATION, sở hữu thủ tục khóa/mở khóa và có ALTER USER. |
| admin | Website Flask | Tài khoản quản trị website; xác thực bằng mật khẩu của ứng dụng. |

ADMIN của Oracle và admin của Flask là hai danh tính khác nhau. USER01, USER02 đăng nhập qua Oracle SQL Developer hoặc chương trình khách Oracle. Website chỉ có một tài khoản quản trị, chưa triển khai phân quyền Viewer.

SYS/SYSTEM phục vụ thiết lập Oracle ban đầu. Khi website hoạt động bình thường, kết nối nghiệp vụ sử dụng ATC_MONITOR.

## 4. Oracle lưu dữ liệu gì?

### 4.1. Database và PDB

![Cấu trúc Oracle FREEPDB1](docs/architecture/02-oracle.svg)

Oracle FREE sử dụng kiến trúc multitenant. FREEPDB1 là Pluggable Database chứa các schema của bài tập lớn.

```text
Oracle CDB: FREE
    |
    +-- CDB$ROOT
    +-- PDB$SEED
    +-- FREEPDB1
           +-- ADMIN
           |     +-- ATC_STUDENTS
           |     +-- ATC_REVOKE
           +-- USER01
           +-- USER02
           +-- ATC_MONITOR
           +-- ATC_GUARD
                 +-- LOCK_LAB
```

Kết nối Python dùng service name FREEPDB1 tại localhost:1521. Khi listener chạy nhưng chưa nhận đăng ký dịch vụ FREEPDB1, Python có thể báo DPY-6001 (tương đương ORA-12514).

### 4.2. Bảng nghiệp vụ mẫu

Bảng ADMIN.ATC_STUDENTS gồm ID (khóa chính), FULL_NAME và SCORE. Script thiết lập ban đầu tạo ba bản ghi để thực nghiệm quyền đọc và sửa dữ liệu.

### 4.3. Nhật ký kiểm toán

File `sql/002_monitor_setup.sql` định nghĩa ATC_LAB_POLICY cho ADMIN, USER01 và USER02 với các nhóm hành động SELECT, INSERT, UPDATE, DELETE, DROP TABLE, TRUNCATE TABLE, GRANT và REVOKE. Chính sách ORA_LOGIN_LOGOUT có sẵn trong môi trường thực nghiệm cung cấp các bản ghi đăng nhập/đăng xuất đã quan sát.

Nguồn của collector là view UNIFIED_AUDIT_TRAIL. Các trường quan trọng:

| Trường Oracle | Tên trong Python | Ý nghĩa |
|---|---|---|
| EVENT_TIMESTAMP_UTC | event_time | Thời gian UTC. |
| DBUSERNAME | username | Tài khoản thực hiện. |
| ACTION_NAME | action | Loại hoạt động. |
| OBJECT_SCHEMA | object_schema | Schema liên quan. |
| OBJECT_NAME | object_name | Tên đối tượng. |
| RETURN_CODE | return_code | 0: thành công; khác 0: lỗi. |
| SQL_TEXT | sql_text | Nội dung SQL nếu Oracle ghi nhận. |
| USERHOST | userhost | Thông tin máy khách nếu có. |

Collector còn lấy các trường định danh DBID, INSTANCE_ID, SESSIONID, ENTRY_ID và STATEMENT_ID.

Một bản ghi audit có thể là thao tác nghiệp vụ hợp lệ. Cảnh báo chỉ xuất hiện khi sự kiện phù hợp điều kiện của bộ luật.

## 5. Lớp kết nối Oracle: collector/oracle_db.py

Đây là nơi tập trung các thao tác liên quan đến Oracle. Flask và các module khác sử dụng các hàm của file này.

| Hàm | Nhiệm vụ |
|---|---|
| config() | Đọc cấu hình cục bộ từ .local.json. |
| connect() | Tạo kết nối Oracle bằng python-oracledb, đặt call_timeout 10 giây. |
| query() | Thực hiện truy vấn, lấy tên cột, chuyển kết quả sang danh sách dictionary. |
| info() | Đọc tên database, PDB, phiên bản và DSN. |
| users() | Đọc trạng thái ba tài khoản thử nghiệm từ DBA_USERS. |
| privileges(user) | Đọc quyền hệ thống, quyền đối tượng và role cấp trực tiếp. |
| collect() | Truy vấn Unified Audit Trail trong bảy ngày gần nhất. |
| prevent(user, action, priv) | Gọi thủ tục xử lý giới hạn trong phạm vi thử nghiệm. |

Driver dùng chế độ Thin mặc định, giao tiếp trực tiếp với Oracle qua mạng. Các kết nối và cursor được đóng khi kết thúc khối with. Kết quả datetime được chuyển thành chuỗi ISO; giá trị LOB được đọc thành dữ liệu trước khi đưa sang module lưu trữ.

Dữ liệu trả về từ collect() có dạng danh sách dictionary. Ví dụ minh họa cấu trúc (không phải bản ghi trích xuất từ Oracle):

```text
{
  event_time: "2026-12-07T10:00:00",
  username: "USER01",
  action: "SELECT",
  object_schema: "ADMIN",
  object_name: "ATC_STUDENTS",
  return_code: 0,
  ...
}
```

Collector chỉ lọc ba tài khoản được giám sát. Trang quản lý quyền cũng chỉ hiển thị các grant trực tiếp và role được cấp; chưa tính toàn bộ quyền hiệu lực thông qua role lồng nhau hoặc PUBLIC.

## 6. Vì sao dùng thêm SQLite?

![Quan hệ giữa các bảng SQLite](docs/architecture/04-sqlite.svg)

Oracle giữ dữ liệu nghiệp vụ, quyền và nhật ký gốc. SQLite giữ dữ liệu phục vụ ứng dụng giám sát để truy vấn nhanh, lưu cảnh báo và duy trì lịch sử giữa các lần chạy.

SQLite là thư viện có sẵn trong Python, không cần khởi động một database server khác. File vật lý là monitor.sqlite3.

```text
events                         rules
  id (PK)                        id (PK)
  event_time                     enabled
  username                         |
  action                           |
  ...                              |
     |                             |
     +----------> alerts <---------+
                   id (PK)
                   event_id (FK)
                   rule (FK)
                   status
                      |
                      v
                 incidents
                   id (PK)
                   alert_id (FK, có thể NULL)
                   username
                   action
                   operator
                   created
                   result
```

- events: bản ghi audit đã chuẩn hóa.
- rules: trạng thái bật/tắt của từng luật.
- alerts: kết quả sự kiện khớp luật, trạng thái OPEN hoặc RESOLVED.
- incidents: các lần quản trị viên thực hiện hoặc ghi nhận xử lý.

Một sự kiện có thể tạo nhiều cảnh báo nếu thỏa nhiều luật. Một cảnh báo có thể liên kết nhiều lần xử lý; thao tác xử lý độc lập có alert_id là NULL.

### 6.1. Chống ghi trùng

Mỗi lần đồng bộ, Oracle có thể trả lại các bản ghi đã thu thập. Trong store.ingest(), ứng dụng tạo ID bằng SHA-256 từ tổ hợp thời gian, các trường định danh Oracle, hành động, tài khoản, đối tượng và mã kết quả.

```text
Bản ghi Oracle
      |
      v
Tổ hợp các trường nhận diện
      |
      v
SHA-256 --> ID của events
      |
      v
INSERT OR IGNORE
```

Khóa chính events.id ngăn lưu lại ID đã tồn tại. Cặp (event_id, rule) của alerts có ràng buộc UNIQUE để ngăn một luật tạo lại cùng một cảnh báo ở các vòng quét sau.

SHA-256 ở đây phục vụ định danh, không phải chữ ký số chứng minh nguồn gốc hoặc cơ chế chống sửa log. Tính xác thực cần được đối chiếu với Oracle.

### 6.2. Hàm store.ingest()

Quy trình thực tế:

1. Nhận các dòng audit từ oracle.collect().
2. Lọc tài khoản, tạo ID và thêm bản ghi chưa tồn tại.
3. Đọc tất cả sự kiện đã lưu theo event_time, id.
4. Đọc danh sách luật đang bật.
5. Gọi detection.detect(events, enabled).
6. Lưu các cặp sự kiện–luật mới vào alerts.

SQL_TEXT của LOGON và ALTER USER được bỏ khi lưu; các câu SQL khác vẫn có thể chứa dữ liệu nhạy cảm.

Collector lấy bảy ngày gần nhất từ Oracle, nhưng các bản ghi đã nhập vào SQLite không tự hết hạn sau bảy ngày. Cách quét lại toàn bộ tập sự kiện phù hợp lab nhỏ, cần cải tiến nếu dữ liệu tăng lớn.

## 7. Bộ phát hiện: detection.py

File này độc lập với Flask và Oracle. Hàm detect() nhận sự kiện đã sắp xếp theo thời gian và tập ID luật được bật; đầu ra là danh sách cặp (event_id, rule_id).

| Luật | Điều kiện trong mã nguồn | Mức độ |
|---|---|---|
| R01 | Ba LOGON thất bại liên tiếp của cùng tài khoản trong hai phút. | HIGH |
| R02 | RETURN_CODE thuộc 942, 1031, 2004. | HIGH |
| R03 | ACTION_NAME là DROP TABLE hoặc TRUNCATE TABLE. | CRITICAL |
| R04 | ACTION_NAME bắt đầu bằng GRANT, tài khoản USER01 hoặc USER02. | HIGH |
| R05 | Ba sự kiện đáng ngờ của cùng tài khoản trong năm phút. | MEDIUM |

R02 sử dụng mã trong audit. Trong kiểm thử trước đây, Oracle trả ORA-00942 hoặc ORA-41900 cho chương trình khách nhưng audit ghi 2004. Vì vậy bộ luật bổ sung 2004.

### 7.1. Cửa sổ thời gian của R01

Bộ luật duy trì một deque (hàng đợi hai đầu) cho mỗi tài khoản. Khi LOGON thất bại, thêm thời điểm sự kiện; loại những phần tử cũ hơn hai phút tính từ sự kiện hiện tại. Nếu hàng đợi có đúng ba phần tử, tạo kết quả R01. LOGON thành công xóa hàng đợi của tài khoản.

Ví dụ minh họa thuật toán:

```text
10:00:00  USER02  LOGON thất bại  --> [10:00:00]
10:00:20  USER02  LOGON thất bại  --> [10:00:00, 10:00:20]
10:00:40  USER02  LOGON thất bại  --> 3 phần tử --> R01
10:01:00  USER02  LOGON thành công --> []
```

### 7.2. R05 tương quan sự kiện

R05 dùng deque riêng với cửa sổ năm phút. Một sự kiện được coi là đáng ngờ nếu khớp bất kỳ điều kiện R01–R04 hoặc là LOGON thất bại. Mỗi sự kiện được đưa vào hàng đợi tối đa một lần, kể cả khi khớp nhiều luật.

R01 và R05 phát cảnh báo khi số phần tử sau khi cập nhật bằng đúng 3. Nếu hàng đợi tăng lên 4, luật không phát thêm cảnh báo tại sự kiện đó. Đây là đặc điểm thiết kế hiện tại, không phải cơ chế chấm điểm rủi ro liên tục.

### 7.3. Bật/tắt luật

Bộ luật vẫn tính các điều kiện và hàng đợi, sau đó lọc kết quả theo tập enabled. Vì vậy tắt R01 chỉ dừng lưu cảnh báo R01; sự kiện vẫn có thể đóng góp vào R05.

Bật lại luật có thể tạo cảnh báo từ nhật ký cũ do mỗi vòng đồng bộ chạy lại detection trên tập dữ liệu đã lưu. Các cảnh báo có sẵn vẫn được giữ nguyên.

## 8. Website: app.py

Waitress lắng nghe HTTP ở 127.0.0.1:8765 và chuyển yêu cầu vào Flask. Flask gọi các hàm Python để lấy dữ liệu, dùng Jinja tạo HTML rồi trả kết quả cho trình duyệt.

| URL | Hàm | Nguồn dữ liệu hoặc tác vụ |
|---|---|---|
| /login | login() | Kiểm tra mật khẩu web. |
| / | dashboard() | SQLite và trạng thái tài khoản Oracle. |
| /database | database() | Thông tin Oracle trực tiếp. |
| /accounts/{user} | account() | Quyền của tài khoản Oracle. |
| /activity | activity() | events trong SQLite, có tìm kiếm. |
| /rules | rules_page() | Bảng rules. |
| POST /rules/{rule} | toggle() | Đảo trạng thái enabled. |
| /alerts | alerts() | alerts kết hợp events. |
| POST /alerts/{aid}/resolve | resolve() | Đánh dấu RESOLVED và lưu Review. |
| /prevention | prevention() | Tài khoản Oracle và cảnh báo đang mở. |
| POST /prevention | action() | Xác nhận, gọi xử lý Oracle, lưu kết quả. |
| /incidents | incidents() | Lịch sử xử lý trong SQLite. |
| /reports | reports() | Trang xuất CSV. |
| /reports/{kind}.csv | export() | Xuất activity, alerts hoặc incidents. |
| POST /sync | refresh() | Đồng bộ ngay. |
| POST /logout | logout() | Xóa phiên đăng nhập. |

Đăng nhập kiểm tra password hash bằng Werkzeug; Flask session cookie có chữ ký, HttpOnly và SameSite Strict. before_request kiểm tra phiên quản trị và CSRF token cho các yêu cầu POST.

Giao diện nằm trong templates/ và static/. Bootstrap hỗ trợ giao diện, Chart.js hiển thị biểu đồ từ các số liệu backend cung cấp. Biểu đồ không sinh dữ liệu mới.

## 9. Hệ thống tự động đồng bộ thế nào?

![Luồng thu thập và phân tích audit](docs/architecture/03-sync.svg)

Khi chạy app.py, chương trình khởi tạo SQLite và tạo một daemon thread chạy collector_loop(). Luồng chính chạy Waitress.

```text
app.py
   |
   +-- Main thread: Waitress / Flask
   |       +-- Phục vụ trang web và nhận thao tác
   |
   +-- Collector thread
           |
           +-- sync()
           |      +-- oracle.collect()
           |      +-- store.ingest()
           |      +-- detection.detect()
           |
           +-- sleep(10 giây)
           +-- lặp lại
```

sync_lock đảm bảo collector và nút Sync now không chạy đồng thời trong cùng tiến trình. Nếu Oracle gặp lỗi, sync() ghi thông báo vào health["error"]. Sau vòng tiếp theo, chương trình thử kết nối lại. Nếu thành công, trạng thái lỗi được xóa.

Chu kỳ thực tế là thời gian xử lý một lần đồng bộ cộng 10 giây. Giao diện cần tải lại trang để thấy số liệu mới; hiện tại không dùng WebSocket.

## 10. Cơ chế ngăn chặn và quyền của ATC_MONITOR

![Luồng xử lý của quản trị viên](docs/architecture/05-response.svg)

Flask không đăng nhập Oracle bằng SYS hay SYSTEM. ATC_MONITOR có CREATE SESSION, AUDIT_VIEWER, quyền đọc một số view từ điển và EXECUTE trên hai thủ tục PL/SQL.

```text
Quản trị viên web xác nhận
          |
          v
POST /prevention
          |
          +-- kiểm tra phiên / CSRF / tham số
          |
          v
oracle_db.prevent()
          |
          v
Kết nối Oracle bằng ATC_MONITOR
          |
          +-- ATC_GUARD.LOCK_LAB
          |
          +-- ADMIN.ATC_REVOKE
          |
          v
Oracle kiểm tra và thực thi biện pháp
          |
          v
Flask lưu kết quả vào incidents
```

ATC_GUARD.LOCK_LAB sử dụng quyền của schema định nghĩa thủ tục (AUTHID DEFINER). Schema ATC_GUARD có ALTER USER; thủ tục giới hạn mục tiêu USER01 và USER02, chỉ cho phép khóa/mở khóa.

ADMIN.ATC_REVOKE cũng sử dụng AUTHID DEFINER. ADMIN sở hữu bảng ATC_STUDENTS. Thủ tục giới hạn tài khoản mục tiêu và bốn quyền SELECT, INSERT, UPDATE, DELETE trên đúng bảng này.

Cách phân tách giúp backend có quyền gọi nghiệp vụ xử lý đã giới hạn mà không cần cấp trực tiếp toàn bộ quyền quản trị Oracle. Kiểm tra tham số tại Oracle bổ sung cho kiểm tra ở Flask. ADMIN không thuộc danh sách tài khoản được khóa hoặc thu hồi quyền qua website.

Khóa tài khoản ngăn kết nối mới, các phiên Oracle đã tồn tại vẫn có thể hoạt động. Thu hồi quyền tác động đến quyền đối tượng thực tế. Website không tự động khóa khi có cảnh báo. Việc đánh dấu RESOLVED chỉ cập nhật trạng thái xử lý; không mặc nhiên đồng nghĩa sự cố đã được điều tra đầy đủ.

Lưu ý thiết kế: Oracle và SQLite là hai hệ quản trị độc lập. Thao tác Oracle và ghi lịch sử SQLite chưa được điều phối bằng một giao dịch phân tán; nếu ứng dụng gặp sự cố giữa hai bước, trạng thái và lịch sử có thể cần đối chiếu lại.

## 11. Luồng minh họa: một hoạt động được Oracle ghi nhận

Giả sử USER01 thực hiện một SELECT hợp lệ trên bảng mẫu:

1. Oracle xác thực phiên USER01, kiểm tra quyền SELECT và trả kết quả.
2. Chính sách kiểm toán ghi nhận hành động SELECT với RETURN_CODE = 0.
3. oracle.collect() lấy bản ghi từ UNIFIED_AUDIT_TRAIL.
4. store.ingest() tạo ID và lưu events.
5. detection.detect() kiểm tra sự kiện. SELECT thành công đơn lẻ không khớp các luật hiện tại.
6. Activity Monitoring hiển thị bản ghi; Dashboard tăng số sự kiện.

Nếu xuất hiện một sự kiện khớp luật, detection trả về thêm một cặp ID sự kiện và ID luật. store.py ghi vào alerts, Security Alerts hiển thị cảnh báo và gợi ý xử lý.

Điểm quan trọng khi bảo vệ: audit gốc được Oracle sinh ra. Script thực nghiệm chủ động tạo thao tác trong lab; không thêm log giả vào monitor.sqlite3. Dữ liệu giả lập trong unit test được dùng riêng để kiểm tra thuật toán.

Ngày 08/12/2026, một lần đối chiếu trong quá trình làm bài đã ghi nhận 52/52 ID sự kiện trong SQLite khớp dữ liệu Oracle tại thời điểm đó. Đây là kết quả lịch sử, không phải số liệu mới được đo khi viết tài liệu này.

## 12. Khởi động và thiết lập

![Luồng khởi động ứng dụng](docs/architecture/06-startup.svg)

```text
run.bat
   |
   +-- Kiểm tra .venv và .local.json
   +-- launcher.py
          +-- Kiểm tra Oracle bằng ATC_MONITOR
          +-- Kiểm tra PDB, tài khoản và quyền audit
          +-- Nếu Oracle lỗi kết nối đã nhận diện:
          |      yêu cầu UAC cho helper sửa Oracle
          +-- Kiểm tra web server tại cổng 8765
          +-- Tái sử dụng server hoặc khởi chạy app.py
          +-- Mở trình duyệt
```

launcher.py được viết riêng cho cài đặt Oracle FREE trên máy này. Nó kiểm tra cấu hình, chỉ xử lý dịch vụ Oracle FREE và listener tương ứng. Nếu cần quyền quản trị Windows, helper yêu cầu UAC; không nên chạy toàn bộ launcher bằng Administrator. Với lỗi không nhận diện được hoặc cổng bị ứng dụng khác chiếm, chương trình dừng và ghi nhật ký.

Các file thiết lập ban đầu là setup.bat, provision.py và sql/001_create_users.sql, sql/002_monitor_setup.sql. Đây là bước tạo tài khoản, dữ liệu và quyền, không cần chạy lại mỗi lần sử dụng. Script provisioning không có cơ chế rollback toàn bộ nếu lỗi giữa chừng.

Để sử dụng trên máy đã cấu hình, mở run.bat, sau đó truy cập http://127.0.0.1:8765. Thông tin đăng nhập web nằm trong login.txt. Không chia sẻ login.txt hoặc .local.json.

Nhật ký vận hành:
- docs/startup.log: kiểm tra và khôi phục lúc khởi động.
- docs/webserver.log: đầu ra của web server do launcher khởi chạy.
- monitor.sqlite3: dữ liệu giám sát đã nhập, cảnh báo và lịch sử.

## 13. Kiểm thử và nguồn minh chứng

- tests/test_rules.py: năm kiểm thử đơn vị, gồm điều kiện luật, mã audit 2004, reset hàng đợi, vô hiệu hóa luật, cửa sổ thời gian.
- tests/browser_acceptance.py: kiểm thử Chrome thật, đăng nhập, route, biểu đồ, bộ lọc, đồng bộ và CSV.
- tests/browser_response.py: kiểm thử phản ứng trên trình duyệt và xác minh trạng thái Oracle, có bước phục hồi quyền và tài khoản.
- docs/evidence/: các ảnh chụp và kết quả kiểm thử đã lưu.

Chạy kiểm thử đơn vị từ PowerShell tại E:\ATCSDL:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Các kiểm thử tích hợp tác động tới tài khoản và quyền Oracle thử nghiệm; chỉ chạy khi cần thực nghiệm và có điều kiện phục hồi. Không chạy trên cơ sở dữ liệu nghiệp vụ.

## 14. Thứ tự nên đọc mã nguồn

| Thứ tự | File | Cần hiểu |
|---|---|---|
| 1 | sql/002_monitor_setup.sql | Chính sách audit, schema, quyền, thủ tục xử lý. |
| 2 | collector/oracle_db.py | Python kết nối và lấy dữ liệu Oracle thế nào. |
| 3 | store.py | SQLite, ID, chống trùng, gọi bộ luật. |
| 4 | detection.py | Năm điều kiện phát hiện, deque, cửa sổ thời gian. |
| 5 | app.py | sync(), collector_loop(), các route và action(). |
| 6 | templates/, static/ | Cách backend truyền dữ liệu cho giao diện. |
| 7 | launcher.py | Kiểm tra môi trường trước khi chạy ứng dụng. |
| 8 | tests/ | Cách xác minh chức năng và thuật toán. |

Nên đọc theo luồng dữ liệu thay vì đọc lần lượt mọi dòng HTML. Khi đã hiểu collector -> store -> detection -> Flask, việc tìm phần code của từng chức năng sẽ dễ hơn.

## 15. Các câu hỏi thường gặp khi bảo vệ

**Oracle có tự phát hiện các luật R01–R05 không?**  
Oracle ghi nhật ký và thực thi quyền. Bộ luật R01–R05 được viết bằng Python và phân tích dữ liệu đã thu thập.

**Vì sao website không kết nối bằng ADMIN?**  
ATC_MONITOR được cấp các quyền đọc và gọi thủ tục cần thiết. ADMIN giữ vai trò chủ sở hữu dữ liệu thử nghiệm; SYS/SYSTEM dùng cho thiết lập.

**Tại sao vừa có Oracle vừa có SQLite?**  
Oracle là nguồn dữ liệu nghiệp vụ, audit và quyền. SQLite lưu trạng thái ứng dụng giám sát, cảnh báo và lịch sử để các lần chạy tiếp theo có thể sử dụng lại.

**Tắt website có mất log không?**  
Oracle vẫn ghi nhật ký theo chính sách nếu database hoạt động. SQLite giữ dữ liệu đã nhập. Khi chạy lại, collector đọc cửa sổ bảy ngày và bổ sung bản ghi chưa có.

**Ứng dụng có chặn SQL Injection không?**  
Chưa có luật chuyên biệt phát hiện SQL Injection hoặc proxy chặn truy vấn trước khi thực thi. Hệ thống phân tích hoạt động đã được Oracle ghi nhận.

**Cảnh báo CRITICAL có nghĩa chắc chắn có tấn công không?**  
R03 đánh dấu DROP/TRUNCATE theo chính sách lab; cần xem xét bối cảnh nghiệp vụ để xác định có vi phạm hay không.

**Vì sao không tự động khóa tài khoản?**  
Cảnh báo có thể nhầm với thao tác hợp lệ. Thiết kế yêu cầu quản trị viên xác nhận trước khi thay đổi quyền hoặc trạng thái tài khoản.

## 16. Giới hạn hiện tại và điểm cần cải tiến

- Giám sát ba tài khoản trên một PDB; chưa giám sát toàn bộ RDBMS hoặc nhiều máy chủ.
- Năm luật dựa trên điều kiện cố định, chưa có tập dữ liệu đủ lớn để đo precision/recall; chưa dùng mức LOW.
- Quét lại dữ liệu đã lưu mỗi vòng, chưa có watermark và chính sách lưu trữ lâu dài.
- Chỉ hỗ trợ khóa/mở khóa hai tài khoản và thu hồi quyền trên bảng mẫu; không kết thúc phiên đang chạy.
- Chỉ có một vai trò admin trên web, chạy HTTP cục bộ; chưa có TLS, MFA, giới hạn thử mật khẩu hoặc quyền Viewer.
- Khi Oracle mất kết nối, các trang đọc SQLite vẫn có thể hiển thị dữ liệu cũ. Số tài khoản OPEN/LOCKED trên Dashboard có thể về 0 do truy vấn trạng thái thất bại; cần xem trạng thái Collector error để phân biệt với số liệu thật.
- Thao tác Oracle và ghi lịch sử SQLite cần cơ chế đối chiếu nếu ứng dụng gặp lỗi giữa chừng.

Tài liệu này mô tả mã nguồn đã đọc trên máy ngày 11/12/2026. Không thực hiện chạy demo, thay đổi cấu hình, thu hồi quyền, khởi động lại Oracle hay lấy số liệu thực nghiệm mới trong lượt viết README này.

Hướng dẫn vận hành ngắn bằng tiếng Anh vẫn nằm trong README.md. Báo cáo Word và các hình thiết kế nằm trong docs/.
