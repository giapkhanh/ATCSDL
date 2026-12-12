# ATCSDL — Tài liệu bàn giao và đọc hiểu mã nguồn từ số 0

**Đề tài 34: Phát hiện và ngăn chặn các hoạt động độc hại trong RDBMS**  
Đối chiếu mã nguồn trên máy ngày 12/12/2026. Tài liệu độc lập với báo cáo Word và README vận hành. Không cần đọc hai tài liệu kia trước.

> Đọc theo thứ tự. Mỗi chương chỉ sử dụng các khái niệm đã giới thiệu hoặc giải thích ngay khi xuất hiện. Không chạy lại các bước thiết lập trên môi trường đã hoạt động. Các ví dụ dữ liệu không phải kết quả đo mới. Các sơ đồ thể hiện quan hệ cụ thể, không phải mô tả thuật toán nội bộ Oracle.

## Mục lục và đường đi

- [01. Bài toán và ví dụ xuyên suốt](#01-bài-toán-và-ví-dụ-xuyên-suốt)
- [02. Môi trường chạy và các khái niệm Oracle](#02-môi-trường-chạy-và-các-khái-niệm-oracle)
- [03. Phase 1 — Tạo người dùng và dữ liệu](#03-phase-1--tạo-người-dùng-và-dữ-liệu)
- [04. Phase 1 — Cơ chế bảo mật và cấu hình](#04-phase-1--cơ-chế-bảo-mật-và-cấu-hình)
- [05. Phase 2 — Khởi động ứng dụng](#05-phase-2--khởi-động-ứng-dụng)
- [06. Python kết nối và truy vấn Oracle](#06-python-kết-nối-và-truy-vấn-oracle)
- [07. Website và chức năng Database Management](#07-website-và-chức-năng-database-management)
- [08. Oracle sinh nhật ký như thế nào](#08-oracle-sinh-nhật-ký-như-thế-nào)
- [09. Thu thập và chuyển đổi một bản ghi](#09-thu-thập-và-chuyển-đổi-một-bản-ghi)
- [10. SQLite và việc nhập dữ liệu](#10-sqlite-và-việc-nhập-dữ-liệu)
- [11. Bộ luật phát hiện](#11-bộ-luật-phát-hiện)
- [12. Từ dữ liệu đến các trang web](#12-từ-dữ-liệu-đến-các-trang-web)
- [13. Xử lý tài khoản và cảnh báo](#13-xử-lý-tài-khoản-và-cảnh-báo)
- [14. Đọc hiểu các ca thực nghiệm và kiểm thử](#14-đọc-hiểu-các-ca-thực-nghiệm-và-kiểm-thử)
- [15. Vận hành và giới hạn](#15-vận-hành-và-giới-hạn)
- [16. Bản đồ mã nguồn và đối chiếu báo cáo](#16-bản-đồ-mã-nguồn-và-đối-chiếu-báo-cáo)

## 01. Bài toán và ví dụ xuyên suốt

Hãy tưởng tượng có một phòng đào tạo lưu thông tin sinh viên trong cơ sở dữ liệu. Người quản lý dữ liệu có quyền tạo bảng và cấp quyền. Nhân viên thứ nhất được phép đọc và chỉnh sửa một số dữ liệu; nhân viên thứ hai có thể đăng nhập nhưng chưa được phép đọc bảng sinh viên. Khi một người thực hiện SQL, hệ quản trị kiểm tra quyền của người đó. Người quản trị an toàn thông tin muốn biết ai đã truy cập, truy cập lúc nào, thao tác gì, có thành công hay không. Khi phát hiện dấu hiệu bất thường, họ cần có khả năng xem xét và thay đổi quyền hoặc trạng thái tài khoản.

Trong bài tập, phòng đào tạo chỉ là bối cảnh giả định. Bảng sinh viên là dữ liệu mẫu. Oracle là hệ quản trị thật đang chạy trên máy. Chương trình giám sát được viết bằng Python, có giao diện web cục bộ. Không có kết nối đến cơ sở dữ liệu của một trường học thực tế.

Bắt đầu bằng một tình huống: USER01 đọc bảng sinh viên hợp lệ. Oracle trả dữ liệu. Đồng thời, nếu thao tác thuộc chính sách kiểm toán đang bật, Oracle ghi nhận hoạt động. Ứng dụng giám sát đọc nhật ký đó, lưu một bản sao để trình bày. Nếu hoạt động bình thường, nó chỉ xuất hiện ở trang Activity. Nếu khớp điều kiện phát hiện, nó xuất hiện thêm ở trang Security Alerts. Người quản trị xem cảnh báo và quyết định có cần xử lý hay không.

![Hình 01. Một hoạt động từ người dùng đến người quản trị](docs/handover_figures/01-story.svg)

Hình 01 là câu chuyện nghiệp vụ, chưa phải sơ đồ gọi hàm. Mỗi mũi tên nói một hành động có nghĩa. Đừng cố tìm file Python nào ở đây: hiện tại chỉ cần nhận ra hai vai trò khác nhau, người sử dụng Oracle và người quản lý hệ thống giám sát.

**Ba nhiệm vụ của đề tài.** Monitoring nghĩa là thu thập và hiển thị hoạt động. Detection nghĩa là tìm điều kiện bất thường trong nhật ký. Response nghĩa là hỗ trợ thay đổi trạng thái tài khoản hoặc thu hồi quyền sau khi quản trị viên xác nhận. Các thao tác SQL ban đầu vẫn chạy tại Oracle. Ứng dụng không nằm giữa người dùng và Oracle như một proxy. Vì vậy, cảnh báo phát sinh sau khi có audit, không phải bộ lọc có khả năng chặn mọi câu lệnh trước khi thực thi.

**Hai giai đoạn.** Phase 1 là thiết lập: cài môi trường, tạo tài khoản, bảng, quyền, chính sách audit, cấu hình ứng dụng. Phase 2 là vận hành: dùng những gì Phase 1 đã chuẩn bị để truy vấn, hiển thị và xử lý. Đừng nhầm Phase 1 với một việc xảy ra sau mỗi lần mở website. Chương trình chạy hằng ngày không tạo lại bảng nghiệp vụ Oracle.

**Cách đọc tài liệu.** Khi gặp một tên mới, cần trả lời ba câu: tên đó là đối tượng trong Oracle, file trên Windows hay giá trị trong bộ nhớ Python? Nó được tạo ra lúc nào? Ai sử dụng nó và sử dụng bằng cách nào? Đừng học thuộc tên trước khi hiểu vai trò. Khi có một sơ đồ gọi hàm, mũi tên liền biểu thị lời gọi hoặc yêu cầu, mũi tên đứt biểu thị dữ liệu trả về nếu được vẽ; những sơ đồ về quyền hoặc nguồn gốc sẽ ghi rõ động từ trên từng cạnh.

## 02. Môi trường chạy và các khái niệm Oracle

### 02.1. Database, DBMS, instance và chương trình khách

Database là tập hợp dữ liệu được tổ chức để lưu trữ và truy vấn. RDBMS (Relational Database Management System) là phần mềm quản lý cơ sở dữ liệu quan hệ, nơi dữ liệu được trình bày qua các bảng, cột, hàng và quan hệ. Oracle Database là một RDBMS. SQL là ngôn ngữ gửi yêu cầu cho RDBMS; một file .sql chỉ là tập hợp câu lệnh. Lưu file SQL vào ổ E không tự động tạo bảng trong Oracle, giống như lưu một file C chưa làm chương trình được thực thi.

Oracle database theo nghĩa vật lý gồm các file được quản lý bởi Oracle. Instance là các cấu trúc bộ nhớ và tiến trình hoạt động để truy cập database. Cần phân biệt việc Windows đã có dịch vụ Oracle với việc instance đã mở database và PDB sẵn sàng nhận phiên. Khi lỗi kết nối xuất hiện, nguyên nhân có thể là dịch vụ, listener, instance, PDB hoặc thông tin xác thực, không nhất thiết do Python.

SQL Developer là chương trình khách có giao diện. Nó giúp tạo connection và gửi SQL, xem bảng, người dùng hoặc kết quả truy vấn. Trên máy hiện tại file mở ứng dụng là E:\sqldeveloper\sqldeveloper.exe. SQL*Plus cũng là chương trình khách nhưng dùng dòng lệnh, thích hợp chạy script. Python sử dụng thư viện python-oracledb để đóng vai trò chương trình khách thứ ba. Cả ba nói chuyện với Oracle; không cái nào thay thế Oracle. Đóng SQL Developer không làm mất bảng đã tạo và cũng không làm website ngừng chạy nếu database vẫn sẵn sàng.

### 02.2. Máy chủ, listener và địa chỉ kết nối

Một ứng dụng khách cần xác định máy chủ và dịch vụ đích. Trong lab, localhost là tên trỏ về máy đang chạy chương trình; cổng 1521 là cổng listener đang dùng. Listener tiếp nhận yêu cầu kết nối và hỗ trợ chuyển giao yêu cầu tới dịch vụ Oracle đã đăng ký. Sau khi kết nối được thiết lập, driver giao tiếp với tiến trình phục vụ của Oracle. Listener không phải bộ phận tự kiểm tra từng lệnh SELECT.

DSN trong .local.json là localhost:1521/FREEPDB1. Phần cuối là service name, không phải tên tài khoản. Địa chỉ này giống nhau cho ADMIN, USER01, USER02 và ATC_MONITOR. Tài khoản và mật khẩu quyết định danh tính của phiên. Cổng 8765 là cổng HTTP của website Python, khác với 1521. Mở 127.0.0.1:8765 trong trình duyệt là gửi HTTP tới Flask qua Waitress, không phải mở kết nối Oracle.

### 02.3. CDB, root, seed và PDB

Oracle Free trong môi trường này là database multitenant. CDB tên FREE bao gồm root và các PDB. CDB$ROOT là container gốc, chứa metadata và thành phần quản lý chung. PDB$SEED là mẫu hệ thống chỉ đọc để hỗ trợ tạo PDB mới. FREEPDB1 là pluggable database được dùng cho bài tập. Các tài khoản lab và đối tượng của chúng thuộc FREEPDB1. Đối với bài tập chỉ cần biết phạm vi này, không cần nghiên cứu cách clone hoặc phục hồi PDB.

![Hình 02. Địa chỉ kết nối, container và vị trí của dự án](docs/handover_figures/02-containers.svg)

CDB không phải một thư mục Windows. PDB cũng không phải file .sql. Khi mở SQL Developer, nếu chọn service FREE thì phiên quản trị có thể ở root. Nếu chọn FREEPDB1 thì phiên vào PDB. Dùng câu lệnh chỉ đọc sau trong SQL Developer để kiểm tra chính phiên hiện tại:

```sql
SELECT SYS_CONTEXT('USERENV','SESSION_USER') AS WHO,
       SYS_CONTEXT('USERENV','CON_NAME') AS WHERE_AM_I
FROM DUAL;
```

DUAL là bảng tiện ích Oracle cung cấp cho biểu thức đơn giản. SYS_CONTEXT trả thông tin ngữ cảnh phiên. Kết quả mong đợi của connection SYSTEM trong PDB là SYSTEM và FREEPDB1. Kết quả của connection ATC_MONITOR trong ứng dụng là ATC_MONITOR và FREEPDB1. Nếu vào root bằng tài khoản được phép đọc V$CONTAINERS, truy vấn view đó có thể thấy danh sách container. Không cần chuyển container nếu đang đúng nơi.

### 02.4. User, schema, object và dữ liệu

User là danh tính Oracle dùng để kiểm soát truy cập và sở hữu đối tượng. Schema là tập hợp các đối tượng thuộc một user cùng tên; user có thể không có đối tượng nào. Object là một đối tượng database như table, view, procedure. Table gồm các hàng và cột thực sự lưu dữ liệu; view thông thường là một truy vấn được đặt tên để trình bày dữ liệu, không nhất thiết lưu riêng bản sao. Procedure là một chương trình PL/SQL được lưu trong database, được gọi theo tên và có thể nhận tham số.

Tên ADMIN.ATC_STUDENTS đọc là đối tượng ATC_STUDENTS thuộc schema ADMIN. Đây là tên đầy đủ, giúp USER01 truy cập đúng đối tượng dù schema mặc định của USER01 khác ADMIN. ADMIN là user cục bộ do bài tập tạo, không đồng nghĩa với SYS hay SYSTEM. SYS và SYSTEM có sẵn khi cài Oracle, phục vụ quản trị. Tên ADMIN viết hoa không khiến tài khoản này tự có mọi quyền quản trị. ATC_GUARD về sau là ví dụ schema không có xác thực trực tiếp nhưng vẫn sở hữu procedure.

### 02.5. Session, connection, cursor và transaction

Connection là kết nối giữa client và Oracle; session là ngữ cảnh làm việc được xác thực trong Oracle, gắn với danh tính, trạng thái phiên và các thuộc tính cần để thực thi. Với cách dùng driver trong dự án, mỗi lần mở kết nối thông thường sẽ tạo một phiên làm việc tương ứng. Cursor là đối tượng driver dùng để thực thi SQL và duyệt kết quả. Không nên nhầm cursor với một tài khoản mới.

Transaction là nhóm thay đổi dữ liệu cần xác nhận bằng COMMIT hoặc hủy bằng ROLLBACK. SELECT đọc dữ liệu, INSERT thêm hàng, UPDATE chỉnh sửa, DELETE xóa hàng. CREATE TABLE và DROP TABLE là DDL thay đổi cấu trúc; GRANT và REVOKE thay đổi quyền. Các lệnh DDL Oracle có cơ chế commit ngầm, vì thế không thể coi script setup là một giao dịch có thể rollback toàn bộ sau khi một dòng gặp lỗi. Audit là dữ liệu ghi nhận hoạt động; rollback nghiệp vụ không đồng nghĩa xóa mọi dấu vết kiểm toán đã sinh ra.

**Điểm kiểm tra:** đến đây bạn chỉ cần biết trên Windows có Oracle đang phục vụ FREEPDB1, client có thể kết nối qua listener, mỗi phiên dùng một user, user sở hữu schema và schema có object. Chưa cần biết Flask hoặc SQLite.

## 03. Phase 1 — Tạo người dùng và dữ liệu

### 03.1. Hai script SQL không có cùng danh tính thực thi

Đây là chi tiết quan trọng bị bỏ mờ trong sơ đồ cũ. File sql/001_create_users.sql yêu cầu SYSTEM@FREEPDB1; file sql/002_monitor_setup.sql được provision.py gửi vào SQL*Plus bằng xác thực hệ điều hành SYSDBA, rồi chuyển phiên sang FREEPDB1. Quyền SYSDBA là đặc quyền quản trị cao. SYSTEM và SYSDBA không phải cùng một tên user. Khi dùng xác thực hệ điều hành với SYSDBA theo cách provision.py thực hiện, phiên mang quyền quản trị của SYS.

![Hình 03. Nguồn gốc tài khoản và đối tượng trong hai bước SQL](docs/handover_figures/03-setup.svg)

Thứ tự bắt buộc về mặt phụ thuộc: ba tài khoản nghiệp vụ phải tồn tại trước khi bước hai tạo bảng ADMIN.ATC_STUDENTS và cấp quyền cho USER01. setup.bat hiện không gọi 001_create_users.sql; nó chỉ chuẩn bị Python rồi gọi provision.py nếu chưa có .local.json. Do vậy nếu chuyển dự án sang Oracle hoàn toàn mới, cần thiết lập ba tài khoản trước. Không được coi setup.bat là một installer Oracle từ số 0.

### 03.2. Đọc 001_create_users.sql từ trên xuống

Dòng WHENEVER SQLERROR EXIT SQL.SQLCODE là chỉ thị cho SQL*Plus: gặp lỗi SQL thì kết thúc với mã lỗi. Đây không phải lệnh tạo đối tượng. Khối BEGIN...END là PL/SQL, ngôn ngữ thủ tục của Oracle. Nó kiểm tra SYS_CONTEXT với SESSION_USER và CON_NAME, từ chối nếu không đúng SYSTEM và FREEPDB1. Dấu / ở dòng riêng là chỉ thị thực thi khối PL/SQL trong SQL*Plus hoặc Script Runner phù hợp.

Tiếp theo là CREATE USER ADMIN, CREATE USER USER01, CREATE USER USER02. Script có mật khẩu lab viết cứng, không sao chép vào tài liệu này. ADMIN có DEFAULT TABLESPACE USERS và QUOTA 50M ON USERS. Tablespace là vùng lưu trữ logic do Oracle quản lý, quota là giới hạn không gian mà user được phép sử dụng trong vùng đó. Quota không thay thế quyền CREATE TABLE. Hai user còn lại có tablespace mặc định USERS nhưng script không cấp quota cho chúng.

Sau CREATE USER, script cấp CREATE SESSION cho cả ba và CREATE TABLE cho ADMIN. CREATE SESSION cho phép đăng nhập thông thường khi các điều kiện xác thực và trạng thái tài khoản phù hợp; CREATE TABLE cho phép ADMIN tạo bảng trong schema của mình, còn việc cấp phát không gian chịu ràng buộc lưu trữ. USER01 và USER02 không được cấp CREATE TABLE trong bước này.

Cuối script có hai SELECT từ DBA_USERS và DBA_SYS_PRIVS. Đây là truy vấn kiểm tra kết quả, không phải phần tạo user hay cấp quyền. Hai view đã có sẵn từ Oracle. Chương 04 giải thích chúng.

### 03.3. Sự hình thành của bảng nghiệp vụ ATC_STUDENTS

Trong 002_monitor_setup.sql có lệnh thực tế:

```sql
create table ADMIN.ATC_STUDENTS(
    id number primary key,
    full_name varchar2(100),
    score number(4,2)
);
```

Đây là lệnh được thực thi trong phiên SYSDBA đang ở FREEPDB1, với tên schema ADMIN chỉ định rõ chủ sở hữu. Do đó nói bảng thuộc ADMIN là đúng, nhưng nói chính ADMIN đăng nhập và thực thi lệnh tạo bảng trong setup hiện tại là không chính xác. Sơ đồ cũ đã lẫn hai quan hệ này.

ID là khóa chính: mỗi hàng có giá trị ID duy nhất và không null. FULL_NAME là chuỗi tối đa 100 theo khai báo; SCORE là kiểu NUMBER có độ chính xác 4 chữ số, 2 chữ số phần thập phân. Các hàng được script INSERT và COMMIT:

| ID | FULL_NAME | SCORE |
|---:|---|---:|
| 1 | Nguyen Van A | 8.5 |
| 2 | Tran Thi B | 7.0 |
| 3 | Le Van C | 9.0 |

Đây là dữ liệu ban đầu trong source, không phải truy vấn mới ngày 12/12. Sau setup, bảng đã tồn tại. Khi website hoạt động, nó không tạo lại bảng này. Trang Database Management cũng không phải ứng dụng quản lý điểm sinh viên; bảng mẫu chỉ là đối tượng để quan sát hoạt động SQL.

### 03.4. Tại sao USER01 đọc được mà USER02 không?

Một phiên đăng nhập thành công chỉ cho phép gửi SQL, không đảm bảo câu SQL có đủ quyền. Trong setup hiện tại, USER01 được cấp SELECT trên ADMIN.ATC_STUDENTS với WITH GRANT OPTION và được cấp UPDATE thông thường. USER02 không nhận quyền đối tượng này từ script. SELECT đọc dữ liệu; UPDATE sửa dữ liệu. WITH GRANT OPTION cho phép người nhận cấp tiếp quyền đối tượng đó cho user khác. Đây là quyền có chủ ý của lab phục vụ kiểm thử R04, không phải đặc quyền hệ thống.

![Hình 04. Tài khoản, bảng, quyền và quan hệ sở hữu](docs/handover_figures/04-grants.svg)

Trạng thái cấu hình ban đầu có thể đọc bằng ma trận:

| Tài khoản | CREATE SESSION | CREATE TABLE | SELECT trên bảng mẫu | UPDATE trên bảng mẫu |
|---|---|---|---|---|
| ADMIN | Cấp trực tiếp | Cấp trực tiếp | Chủ sở hữu | Chủ sở hữu |
| USER01 | Cấp trực tiếp | Không cấp trong script | Có, grantable | Có |
| USER02 | Cấp trực tiếp | Không cấp trong script | Không cấp trong script | Không cấp trong script |

Các từ không cấp trong script nói về thiết kế ban đầu, không khẳng định không có quyền từ bất kỳ nguồn nào khác trong môi trường thật. ADMIN với tư cách chủ sở hữu có quyền thao tác trên bảng của mình dù không cần một hàng GRANT SELECT TO ADMIN. Đây là lý do một trang chỉ liệt kê grant trực tiếp không tương đương với một bộ tính quyền hiệu lực.

**Bài tự kiểm tra không thay đổi dữ liệu:** mở connection SYSTEM vào FREEPDB1, chạy SELECT owner, table_name FROM dba_tables WHERE owner='ADMIN' AND table_name='ATC_STUDENTS'; rồi dùng connection được phép đọc bảng để quan sát nội dung bằng SELECT. Không chạy lại CREATE USER hoặc setup chỉ để xem bảng.

## 04. Phase 1 — Cơ chế bảo mật và cấu hình

### 04.1. Oracle lưu thông tin về user và quyền ở đâu?

Nếu bảng ATC_STUDENTS lưu dữ liệu của một nghiệp vụ, vậy Oracle lưu thông tin về chính các bảng, user và quyền ở đâu? Câu trả lời là Data Dictionary — từ điển dữ liệu. Đó là metadata (dữ liệu mô tả dữ liệu và cấu hình). Oracle có các bảng nội bộ do SYS sở hữu và cung cấp các view để truy vấn thông tin ở mức được hỗ trợ. Không sửa trực tiếp bảng nội bộ. Khi CREATE USER thành công, Oracle cập nhật metadata về tài khoản. Khi GRANT hoặc REVOKE thành công, Oracle thay đổi metadata về quyền. Khi ACCOUNT LOCK được thực hiện, trạng thái tài khoản cũng thay đổi.

![Hình 05. Từ câu lệnh quản trị đến view từ điển](docs/handover_figures/05-dictionary.svg)

Bốn view dự án dùng không phải bốn bảng do Python tạo, cũng không phải bốn file cần tìm trong dự án. Chúng tồn tại trong Oracle trước khi ta viết code. Chúng cung cấp các góc nhìn khác nhau, ví dụ DBA_USERS mô tả user; DBA_SYS_PRIVS mô tả grant hệ thống; DBA_TAB_PRIVS mô tả grant đối tượng; DBA_ROLE_PRIVS mô tả role được cấp. Không cần giả thiết chúng liên kết bằng khóa ngoại trực tiếp. Tên user trong DBA_USERS tương ứng với tên đối tượng nhận quyền trong GRANTEE khi lọc grant của user; GRANTEE ở các view về quyền cũng có thể là role hoặc PUBLIC tùy trường hợp.

Hãy chạy từng câu SQL chỉ đọc trong SQL Developer với SYSTEM@FREEPDB1. Kết quả sẽ phản ánh trạng thái hiện tại, không nhất thiết giống dữ liệu minh họa bên dưới.

```sql
SELECT username, account_status, profile, created
FROM dba_users WHERE username = 'USER01';

SELECT grantee, privilege, admin_option
FROM dba_sys_privs WHERE grantee = 'USER01';

SELECT grantee, owner, table_name, privilege, grantable
FROM dba_tab_privs WHERE grantee = 'USER01';

SELECT grantee, granted_role, admin_option
FROM dba_role_privs WHERE grantee = 'USER01';
```

Bốn truy vấn trên đều là SELECT, không cấp hay thu hồi quyền. USERNAME nhận diện user; ACCOUNT_STATUS là trạng thái như OPEN hoặc LOCKED; PROFILE là tên bộ chính sách tài khoản (ví dụ có quy định về mật khẩu và giới hạn đăng nhập); CREATED là thời điểm tạo. GRANTEE là đối tượng nhận grant, PRIVILEGE là tên quyền, OWNER và TABLE_NAME xác định đối tượng. ADMIN_OPTION cho biết khả năng cấp tiếp quyền hệ thống hoặc role theo cơ chế tương ứng. GRANTABLE cho biết quyền đối tượng có thể cấp tiếp hay không. Hai cột cuối không hoàn toàn cùng ngữ nghĩa, dù ứng dụng gộp vào một tên cột hiển thị.

Dữ liệu minh họa riêng cho USER01 sau setup:

| View | Một hoặc vài hàng minh họa |
|---|---|
| DBA_USERS | USER01, OPEN, DEFAULT |
| DBA_SYS_PRIVS | USER01, CREATE SESSION, NO |
| DBA_TAB_PRIVS | USER01, ADMIN, ATC_STUDENTS, SELECT, YES; một hàng UPDATE, NO |
| DBA_ROLE_PRIVS | Có thể không trả hàng nào nếu không có role trực tiếp |

Lưu ý USER01 có thể xuất hiện nhiều hàng ở view quyền. Một tài khoản có thể có nhiều quyền; một đối tượng có thể cấp quyền cho nhiều người. Không nên vẽ tất cả thành một bảng duy nhất. USER_* thường cung cấp thông tin thuộc phạm vi user, ALL_* thường cho biết đối tượng có thể truy cập, DBA_* cung cấp thông tin quản trị trong phạm vi container/database tương ứng. Quyền đọc các view DBA_* cần được cấp phù hợp.

### 04.2. Quyền hệ thống, quyền đối tượng, role và quyền hiệu lực

Một quyền hệ thống cho phép một loại hoạt động ở phạm vi hệ quản trị, chẳng hạn CREATE SESSION. Một quyền đối tượng gắn với một đối tượng cụ thể, chẳng hạn SELECT trên ADMIN.ATC_STUDENTS. Role là nhóm quyền có tên; có thể được cấp cho user hoặc role khác. Đây là ba cơ chế dự án đang khảo sát, không phải danh mục đầy đủ mọi cơ chế quyền của Oracle 26ai (Oracle còn có các cơ chế như schema privileges).

Quyền hiệu lực là quyền Oracle thực sự sử dụng khi kiểm tra một câu SQL. Nó có thể đến từ quyền sở hữu, grant trực tiếp, role đang được kích hoạt, quyền cấp qua PUBLIC hoặc cơ chế khác. Dự án chỉ hiển thị danh sách grant trực tiếp và role trực tiếp; nó chưa truy vết role lồng nhau hay tính quyền hiệu lực. Ví dụ ADMIN có thể đọc bảng mình sở hữu dù không xuất hiện một grant SELECT riêng cho ADMIN trong DBA_TAB_PRIVS. Vì thế nhìn thiếu một hàng không tự động chứng minh một user bị cấm.

Tại sao có role AUDIT_VIEWER? Oracle cung cấp role để đọc thông tin kiểm toán. Ứng dụng dùng role này cho ATC_MONITOR. Nhưng đọc nhật ký và đọc metadata tài khoản là hai nhu cầu khác nhau. Vì vậy script còn cấp SELECT riêng trên bốn view DBA_* và SYS.V_$DATABASE. Không suy ra rằng mọi view quản trị đều đọc được chỉ vì có AUDIT_VIEWER.

### 04.3. ATC_MONITOR được tạo ra từ đâu và tại sao cần?

Nếu chương trình dùng SYSTEM hoặc SYSDBA cho tất cả truy vấn, chương trình có quá nhiều quyền so với nhu cầu. Nguyên tắc đặc quyền tối thiểu yêu cầu cấp đủ quyền cho nhiệm vụ, tránh cấp khả năng không dùng tới. File 002_monitor_setup.sql tạo ATC_MONITOR với mật khẩu do provision.py truyền vào, cấp CREATE SESSION và AUDIT_VIEWER. Sau đó cấp SELECT trên SYS.DBA_USERS, SYS.DBA_SYS_PRIVS, SYS.DBA_TAB_PRIVS, SYS.DBA_ROLE_PRIVS, SYS.V_$DATABASE.

Như vậy, quyền của ATC_MONITOR có lý do cụ thể:

| Nhu cầu của Python | Cơ chế Oracle | Hàm dùng về sau |
|---|---|---|
| Đăng nhập PDB | CREATE SESSION | connect() |
| Đọc nhật ký | AUDIT_VIEWER | collect() |
| Đọc trạng thái | SELECT trên SYS.DBA_USERS | users() |
| Đọc grant hệ thống | SELECT trên SYS.DBA_SYS_PRIVS | privileges() |
| Đọc grant đối tượng | SELECT trên SYS.DBA_TAB_PRIVS | privileges() |
| Đọc grant role | SELECT trên SYS.DBA_ROLE_PRIVS | privileges() |
| Đọc thông tin database | SELECT trên SYS.V_$DATABASE | info() |
| Khóa hoặc mở khóa có giới hạn | EXECUTE trên ATC_GUARD.LOCK_LAB | prevent() |
| Thu hồi quyền có giới hạn | EXECUTE trên ADMIN.ATC_REVOKE | prevent() |

Hai quyền EXECUTE cuối bảng được cấp sau khi tạo các procedure. Chương trình không nhận ALTER USER trực tiếp qua script này. Tuy nhiên đây là tài khoản có khả năng đọc nhiều metadata và audit; không nên coi là tài khoản vô hại hoặc cấp mật khẩu cho người dùng thường.

![Hình 06. Tài khoản dịch vụ và nguồn cấp quyền](docs/handover_figures/06-monitor.svg)

### 04.4. ATC_GUARD, procedure và AUTHID DEFINER

ATC_GUARD được tạo bằng CREATE USER ... NO AUTHENTICATION. Nó là schema dùng để sở hữu mã thực thi, không dùng đăng nhập mật khẩu như USER01. Script cấp ALTER USER cho ATC_GUARD, sau đó tạo procedure LOCK_LAB với AUTHID DEFINER. Procedure nhận hai tham số: p_user là tên tài khoản, p_lock là 0 hoặc 1. Oracle thực thi procedure theo quyền của chủ sở hữu trong mô hình definer rights. Procedure kiểm tra rằng mục tiêu chỉ là USER01 hoặc USER02 và giá trị khóa hợp lệ.

Procedure được lưu trong Oracle, không phải một hàm Python. ATC_MONITOR được EXECUTE procedure chứ không được ALTER USER tùy ý. Khi gọi qua driver, Oracle kiểm tra EXECUTE và các điều kiện trong procedure. Đó là lý do một tài khoản không có ALTER USER trực tiếp vẫn gọi được nghiệp vụ khóa theo phạm vi đã thiết kế.

ADMIN.ATC_REVOKE tương tự về definer rights, nhưng chủ sở hữu là ADMIN vì bảng ATC_STUDENTS thuộc schema ADMIN. Procedure giới hạn tên user và bốn quyền đối tượng SELECT, INSERT, UPDATE, DELETE. Mục đích là thu hồi quyền trên đúng bảng thử nghiệm, không phải cơ chế thu hồi quyền tổng quát trên toàn database. Phần thực thi và quan hệ với giao diện được giải thích tại chương 13.

### 04.5. Audit policy được tạo từ đâu?

Audit nghĩa là ghi nhận một hoạt động phục vụ việc truy vết. Policy là quy tắc chọn hoạt động cần ghi nhận; policy không phải bản ghi log. 002_monitor_setup.sql tạo ATC_LAB_POLICY cho các hành động SELECT, INSERT, UPDATE, DELETE, DROP TABLE, TRUNCATE TABLE, GRANT, REVOKE; sau đó bật cho ADMIN, USER01, USER02. Oracle đã có hạ tầng Unified Auditing và view UNIFIED_AUDIT_TRAIL. Dự án không tự tạo view nhật ký này. Chính sách ORA_LOGIN_LOGOUT có sẵn đã được quan sát ở môi trường lab; 002 không tạo hoặc bật riêng chính sách đó. Cần kiểm tra cấu hình hiện tại trước khi mong đợi audit LOGON. Chương 08 sẽ nói rõ sự khác biệt giữa policy, sự kiện và alert.

### 04.6. provision.py và .local.json

Mật khẩu dịch vụ nên được tạo riêng cho mỗi môi trường. provision.py là chương trình chạy một lần để chuẩn bị thông tin xác thực và gửi SQL setup thứ hai vào Oracle. Nó kiểm tra .local.json đã tồn tại chưa; nếu tồn tại thì dừng, không ghi đè. Nó tạo mật khẩu Oracle ngẫu nhiên, mật khẩu web ngẫu nhiên, hash mật khẩu web và secret cho Flask. Cấu hình được ghi ra .local.json và thông tin đăng nhập website ghi vào login.txt. Sau đó provision đọc 002_monitor_setup.sql, thay __MONITOR_PASSWORD__ bằng mật khẩu vừa tạo và gửi SQL cho SQL*Plus ở chế độ SYSDBA.

Hình dưới phân biệt file sinh ra và phần được thực thi. Hai file chứa thông tin nhạy cảm chỉ lưu cục bộ. Mật khẩu lab cố định trong 001 cũng không nên dùng ngoài môi trường này.

![Hình 07. provision.py tạo cấu hình và gửi SQL](docs/handover_figures/07-provision.svg)

Cấu trúc .local.json (giá trị nhạy cảm được che):

```json
{
  "dsn": "localhost:1521/FREEPDB1",
  "db_user": "ATC_MONITOR",
  "db_password": "[ẩn]",
  "web_hash": "[ẩn]",
  "secret": "[ẩn]"
}
```

db_user và db_password dùng xác thực Oracle. web_hash phục vụ xác thực admin của website. secret dùng ký session cookie của Flask. login.txt lưu mật khẩu web dạng đọc được để người vận hành đăng nhập. Mật khẩu web không phải mật khẩu ATC_MONITOR. Người mở website không cần biết mật khẩu Oracle. Một rủi ro cụ thể: provision ghi cấu hình trước khi chạy SQL, nên lỗi giữa chừng có thể để lại .local.json dù Oracle chưa được cấu hình đầy đủ. setup.bat lần sau có thể bỏ qua provision vì file tồn tại. Không tự xóa file cấu hình hoặc chạy lại script DDL khi chưa kiểm tra trạng thái.

### 04.7. Checkpoint kết thúc setup

Đến đây tất cả tên từng xuất hiện trong hình tổng thể cũ đã có nguồn gốc Oracle: ADMIN, USER01, USER02 do script 001 tạo; ATC_MONITOR và ATC_GUARD do script 002 tạo; bảng và procedure cũng do 002 tạo; view DBA_* và audit trail là hạ tầng có sẵn; policy tùy chỉnh do 002 định nghĩa; .local.json và login.txt do provision tạo. Chưa có giả định rằng SQLite đã tồn tại. Nó thuộc bước khởi tạo ứng dụng ở chương sau.

## 05. Phase 2 — Khởi động ứng dụng

### 05.1. Bốn khái niệm trước khi mở app.py

Python là ngôn ngữ chạy mã .py bằng trình thông dịch. Thư viện là mã dùng lại, ví dụ python-oracledb phục vụ Oracle, Flask phục vụ xây dựng ứng dụng web, Waitress là WSGI server nhận HTTP và chuyển yêu cầu tới Flask. WSGI là giao diện giữa web server Python và ứng dụng Python. Jinja là template engine đi cùng Flask, nhận dữ liệu và sinh HTML.

Môi trường ảo .venv giữ phiên bản thư viện riêng cho dự án. setup.bat tạo venv bằng Python 3.13 nếu chưa có, cài requirements.txt (Flask 3.1.3, oracledb 26.2.0, waitress 3.0.2), sau đó chỉ gọi provision nếu thiếu cấu hình. setup.bat không cài Oracle Database, không chạy 001, không tự kiểm tra đầy đủ các điều kiện khi file cấu hình đã có. Không cần chạy setup mỗi lần dùng ứng dụng.

### 05.2. run.bat và launcher.py

run.bat dùng cd /d "%~dp0" để chuyển thư mục làm việc về nơi chứa batch file. Nó kiểm tra .venv và .local.json, gọi Python trong venv để chạy launcher.py. Nếu launcher thất bại, nó chỉ đường dẫn docs/startup.log. Đường dẫn tuyệt đối của Oracle home được launcher cấu hình cho máy hiện tại (E:\OracleAIDatabaseApp\dbhomeFree). Các Windows service được xác định cụ thể là OracleServiceFREE và OracleOraDB23Home1TNSListener.

Launcher không thay thế collector. Nó đảm bảo môi trường đã chuẩn bị có thể sử dụng trước khi mở website. probe() thử kết nối thật bằng thông tin ATC_MONITOR, kiểm tra PDB, ba tài khoản và khả năng đọc audit. Nếu lỗi thuộc nhóm được nhận diện, launcher có logic yêu cầu nâng quyền Windows riêng cho helper khôi phục Oracle. Nó có các nhánh kiểm tra dịch vụ, instance và trạng thái mở PDB. Nếu lỗi không nhận diện được hoặc môi trường không đúng cấu hình, nó dừng. Không phải bất kỳ lỗi login nào cũng có thể khắc phục bằng restart dịch vụ.

![Hình 08. Từ file batch đến tiến trình Flask](docs/handover_figures/08-start.svg)

Sau khi Oracle sẵn sàng, launcher kiểm tra website tại 127.0.0.1:8765. Nếu server đúng của dự án đã chạy, nó tái sử dụng; nếu cổng bị chương trình khác chiếm, nó từ chối khởi động thêm. Nếu chưa có server, nó tạo tiến trình chạy app.py và ghi đầu ra vào docs/webserver.log. Khi website sẵn sàng, mở trình duyệt trừ khi dùng tùy chọn --no-browser. Đừng nhầm launcher với một server được yêu cầu chạy liên tục; công việc chính của nó là chuẩn bị và mở server.

### 05.3. Khi Python chạy app.py, dòng nào chạy trước?

Python thực thi các câu lệnh cấp module từ trên xuống khi chạy file. Định nghĩa def tạo hàm, không tự gọi thân hàm. import có thể thực thi mã cấp module của file được import lần đầu. app.py import Flask, oracle_db, RULES từ detection.py, và store. Module store lại import RULES và detect. Đây là quan hệ phụ thuộc import, khác với lời gọi hàm trong một vòng đồng bộ.

Sau import, app = Flask(__name__) tạo đối tượng ứng dụng. app.config.update(...) đọc secret từ oracle.config() và cấu hình cookie. Chú ý config() ở đây chỉ đọc file JSON; không kết nối Oracle. store.init() được gọi ngay ở cấp module để tạo file SQLite và các bảng nếu chưa có. Sau đó sync_lock và health được khởi tạo. Các decorator @app.get, @app.post và @app.before_request đăng ký hàm xử lý. Chúng không đồng nghĩa rằng lúc import đã có yêu cầu HTTP.

Cuối file, điều kiện if __name__ == "__main__" đúng khi chạy app.py trực tiếp. Nó tạo daemon thread gọi collector_loop(), rồi gọi serve(app, host="127.0.0.1", port=8765, threads=4). Daemon thread là luồng phụ không giữ tiến trình sống riêng khi các luồng không daemon kết thúc. Waitress xử lý yêu cầu trong các worker thread; luồng collector chạy độc lập. Khi chỉ import app từ unit/integration test, nhánh __main__ không chạy, nhưng store.init() cấp module vẫn chạy. Đây là chi tiết quan trọng khi kiểm thử.

### 05.4. Tại sao có SQLite ngay ở lúc khởi động?

SQLite là thư viện database nhúng; file monitor.sqlite3 nằm ở thư mục gốc dự án, không có listener riêng. store.db() mở file này bằng sqlite3.connect, và store.init() tạo schema SQLite. Cơ sở dữ liệu này hoàn toàn khác Oracle. Oracle đã có bảng sinh viên, quyền và audit; SQLite mới chuẩn bị nơi lưu dữ liệu phục vụ website. Tại lần chạy đầu tiên, rules được bổ sung các ID R01–R05, còn events, alerts, incidents có thể rỗng cho đến khi sync và xử lý xảy ra. Chương 10 sẽ phân tích DDL, nguồn gốc từng cột và khóa.

## 06. Python kết nối và truy vấn Oracle

### 06.1. Module, hàm, đối số và dữ liệu trả về

Một module là file Python có thể import. Hàm là đơn vị code được gọi với tham số và có thể trả kết quả. from collector import oracle_db as oracle đặt tên tắt oracle cho module. Do đó oracle.users() trong app.py nghĩa là gọi hàm users ở collector/oracle_db.py, không phải lệnh Oracle SQL. Tương tự store.ingest() gọi hàm trong store.py, còn detect() trong store là hàm được import từ detection.py.

Trong oracle_db.py, ROOT = Path(__file__).resolve().parents[1] tính đường dẫn gốc dự án từ vị trí file collector/oracle_db.py. parents[0] là collector; parents[1] là ATCSDL. LAB là tuple ba tên user được theo dõi. config() đọc .local.json bằng read_text rồi json.loads biến chuỗi JSON thành dictionary Python. Dictionary ánh xạ key đến value; c["db_user"] đọc giá trị theo key. Không cần tạo một biến toàn cục tên ATC_MONITOR trong code.

### 06.2. Hàm connect() và điều kiện đăng nhập

Đoạn kết nối trong source (bỏ comment để dễ đọc):

```python
def connect():
    c = config()
    conn = oracledb.connect(user=c["db_user"],
                            password=c["db_password"],
                            dsn=c["dsn"])
    conn.call_timeout = 10000
    return conn
```

config() lấy ba giá trị đã được provision tạo. Driver chuyển thông tin tới Oracle; Oracle kiểm tra danh tính, tình trạng tài khoản và quyền CREATE SESSION. Khi thành công conn là đối tượng Connection. call_timeout đặt giới hạn cho từng lần gọi database, không phải chu kỳ sync hay một cam kết toàn bộ tác vụ chỉ mất 10 giây. Không có connection pool trong code hiện tại. Hàm connect được gọi nhiều lần, mỗi nơi sử dụng sẽ đóng kết nối theo context manager.

![Hình 09. Lời gọi connect và cấu hình](docs/handover_figures/09-connect.svg)

### 06.3. Hàm query(sql, **params) làm gì?

Hàm query là đoạn dùng chung để các hàm khác không phải lặp code mở connection, cursor, thực thi câu SQL và chuyển kết quả. **params nhận các đối số tên dưới dạng dictionary, chẳng hạn u="USER01". Trong SQL, :u là bind variable. Driver truyền giá trị riêng khỏi cấu trúc câu SQL; đây là cách phù hợp để đưa giá trị vào truy vấn. Bind không dùng thay trực tiếp tên bảng hoặc từ khóa SQL.

```python
with connect() as c, c.cursor() as cur:
    cur.execute(sql, params)
    names = [d[0].lower() for d in cur.description]
    # value() chuyển đổi kiểu dữ liệu
    return [dict(zip(names, map(value, row))) for row in cur]
```

with gọi cơ chế context manager để đóng cursor và connection khi thoát khối, kể cả khi gặp lỗi. cur.execute gửi SQL. cur.description cung cấp metadata về các cột kết quả. Oracle thường trả tên cột viết hoa; lower chuyển thành chữ thường cho nhất quán. Mỗi row là tuple giá trị theo thứ tự cột. zip ghép tên cột với giá trị tương ứng. dict tạo dictionary. map(value,row) áp dụng hàm value lên từng giá trị. Hàm value kiểm tra LOB (Large Object) và đọc nội dung qua read, chuyển đối tượng có isoformat (như datetime) sang chuỗi, còn giá trị khác trả nguyên.

Ví dụ truy vấn DBA_USERS cho USER01 trả names = ["username","account_status"] và row = ("USER01","OPEN"). Sau zip và dict, kết quả của query là [{"username":"USER01","account_status":"OPEN"}]. Ngoài đời có nhiều cột hơn. List bên ngoài là danh sách các hàng; dictionary bên trong là một hàng. Điều này giúp template đọc theo tên thay vì nhớ vị trí cột số 0, số 1.

### 06.4. Những hàm nào dùng query và những hàm nào không?

users(), privileges(user), collect() gọi query. info() dùng connect và cursor trực tiếp vì chỉ cần fetchone và version từ Connection. prevent() cũng dùng connect trực tiếp nhưng gọi procedure bằng callproc và commit; nó không phải hàm truy vấn bảng thông thường. config() không gửi SQL; nó chỉ đọc file. Khi biết phân biệt các lớp này, sẽ không lẫn connect với truy vấn hay cho rằng connect tự động đọc toàn bộ database.

Hãy nhớ: mỗi hàm gửi SQL thông qua một phiên Oracle có danh tính ATC_MONITOR. Điều này được xác minh từ cấu hình thực tế ngày 11/12 và mã đọc ngày 12/12; tài liệu không in mật khẩu. User được truyền vào privileges("USER01") là đối tượng được tra cứu, không phải tài khoản mà Python đăng nhập ở lần truy vấn đó.

## 07. Website và chức năng Database Management

### 07.1. HTTP, route, template và trình duyệt

Trình duyệt hiển thị HTML, CSS và thực thi JavaScript. Nó không import file Python. Khi bạn nhấn link Database, trình duyệt gửi HTTP GET tới /database. Flask dùng route (quy tắc ánh xạ đường dẫn và phương thức HTTP đến hàm Python) để chọn database(). Hàm đó lấy thông tin cần thiết, gọi render_template, trả HTML. Template Jinja là HTML có thêm cú pháp biến và vòng lặp; nó được xử lý ở server trước khi trình duyệt nhận phản hồi. CSS định dạng phần nhìn, JavaScript phục vụ các biểu đồ. Không có một kết nối Oracle trực tiếp từ trình duyệt.

GET thường dùng để đọc tài nguyên, POST trong dự án dùng khi gửi biểu mẫu hoặc yêu cầu thay đổi trạng thái. Một trang HTML có thể chứa link tạo GET và form tạo POST. Redirect là phản hồi hướng trình duyệt tới một URL khác. Khi Flask trả redirect sau thao tác POST, trình duyệt thường thực hiện GET để tải lại trang đích. Đây là hai yêu cầu HTTP, không phải hai chương trình chạy song song trong trình duyệt.

### 07.2. Tìm hàm đứng sau một thao tác thật

Mở app.py và tìm @app.get("/database"). Ngay bên dưới là database(). Tên route dùng trong url_for là endpoint, mặc định trùng tên hàm. Trong templates/base.html, thanh điều hướng gọi url_for("database") để tạo URL /database. templates/database.html là mẫu HTML trang Database Management, thừa hưởng base.html.

Đoạn code sau trích từ app.py:

```python
@app.get("/database")
def database():
    try:
        details = oracle.info()
    except Exception as e:
        details = {"error": str(e)}
    return render_template(
        "database.html", title="Database management",
        details=details, users=accounts()
    )
```

oracle.info() là lời gọi vào module ở collector/oracle_db.py. Nó dùng connect(), thực thi select name,sys_context('USERENV','CON_NAME') from v$database. V$DATABASE là dynamic performance view cho biết thông tin database, khác với bảng sinh viên. Lấy name và pdb từ một hàng kết quả, thêm version lấy từ Connection và dsn từ cấu hình, trả dictionary. Nếu lỗi, details chứa error thay vì dữ liệu giả.

accounts() cũng ở app.py, nó gọi oracle.users() và trả danh sách user. Nếu truy vấn thất bại, nó flash thông báo lỗi và trả danh sách rỗng. Do vậy danh sách rỗng không đủ để kết luận rằng database không có tài khoản; phải xem lỗi. oracle.users() gửi SQL đọc DBA_USERS lọc đúng ba user, như chương 04 đã giải thích. Template lặp qua details.items() để hiển thị thông tin kết nối, sau đó lặp qua users để dựng các hàng tài khoản.

![Hình 10. Lần theo một yêu cầu GET /database](docs/handover_figures/10-database.svg)

Giả sử accounts() trả [{"username":"USER01","account_status":"OPEN","profile":"DEFAULT","created":"..."}]. Trong Jinja, vòng lặp for u in users lấy từng dictionary. u.username lấy giá trị username; u.account_status dùng để hiển thị trạng thái, u.created để hiển thị thời điểm tạo. HTML của một hàng có nội dung tương ứng với các cột trong kết quả SQL. Dữ liệu không được HTML tự sinh hay tự suy ra. Nếu Oracle thay đổi trạng thái, tải lại trang sẽ truy vấn lại.

### 07.3. View privileges — từ USER01 đến ba view Oracle

Mỗi dòng tài khoản trong database.html có link url_for('account',user=u.username). Khi nhấn link ở dòng USER01, trình duyệt gửi GET /accounts/USER01. Flask truyền chuỗi USER01 vào tham số user của account(user). Hàm kiểm tra user thuộc LAB; tên không thuộc phạm vi trả HTTP 404. Sau đó gọi oracle.privileges(user). Nhắc lại: USER01 là tên cần xem quyền, còn phiên SQL để tra cứu vẫn là ATC_MONITOR.

```sql
SELECT privilege, admin_option AS grantable, 'SYSTEM' AS scope
FROM dba_sys_privs WHERE grantee = :u
UNION ALL
SELECT privilege, grantable, owner || '.' || table_name
FROM dba_tab_privs WHERE grantee = :u
UNION ALL
SELECT granted_role, admin_option, 'ROLE'
FROM dba_role_privs WHERE grantee = :u
```

Đây là SQL tương đương với chuỗi trong privileges(). Ba SELECT đều trả đúng ba cột. UNION ALL nối các hàng, không dùng JOIN và không loại bỏ bản ghi trùng như UNION. Tên cột kết quả lấy theo SELECT đầu. || nối chuỗi, vì thế OWNER ADMIN và TABLE_NAME ATC_STUDENTS trở thành ADMIN.ATC_STUDENTS. Literal 'SYSTEM' và 'ROLE' là nhãn do truy vấn tạo ra, không phải tên một bảng hoặc một user trong kết quả này.

Ví dụ nếu ba grant trực tiếp ban đầu còn nguyên, kết quả có thể như sau (thứ tự hàng không bảo đảm vì SQL không ORDER BY):

| privilege | grantable | scope |
|---|---|---|
| CREATE SESSION | NO | SYSTEM |
| SELECT | YES | ADMIN.ATC_STUDENTS |
| UPDATE | NO | ADMIN.ATC_STUDENTS |

query() biến kết quả thành list dictionary. account() truyền danh sách p vào table("Privileges / "+user, p, ["privilege","grantable","scope"]). Hàm table chỉ bọc render_template("table.html", title=..., records=..., columns=...). table.html dựng bảng động từ danh sách cột và hàng. Đây là phần dùng lại ở các trang Activity, Security alerts và Incident history, mặc dù mỗi trang lấy dữ liệu khác nhau.

![Hình 11. Ba truy vấn quyền hợp nhất thành một danh sách hiển thị](docs/handover_figures/11-privileges.svg)

**Bài đọc hiểu:** tìm đúng ba file templates/database.html, app.py, collector/oracle_db.py. Lần theo link View privileges, account(user), privileges(user), query(), connect(). Đừng đọc các route khác nếu chỉ đang nghiên cứu chức năng này. Sau đó tự so sánh kết quả trang quyền với ba SELECT trong chương 04. Không cần tạo user mới để học.

### 07.4. Tại sao chức năng này chưa cần audit hay SQLite?

Thông tin trạng thái và quyền là metadata hiện thời trong Oracle. Đọc chúng trực tiếp phù hợp hơn giữ bản sao dễ cũ. app.database và app.account không lấy các bảng events, alerts, incidents. Cùng một giao diện web nhưng nguồn dữ liệu khác nhau. Mục 2.2 của báo cáo liên quan đến chức năng Database Management và một phần xử lý ở chương 13; chưa liên quan tới thuật toán R01–R05.

## 08. Oracle sinh nhật ký như thế nào

### 08.1. Từ một câu SELECT tới audit record

Khi USER01 gửi SELECT trên bảng ADMIN.ATC_STUDENTS, Oracle tiếp nhận SQL trong session USER01, kiểm tra quyền và thực hiện nếu đủ điều kiện. Chính sách ATC_LAB_POLICY đã bật trong setup cho USER01, bao gồm hành động SELECT. Oracle có thể ghi nhận sự kiện kiểm toán tương ứng. Khi USER02 gửi câu truy vấn nhưng thiếu quyền, Oracle từ chối; cơ chế audit có thể ghi hoạt động thất bại thuộc chính sách. Việc có bản ghi, nội dung SQL, thời điểm thấy bản ghi phụ thuộc cơ chế audit và cấu hình thực tế; không giả định mọi SQL bất kể policy đều được ghi đúng một hàng.

![Hình 12. Oracle thực thi SQL và ghi nhật ký theo policy](docs/handover_figures/12-audit.svg)

Ở đây có ba thứ hoàn toàn khác: bảng ATC_STUDENTS là đối tượng nghiệp vụ; ATC_LAB_POLICY là quy định lựa chọn hoạt động cần ghi nhận; UNIFIED_AUDIT_TRAIL là view Oracle cung cấp để đọc nhật ký đã ghi. Chính sách không phải cơ sở dữ liệu thứ hai và audit trail không phải bảng do store.py tạo. Việc bật policy không làm các câu SQL cũ tự được ghi lại đầy đủ nếu chúng không từng thuộc audit.

### 08.2. Audit record có những dữ liệu gì?

Một hàng audit có thể mô tả ai thực hiện hoạt động, lúc nào, hành động gì, đối tượng nào và kết quả. Trong source collect() chọn các trường dưới đây. Oracle còn có nhiều trường khác không được ứng dụng lấy.

| Tên gốc Oracle | Tên sau SELECT trong Python | Ý nghĩa |
|---|---|---|
| EVENT_TIMESTAMP_UTC | event_time | Thời điểm UTC |
| DBUSERNAME | username | Tài khoản được ghi nhận |
| ACTION_NAME | action | Tên hành động Oracle ghi |
| OBJECT_SCHEMA | object_schema | Schema đối tượng nếu có |
| OBJECT_NAME | object_name | Tên đối tượng nếu có |
| RETURN_CODE | return_code | Mã kết quả, 0 thường thành công |
| SQL_TEXT | sql_text | Nội dung SQL được ghi nếu có |
| SESSIONID | sessionid | Định danh session audit |
| ENTRY_ID | entry_id | Định danh entry trong ngữ cảnh audit |
| STATEMENT_ID | statement_id | Định danh câu lệnh |
| INSTANCE_ID | instance_id | Định danh instance |
| DBID | dbid | Định danh database |
| USERHOST | userhost | Thông tin host nguồn nếu có |

Giá trị có thể null khi không áp dụng. Ví dụ LOGON không nhất thiết có object_name. UTC là thời gian chuẩn, khác giờ địa phương Việt Nam (UTC+7). Không nên so sánh mốc audit UTC với đồng hồ giao diện theo giờ địa phương nếu chưa thống nhất múi giờ. Mã lỗi ở audit không luôn giống mã Oracle trả cho chương trình khách; R02 dựa vào RETURN_CODE lấy từ audit.

### 08.3. Đọc audit một cách độc lập với ứng dụng

Dùng connection quản trị có quyền đọc audit trong FREEPDB1, chạy truy vấn SELECT sau để quan sát một phần log hiện có, không cần chạy demo:

```sql
SELECT event_timestamp_utc, dbusername, action_name,
       object_schema, object_name, return_code
FROM unified_audit_trail
WHERE dbusername IN ('ADMIN','USER01','USER02')
ORDER BY event_timestamp_utc DESC
FETCH FIRST 20 ROWS ONLY;
```

Có thể dùng AUDIT_UNIFIED_ENABLED_POLICIES để kiểm tra chính sách đang bật trong môi trường, với tài khoản có quyền đọc view. Kết quả không có log có thể do chưa có sự kiện phù hợp, policy chưa bật, chọn sai PDB hoặc chưa quan sát được log tại thời điểm truy vấn. Không được tự tạo log giả trong SQLite rồi coi đó là bằng chứng Oracle đã ghi nhận.

### 08.4. Event khác alert như thế nào?

Event là một hoạt động đã ghi nhận. Alert là kết luận của luật giám sát rằng một event hoặc chuỗi event thỏa điều kiện cần xem xét. SELECT hợp lệ của USER01 có thể sinh event nhưng không tạo alert. Một câu lệnh khớp nhiều luật có thể tạo nhiều alert. Một cảnh báo mức CRITICAL vẫn cần bối cảnh để kết luận có hành vi độc hại. Oracle không có sẵn bộ luật R01–R05 của dự án; chúng là code Python được giới thiệu ở chương 11.

## 09. Thu thập và chuyển đổi một bản ghi

### 09.1. Ai gọi collect() và khi nào?

Câu lệnh quan trọng nhất trong app.py là store.ingest(oracle.collect()) nằm trong sync(). Python đánh giá đối số oracle.collect() trước, sau khi hàm đó trả danh sách mới gọi store.ingest(danh sách). Do đó oracle_db.py không trực tiếp gọi store.py. Không có daemon riêng ở module collector. app.py điều phối cả hai.

```python
def sync():
    with sync_lock:
        try:
            store.ingest(oracle.collect())
            health.update(last=time.strftime("%Y-%m-%d %H:%M:%S"), error="")
        except Exception as e:
            health["error"] = str(e)

def collector_loop():
    while True:
        sync()
        time.sleep(10)
```

Vòng collector được tạo khi app.py chạy trực tiếp. sync_lock là threading.Lock dùng để tránh hai lần sync chạy đồng thời trong một tiến trình (chẳng hạn nút Sync now và thread nền). Nó không phải khóa database hoặc khóa liên tiến trình. Chu kỳ là thời gian thực hiện sync cộng thêm 10 giây nghỉ, không phải chính xác cứ 10 giây xảy ra một bản ghi. Nếu exception bị bắt, health.error được cập nhật; vòng sau vẫn thử lại. health.last là mốc đồng bộ thành công theo đồng hồ máy; khác event_time UTC.

![Hình 13. Sequence một vòng sync và dữ liệu trả về](docs/handover_figures/13-sync.svg)

### 09.2. collect() không có thuật toán phát hiện

Hàm collect() ở oracle_db.py chỉ dựng truy vấn Oracle rồi gọi query(). Điều kiện lọc username là ba tài khoản lab. Điều kiện thời gian là event_timestamp_utc >= sys_extract_utc(systimestamp)-interval '7' day, tức cửa sổ bảy ngày gần nhất tính theo UTC tại Oracle. ORDER BY sắp theo thời gian, instance_id, sessionid, entry_id, statement_id. Nó đọc lại toàn bộ cửa sổ mỗi lần, không lưu cursor mốc cuối ở Oracle. SQL không kiểm tra điều kiện R01 hoặc R02.

Sau query(), ví dụ một hàng minh họa từ SELECT hợp lệ có dạng:

```python
{
    "event_time": "2026-12-07T10:00:00",
    "username": "USER01",
    "action": "SELECT",
    "object_schema": "ADMIN",
    "object_name": "ATC_STUDENTS",
    "return_code": 0,
    "sql_text": "select * from ADMIN.ATC_STUDENTS",
    "sessionid": 101,
    "entry_id": 1,
    "statement_id": 1,
    "instance_id": 1,
    "dbid": 12345,
    "userhost": "LAB"
}
```

Các ID và thời điểm trên được đặt minh họa để giải thích hình dạng dữ liệu, không trích từ máy. List bao ngoài có thể có hàng chục, hàng trăm hoặc không có hàng nào. Nếu có lỗi kết nối, exception đi ngược qua query và collect đến sync; không có danh sách giả thay thế để đưa vào SQLite.

### 09.3. Tại sao mỗi lần thu thập phải đọc lại bảy ngày?

Thiết kế hiện tại đơn giản: đọc cửa sổ gần nhất, chống trùng trong SQLite. Nếu website dừng rồi mở lại trong khoảng phù hợp, có thể bổ sung bản ghi chưa thu. Nhưng log quá cũ nằm ngoài cửa sổ không được backfill bằng collect hiện tại. Cửa sổ đọc Oracle không phải chính sách xóa log Oracle hoặc SQLite. Bản ghi đã lưu tại SQLite vẫn còn cho đến khi có thao tác xóa ngoài chương trình; không có job tự xóa sau bảy ngày. Cách này phù hợp lab nhỏ; tăng quy mô cần thu thập theo mốc, phân trang, retention và xử lý sự kiện đến muộn.

## 10. SQLite và việc nhập dữ liệu

### 10.1. Tại sao hai database cùng tồn tại?

Oracle là hệ quản trị nguồn, nơi tài khoản và quyền thật được thực thi. SQLite là kho dữ liệu của chương trình giám sát, lưu bản sao audit, trạng thái luật, cảnh báo, lịch sử xử lý. Không được dùng dữ liệu SQLite để kết luận chắc chắn quyền Oracle hiện tại; SQLite không quản lý tài khoản Oracle. Nếu xóa monitor.sqlite3 thì không xóa bảng sinh viên Oracle, nhưng mất lịch sử giám sát cục bộ và trạng thái các luật. Một lần sync có thể tái thu log trong cửa sổ nhưng không phục hồi mọi lịch sử xử lý.

### 10.2. Ai tạo monitor.sqlite3?

store.py đặt ROOT là thư mục chứa chính file. db() mở ROOT / "monitor.sqlite3" với timeout=20. Nếu file chưa có, SQLite có thể tạo file; timeout này là thời gian chờ khóa SQLite, khác call_timeout Oracle. row_factory = sqlite3.Row cho phép đọc cột theo tên. PRAGMA foreign_keys=on bật kiểm tra khóa ngoại cho connection đó. store.init() gọi db và executescript để tạo bốn bảng IF NOT EXISTS, sau đó insert or ignore các ID từ RULES. RULES là dictionary được import từ detection.py, nghĩa là nguồn tên luật nằm trong code Python; bảng rules lưu trạng thái bật/tắt của từng ID.

![Hình 14. Nguồn gốc kho SQLite và quan hệ giữa bốn bảng](docs/handover_figures/14-sqlite.svg)

Khóa chính là giá trị định danh duy nhất của hàng. Khóa ngoại biểu thị tham chiếu đến hàng ở bảng khác. UNIQUE ràng buộc cặp giá trị không lặp. Đây là quan hệ trong schema SQLite có thật, khác với sơ đồ conceptual giữa các view DBA_*.

| Bảng | Các cột trong source |
|---|---|
| events | id (PK), event_time, username, action, object_schema, object_name, return_code, sql_text, userhost |
| rules | id (PK), enabled (mặc định 1) |
| alerts | id (PK số nguyên), event_id (FK), rule (FK), status (mặc định OPEN); UNIQUE(event_id,rule) |
| incidents | id (PK số nguyên), alert_id (FK có thể null), username, action, operator, created, result |

Một event có thể liên kết nhiều alert. Một rule có thể liên kết nhiều alert. Một alert có thể liên kết nhiều incident. Incident không bắt buộc có alert vì quản trị viên có thể xử lý độc lập. Không có bảng alert_history trong source. Severity, tên luật và khuyến nghị không phải cột của alerts; chúng đến từ RULES ở detection.py khi hiển thị.

### 10.3. store.ingest(rows): lần theo dữ liệu từng bước

Bước đầu mở kết nối SQLite trong with db() as c. Vòng for r in rows duyệt dữ liệu Oracle đã được query() chuyển thành dictionary. Kiểm tra username thuộc ba user một lần nữa. Với mỗi r, ứng dụng tạo một chuỗi JSON từ danh sách các giá trị theo đúng thứ tự event_time, dbid, instance_id, sessionid, entry_id, statement_id, action, username, object_schema, object_name, return_code. default=str hỗ trợ giá trị không JSON hóa được trực tiếp. encode() chuyển chuỗi thành bytes. hashlib.sha256(...).hexdigest() trả chuỗi hex 64 ký tự dùng làm id của event.

Hash ở đây là phép tạo định danh xác định, tức cùng dãy giá trị đầu vào sẽ sinh cùng ID. Không cần lưu đủ mọi cột định danh trong bảng events để kiểm tra trùng ở lần tiếp theo: ID được tính trước khi chèn. Hash không có khóa bí mật; không chứng minh nguồn gốc hay chống sửa dữ liệu. Hai bản ghi có cùng tổ hợp trường sẽ được coi là cùng ID. Thiết kế không phân tích toàn bộ nguy cơ trùng logic của dữ liệu audit.

INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?,?) là câu lệnh SQLite với chín tham số bind theo vị trí, tương ứng chín cột. Nếu khóa chính đã tồn tại, không tạo hàng mới; nếu log bị thay đổi ở nguồn nhưng ID vẫn như cũ, lệnh cũng không cập nhật bản sao đã có. SQL_TEXT của LOGON và ALTER USER được đặt None trước khi lưu; các hành động khác vẫn lưu SQL_TEXT nếu Oracle trả, có thể chứa dữ liệu nhạy cảm.

![Hình 15. Đường đi của một audit record trong ingest()](docs/handover_figures/15-ingest.svg)

Sau khi chèn các event, store đọc lại toàn bộ events sắp theo event_time,id. Khi các mốc có cùng thời gian, id là hash dùng để xác định thứ tự ổn định, không nhất thiết giống thứ tự gốc Oracle. Tiếp đó đọc các ID luật enabled=1, tạo set. detect(events, enabled) trả danh sách cặp (event_id, rule_id). executemany chèn các cặp vào alerts. UNIQUE(event_id,rule) ngăn một sự kiện tạo lặp cảnh báo của cùng một luật, kể cả quét lại. Khi context manager thoát thành công, sqlite3 commit giao dịch; nếu lỗi, rollback phần giao dịch đang mở. Context manager của sqlite3.Connection quản lý transaction, không tự bảo đảm đóng Connection như context manager Oracle; đây là một điểm kỹ thuật nên cải thiện bằng quản lý vòng đời kết nối rõ ràng.

### 10.4. Một ví dụ chống trùng bằng tay

Giả sử lần 1 Oracle trả event A, event B. SQLite chưa có gì: ingest thêm A và B. Lần 2 Oracle trả A, B, C. ID A và B đã có nên bỏ qua; C được thêm. Tổng số hàng là 3, không phải 5. Detection vẫn đọc toàn bộ A, B, C để xét cửa sổ thời gian. Nếu B trước đó đã khớp R02 thì cặp (ID_B,R02) đã có; lần quét mới không tạo thêm một cảnh báo giống hệt. Khi luật bị tắt, hàng cảnh báo đã có không bị xóa, vì thao tác toggle chỉ thay đổi bảng rules.

### 10.5. store.rows(), change() và ALERTS

rows(sql,params) mở SQLite, thực thi SELECT và chuyển từng sqlite3.Row thành dict. change(sql,params) thực thi một câu lệnh ghi như UPDATE rules. ALERTS là biến chuỗi SQL, không phải bảng thứ năm. Giá trị là select a.id,a.rule,a.status,e.* from alerts a join events e on e.id=a.event_id. JOIN ghép một cảnh báo với dữ liệu sự kiện mà nó tham chiếu; khác UNION ALL của privileges(). Chú ý cả a.id và e.id cùng tên cột; code dùng dict từ sqlite3.Row và các route cần ID cảnh báo. Có thể cải tiến bằng alias tách alert_id và event_id rõ ràng, tránh tên cột trùng. Các route hiện tại dùng ALERTS để hiển thị và xuất CSV.

## 11. Bộ luật phát hiện

### 11.1. Vì sao tách detection.py khỏi store.py?

Đến đây ta đã có một danh sách event, mỗi hàng chứa id, username, action, return_code và event_time. Ta muốn xác định hàng nào cần chú ý. Đây là bài toán xử lý dữ liệu thuần Python; không cần mở Oracle, tạo website hay biết mật khẩu. Vì thế detection.py chỉ import datetime, timedelta, defaultdict, deque. Tách thuật toán khỏi I/O giúp kiểm thử độc lập bằng list dictionary nhỏ.

RULES là dictionary ánh xạ ID luật tới tuple bốn phần: tên tiếng Anh, mức độ, mô tả điều kiện, khuyến nghị. Ví dụ RULES["R03"][1] là CRITICAL. Tuple dùng để lưu các giá trị theo vị trí, không phải một bảng trong database. Khi ứng dụng khởi tạo store, nó chỉ lấy key từ RULES để đưa vào bảng rules. Khi hiển thị website, context processor truyền chính dictionary này sang template để đọc mô tả. Vì thế hai nguồn bổ sung nhau: code quy định ý nghĩa và thuật toán; SQLite lưu trạng thái bật/tắt và kết quả phát hiện.

### 11.2. Đầu vào, đầu ra và các biến trong detect()

detect(events, enabled) nhận danh sách sự kiện đã sắp theo thời gian và tập các ID luật đang bật. Tập set hỗ trợ kiểm tra membership bằng in. Kết quả là list tuple (event_id, rule_id). Hàm không tự chèn alert vào SQLite, không khóa tài khoản, không gọi procedure Oracle.

Mỗi lần gọi detect, hai defaultdict(deque) mới được tạo: failed chứa hàng đợi thời gian LOGON lỗi theo từng user, suspicious chứa hàng đợi thời gian sự kiện đáng ngờ theo từng user. defaultdict cho phép lấy một deque rỗng khi chưa có key. deque là hàng đợi hai đầu: append thêm phần tử mới ở cuối, popleft bỏ phần tử cũ nhất ở đầu. Thứ tự thời gian của input quan trọng vì việc loại bỏ phần tử cũ ở đầu chỉ có ý nghĩa nếu các mốc đã được xử lý theo trình tự.

Ở mỗi event e, u lấy username, a lấy action, code = int(e["return_code"] or 0) chuyển mã kết quả, t = datetime.fromisoformat(e["event_time"]) tạo datetime. hits bắt đầu là list rỗng cho sự kiện đó. Các điều kiện R01 đến R04 độc lập có thể thêm nhiều ID vào hits. Sau đó R05 xét hits hoặc LOGON lỗi, cuối cùng chỉ thêm những rule thuộc enabled vào alerts.

### 11.3. R01 — Repeated login failures (HIGH)

R01 tìm chuỗi đăng nhập thất bại của cùng tài khoản trong cửa sổ hai phút. Chỉ các event có action LOGON được xử lý vào failed[u]. Nếu code=0 thì q.clear(), nghĩa là reset chuỗi thất bại của tài khoản. Nếu code khác 0, thêm t vào hàng đợi rồi bỏ các mốc nhỏ hơn t - timedelta(minutes=2). Nếu độ dài còn đúng 3 thì thêm R01 vào hits. Khoảng cách đúng hai phút vẫn nằm trong cửa sổ do toán tử so sánh là nhỏ hơn, không phải nhỏ hơn hoặc bằng.

![Hình 16. Cách hàng đợi và cửa sổ R01 thay đổi](docs/handover_figures/16-r01.svg)

Dùng dữ liệu minh họa USER01:

| Thời điểm | Kết quả LOGON | Hàng đợi sau cập nhật | R01 |
|---|---|---|---|
| 10:00:00 | Lỗi | [10:00:00] | Không |
| 10:00:30 | Lỗi | [10:00:00,10:00:30] | Không |
| 10:01:00 | Lỗi | [10:00:00,10:00:30,10:01:00] | Có |
| 10:01:20 | Lỗi | 4 mốc | Không thêm ở event này |
| 10:01:40 | Thành công | [] | Không |

USER02 có hàng đợi độc lập. Một LOGON thành công của USER02 không reset USER01. Những thao tác không phải LOGON không xóa hàng đợi failed. Ý nghĩa consecutive trong luật là liên tiếp xét theo chuỗi LOGON của cùng user, không phải liên tiếp tuyệt đối giữa mọi hành động SQL. Đây là luật heuristic, không phải kết luận rằng mật khẩu bị tấn công. Ba lỗi có thể do người dùng gõ nhầm.

### 11.4. R02 — Unauthorized access (HIGH)

R02 kiểm tra code in (942,1031,2004). Hai mã 942 và 1031 thường gắn với lỗi không thấy đối tượng hoặc thiếu quyền; 2004 là giá trị audit từng quan sát trong môi trường đề tài và được bổ sung vào danh sách. Không đồng nhất mọi giá trị RETURN_CODE với lỗi client in ra. Một mã lỗi cũng có thể phát sinh vì cấu hình hoặc tên bảng sai, không tự chứng minh người dùng có chủ ý độc hại. R02 không kiểm tra mọi lỗi Oracle và không phân tích SQL injection. Điều kiện thực tế chỉ là ba mã audit trong code.

Khi một event phù hợp R02 và R02 đang bật, detect trả cặp ID event với "R02". store.ingest ghi cặp đó vào alerts. Event gốc vẫn nằm trong events với mã lỗi và các cột khác. Khi xem Security Alerts, JOIN theo event_id đưa chi tiết đó vào bảng cảnh báo.

### 11.5. R03 — Dangerous SQL (CRITICAL)

R03 kiểm tra a in ("DROP TABLE","TRUNCATE TABLE"). DROP TABLE và TRUNCATE TABLE có tác động lớn tới cấu trúc hoặc dữ liệu; nhưng nhiều hoạt động quản trị hợp lệ cũng dùng chúng. Code đánh dấu cả trường hợp thất bại lẫn thành công vì không thêm điều kiện return_code. Không nên diễn giải một cảnh báo R03 là chắc chắn dữ liệu bị xóa. Phải đọc mã kết quả và bối cảnh. R03 chỉ nhận đúng hai ACTION_NAME trên; không có parser SQL tổng quát hay phân tích mức thiệt hại của từng bảng.

### 11.6. R04 — Privilege abuse (HIGH)

R04 kiểm tra a.startswith("GRANT") và u thuộc USER01, USER02. Dự án coi việc cấp quyền do hai tài khoản nghiệp vụ này thực hiện là hoạt động cần rà soát. Từ chương 03 ta đã biết USER01 được cấp quyền SELECT WITH GRANT OPTION trên bảng mẫu, do đó có một trường hợp GRANT hợp lệ về mặt Oracle nhưng vẫn cần cảnh báo theo chính sách lab. Điều kiện không kiểm tra code thành công; cũng không kiểm tra chính xác quyền nào hoặc người nhận là ai. Đây là minh họa sự khác biệt giữa quyền hợp lệ về kỹ thuật và hành động cần rà soát theo quy định tổ chức. Không gọi mọi GRANT là tấn công.

### 11.7. R05 — Suspicious burst (MEDIUM)

R05 xét tương quan theo cùng username trong năm phút. Nếu một event đã có hits từ R01–R04 hoặc là LOGON lỗi, nó được thêm vào suspicious[u] một lần. Bỏ các mốc cũ hơn năm phút. Khi deque còn đúng 3 phần tử thì thêm R05 vào hits. Vì một sự kiện có thể thỏa hai luật nhưng chỉ append một lần, bộ đếm là số sự kiện, không phải số cảnh báo.

Một ví dụ minh họa: USER01 có một event mã lỗi quyền tại 10:00, một event GRANT tại 10:01, một event LOGON lỗi tại 10:03. Event thứ nhất khớp R02, event thứ hai khớp R04, event thứ ba góp vào suspicious dù chưa đủ R01. Event thứ ba làm hàng đợi có ba mốc trong năm phút nên R05 phát sinh ở event thứ ba. Điều này cho thấy R05 phụ thuộc vào điều kiện các luật trước và không chỉ xét lỗi đăng nhập. Một LOGON thành công reset failed nhưng không trực tiếp reset suspicious.

### 11.8. Enable/disable và những điểm dễ hiểu sai

Lọc enabled diễn ra ở cuối, sau khi tính hits và cập nhật deque. Do đó tắt R02 ngăn lưu cảnh báo R02 mới, nhưng một event vẫn có thể được tính vào R05 vì điều kiện R02 đã được tính trước khi lọc. Nếu muốn tắt R02 và đồng thời ngăn nó góp vào tương quan, phải sửa thuật toán, không chỉ sửa giao diện. Bật lại luật có thể tạo cảnh báo từ log cũ vì mỗi vòng sync chạy detect trên toàn bộ events đã lưu. Cảnh báo cũ không mất đi khi luật bị tắt.

Một thiết kế cần cân nhắc thêm là điều kiện len(q) == 3, chứ không phải >= 3. Nó tránh phát cảnh báo liên tục ở event thứ tư, thứ năm trong cùng chuỗi, nhưng cũng không tạo cảnh báo mới cho mọi cửa sổ liên tiếp vượt ngưỡng. Khi hàng đợi trượt về đúng ba, có thể phát tiếp. Không có cooldown theo thời gian độc lập hoặc incident correlation ID. Nếu viết báo cáo nên mô tả đúng điều kiện, không nói tất cả chuỗi trên ba sự kiện đều phát cảnh báo cho mọi hàng.

![Hình 17. Quan hệ giữa detect, enabled, alerts và lưu SQLite](docs/handover_figures/17-detection.svg)

### 11.9. Bài đọc code độc lập

Mở detection.py và tests/test_rules.py. Tìm biến ev() trong test. Đây là helper dựng dữ liệu giả lập chứa đúng các cột thuật toán cần. test_all kiểm tra đủ năm ID luật; test_oracle_audit_violation kiểm tra mã 2004; test_reset kiểm tra reset LOGON; test_disabled kiểm tra enabled rỗng; test_window kiểm tra các thất bại cách nhau quá hai phút. Các test này giúp chứng minh logic Python theo những trường hợp đã viết, không chứng minh mọi sự kiện từ Oracle đều được thu hoặc hệ thống nhận diện đúng mọi cuộc tấn công.

Có thể chạy riêng unit test bằng Python trong venv, không khởi động app và không thay đổi Oracle:

```powershell
Set-Location E:\ATCSDL
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_rules.py -v
```

Tài liệu này không chạy test mới; lệnh là hướng dẫn đọc và kiểm tra logic khi bạn chủ động thực hiện.

## 12. Từ dữ liệu đến các trang web

### 12.1. Đăng nhập website: admin khác ADMIN

Có hai hệ thống xác thực độc lập. Oracle xác thực các user database. Flask xác thực người quản trị website có username admin. Khi truy cập website chưa có session admin, before_request gọi auth() và redirect tới login. login.html là form HTML. Khi gửi form, trình duyệt chuyển username, password và CSRF token tới POST /login. Flask so sánh username với admin và dùng Werkzeug check_password_hash với web_hash trong .local.json. Mật khẩu web không được gửi cho Oracle trong quá trình này.

Hash mật khẩu là giá trị kiểm chứng một chiều, khác mã hóa có thể giải mã. File login.txt chứa mật khẩu ban đầu để người dùng vận hành; .local.json chứa hash và thông tin kết nối nhạy cảm. Không đưa chúng vào báo cáo hoặc kho mã chia sẻ. Flask dùng secret ký session cookie; cookie ký bảo vệ tính toàn vẹn, không có nghĩa nội dung cookie được mã hóa. SESSION_COOKIE_HTTPONLY hạn chế truy cập cookie từ JavaScript; SESSION_COOKIE_SAMESITE Strict hạn chế gửi cookie trong ngữ cảnh liên trang. Website hiện chỉ dùng HTTP trên localhost, chưa bật TLS.

CSRF là nguy cơ trang khác khiến trình duyệt của người đã đăng nhập gửi yêu cầu thay đổi trạng thái ngoài ý muốn. context() tạo token trong session nếu chưa có; template đưa token vào form; auth() dùng hmac.compare_digest so sánh token nhận từ POST với token session, từ chối HTTP 400 khi không hợp lệ. Sau login thành công, session.clear() rồi session["admin"]="admin"; token được sinh lại khi render trang sau. Logout xóa session và redirect login. Các cơ chế trên giảm một số rủi ro, không chứng minh website an toàn tuyệt đối. Chưa có MFA, nhiều role website, giới hạn thử mật khẩu hay triển khai HTTPS.

![Hình 18. Hai danh tính và hai đường xác thực](docs/handover_figures/18-auth.svg)

### 12.2. Dashboard: nguồn gốc từng con số

Route GET / gọi dashboard(). Nó đọc users = accounts() từ Oracle; các số lượng event và alert lấy SQLite bằng scalar(sql). scalar gọi store.rows rồi đọc trường n từ hàng đầu. SQL count(*) đếm số hàng; alias n đặt tên cột để Python đọc thống nhất.

| Thẻ | Nguồn | Cách tính |
|---|---|---|
| Recorded events | events | count(*) |
| Alerts | alerts | count(*) gồm OPEN và RESOLVED |
| Critical | alerts | count(*) where rule='R03' |
| Open accounts | DBA_USERS qua accounts() | status đúng OPEN |
| Locked accounts | DBA_USERS qua accounts() | chuỗi trạng thái chứa LOCKED |

Nếu accounts() thất bại, hai số trạng thái có thể bằng 0 vì danh sách rỗng; không coi 0 là xác nhận Oracle không có tài khoản. Health/error và flash phải được xem cùng. Timeline nhóm theo 10 ký tự đầu của event_time để lấy ngày UTC, giới hạn 14 ngày có dữ liệu gần nhất rồi đảo thứ tự tăng dần. Đây không nhất thiết là 14 ngày liên tiếp. Distribution nhóm alerts theo rule. Recent lấy tối đa tám cảnh báo theo a.id giảm dần, tức thứ tự ID nhập chứ không nhất thiết thứ tự thời gian event gốc.

dashboard.html nhận counts, timeline, distribution, recent qua render_template. Jinja sinh các thẻ số liệu. Chart.js nhận timeline và distribution được chuyển JSON bằng tojson, dùng map để tạo mảng nhãn và số lượng. Trình duyệt vẽ line chart và doughnut chart; biểu đồ không tự truy vấn Oracle. Nếu không có dữ liệu thì code không tạo chart tương ứng. Nếu website đang mở lâu, số liệu không tự thay đổi tức thì vì chưa có WebSocket hoặc cơ chế refresh dữ liệu nền từ browser; tải lại trang hoặc nhấn chức năng đồng bộ phù hợp.

### 12.3. Activity Monitoring

Route GET /activity đọc q từ query string, chuyển chữ hoa. SQL lọc username LIKE hoặc action LIKE, sắp event_time giảm dần, giới hạn 500 hàng. Giá trị q được bind vào dấu ? của SQLite; % bao quanh cho phép tìm chuỗi con. % và _ nhập vào vẫn có ngữ nghĩa wildcard LIKE, không phải tìm kiếm literal hoàn toàn. Hàm table truyền search=True để table.html hiện form tìm kiếm và nút Sync now.

Khi bấm Sync now, form POST /sync có CSRF. refresh() gọi chính sync() mà collector dùng, rồi flash trạng thái và redirect /activity. Không có thuật toán khác dành cho sync thủ công. Nếu đang sync nền, lock khiến lần sync này chờ đến khi có thể thực hiện. Sau redirect, activity() lại đọc SQLite. Một bản ghi thành công có return_code=0; template hiển thị SUCCESS, mã khác 0 hiển thị FAILED / ORA-xxxxx theo cách format. Do mã audit có thể khác lỗi client, nhãn ORA trên giao diện nên được hiểu là hiển thị mã được ghi nhận, không thay thế tra cứu lỗi thực tế. Nội dung sql_text được đặt trong details để mở khi cần.

### 12.4. Detection Rules

Route GET /rules đọc toàn bộ bảng rules qua store.rows. rules.html dùng ID để tra tên, mức độ, mô tả và khuyến nghị từ dictionary RULES do context() cung cấp. Bấm Enable/Disable gửi POST /rules/<rule> tới toggle(rule). Hàm từ chối ID không có trong RULES; với ID hợp lệ, update rules set enabled=1-enabled where id=? đảo 0 thành 1 hoặc 1 thành 0. Không sửa source detection.py, không sửa audit policy Oracle, không xóa log. Cách bật/tắt này chỉ ảnh hưởng kết quả mới khi detect đọc lại tập enabled.

### 12.5. Security Alerts

Route GET /alerts dùng store.ALERTS để JOIN alerts và events, sắp theo a.id giảm dần và giới hạn 500. Template đọc rules[r.rule] để hiển thị severity và recommendation. Mỗi cảnh báo đang OPEN có nút Mark resolved. Đây là thao tác đánh dấu đã xem xét, không gọi Oracle. Khi POST /alerts/<int:aid>/resolve được xử lý, resolve() cập nhật status RESOLVED nếu đang OPEN, và khi rowcount khác 0 ghi incident có action Review, operator admin, result Resolved. Hai lệnh SQLite cùng context transaction. Nhấn lại hoặc gửi ID không ở OPEN sẽ không tạo incident Review thêm theo điều kiện hiện tại. Cần phân biệt Review với thao tác khóa tài khoản, dù cả hai có thể làm alert chuyển trạng thái.

### 12.6. Incident history và Reports

Route GET /incidents lấy tất cả incidents theo id giảm dần. Các hàng này mô tả người quản trị web đã thực hiện hoặc ghi nhận việc xử lý: alert_id có thể rỗng, username là tài khoản Oracle mục tiêu, operator là tài khoản web, action và result cho biết thao tác/kết quả. created mặc định CURRENT_TIMESTAMP của SQLite, thông thường là UTC. Audit của Oracle và incident của Python là hai loại bản ghi khác nhau.

GET /reports render trang có các link tải CSV activity, alerts, incidents. GET /reports/<kind>.csv gọi export(kind). Hàm chọn SQL theo dictionary cố định, trả 404 với kind ngoài ba loại, lấy dữ liệu qua store.rows, ghi CSV vào StringIO. Nếu có hàng, DictWriter ghi header theo key của hàng đầu và ghi từng row. Nếu chuỗi bắt đầu bằng =, +, -, @, tab hoặc carriage return, code thêm dấu nháy đơn để giảm nguy cơ phần mềm bảng tính diễn giải thành công thức. Cách này không phải cam kết xử lý mọi dạng CSV injection. Response có BOM UTF-8, MIME text/csv và Content-Disposition attachment. Khi không có dữ liệu, code không ghi header. Không đọc file báo cáo Word để sinh CSV.

![Hình 19. Mỗi route đọc đúng nguồn dữ liệu](docs/handover_figures/19-pages.svg)

## 13. Xử lý tài khoản và cảnh báo

### 13.1. Hai cơ chế khác nhau ở Oracle

ACCOUNT LOCK thay đổi trạng thái tài khoản để ngăn kết nối mới thông thường. Nó không tự kết thúc các phiên đã thiết lập. Nếu một session còn sống và vẫn có quyền, session đó có thể tiếp tục thực hiện thao tác. ACCOUNT UNLOCK cho phép tài khoản đăng nhập lại khi các điều kiện khác phù hợp. REVOKE thu hồi grant đã cấp; nếu quyền hiệu lực không còn từ nguồn khác thì thao tác cần quyền đó sẽ bị từ chối. Nó không đồng nghĩa khóa user. Khi một grant đối tượng có WITH GRANT OPTION bị thu hồi, các grant phụ thuộc có thể bị ảnh hưởng theo cơ chế Oracle; cần xem nguồn grant và các quyền khác trước khi kết luận.

Trong dự án, hai thao tác này được thực hiện có chủ đích bởi quản trị viên trên hai tài khoản thử nghiệm. Alert chỉ là tín hiệu, không tự kích hoạt lệnh Oracle. Mục đích là tránh phản ứng tự động khi có false positive. Việc khóa hoặc thu hồi quyền có thể ảnh hưởng nghiệp vụ, nên website có yêu cầu xác nhận.

### 13.2. Từ biểu mẫu Attack prevention đến action()

GET /prevention gọi prevention(), render prevention.html với danh sách users từ Oracle và tối đa 100 alert OPEN từ SQLite. Form cho phép chọn USER01 hoặc USER02, chọn lock/unlock/revoke, chọn quyền nếu revoke, chọn alert liên quan (không bắt buộc), đánh dấu confirm. CSRF đi kèm form.

POST /prevention gọi action(). Trước đó auth() đã kiểm tra session và CSRF. action đọc request.form, kiểm tra confirm == "yes", user thuộc hai tài khoản, op thuộc ba hành động, priv hợp lệ nếu revoke. Nếu aid được cung cấp và có giá trị truthy, truy vấn SQLite kiểm tra alert thuộc username mục tiêu; không khẳng định alert vẫn OPEN trong kiểm tra server này, dù giao diện chỉ liệt kê OPEN. Không nên cho rằng dropdown frontend là lớp xác thực duy nhất: backend còn phải kiểm tra.

Sau xác minh, action gọi oracle.prevent(user, op, priv). Hàm prevent trong oracle_db.py kiểm tra user một lần nữa, mở kết nối ATC_MONITOR, tạo cursor và gọi procedure qua cur.callproc. Với lock/unlock nó gọi ATC_GUARD.LOCK_LAB với giá trị số tương ứng; revoke gọi ADMIN.ATC_REVOKE. Hai procedure do 002 tạo, giới hạn đối tượng ngay trong Oracle. Chương trình gọi xong thì commit Connection. DDL/DCL Oracle có đặc điểm commit riêng, nên không giả định có thể rollback các thay đổi bằng SQLite.

![Hình 20. Chuỗi gọi khi quản trị viên xác nhận xử lý](docs/handover_figures/20-response.svg)

### 13.3. Sau khi Oracle xử lý, trạng thái ứng dụng thay đổi ở đâu?

Nếu oracle.prevent không ném exception, action đặt result = "SUCCESS". Nếu có alert liên kết, store.change cập nhật status RESOLVED. Nếu có lỗi trong khối try, result = "FAILED: " + nội dung lỗi. Sau đó store.change ghi incidents gồm aid, user, action, operator lấy từ session, result. Flash thông báo và redirect trang prevention.

Quan hệ cần ghi nhớ: Oracle là nơi có trạng thái tài khoản thật. SQLite chỉ giữ lịch sử kết quả mà ứng dụng ghi nhận. Hai hệ thống không có transaction phân tán trong thiết kế này. Nếu Oracle thay đổi thành công nhưng ghi alert hoặc incident thất bại, có thể xuất hiện sai lệch giữa lịch sử và trạng thái thực. Nếu đọc thấy FAILED, không luôn suy ra Oracle chưa thay đổi; exception cũng có thể đến từ bước SQLite sau khi Oracle thành công. Đối chiếu lại DBA_USERS hoặc DBA_TAB_PRIVS để xác nhận. Nếu ghi incidents ngoài try bị lỗi, yêu cầu có thể thất bại HTTP dù Oracle đã thực thi.

### 13.4. Phân biệt resolve và response qua ví dụ

Một alert R02 đang OPEN cho USER01. Nếu quản trị viên chọn Mark resolved, ứng dụng ghi Review và status RESOLVED trong SQLite; quyền Oracle vẫn nguyên. Nếu quản trị viên chọn thao tác xử lý được phép qua Attack prevention, hệ thống gửi yêu cầu tới Oracle và chỉ khi xử lý thành công mới dự kiến cập nhật trạng thái alert liên quan. Hai đường có thể cùng kết thúc ở RESOLVED, nhưng ý nghĩa nghiệp vụ khác nhau. Vì vậy khi bảo vệ đề tài, cần chỉ cả trạng thái Oracle sau thao tác và incident history, không chỉ chụp màu badge của alert.

### 13.5. Phạm vi và giới hạn của procedure

ATC_GUARD có ALTER USER nhưng procedure chỉ chấp nhận USER01/USER02 và giá trị khóa 0/1. ADMIN.ATC_REVOKE chỉ chấp nhận hai user và bốn quyền trên một bảng mẫu. Cả hai có AUTHID DEFINER. ATC_MONITOR chỉ được EXECUTE theo cấu hình. Đây là mô hình ủy quyền có giới hạn, không phải một API SQL tùy ý. Không mở rộng danh sách mục tiêu hay quyền trong source chỉ để thử nghiệm. Nếu tài khoản ATC_MONITOR bị xâm phạm, phạm vi ảnh hưởng vẫn có những khả năng đọc dữ liệu quản trị và gọi các procedure đã cấp; cần bảo vệ cấu hình chứa mật khẩu.

## 14. Đọc hiểu các ca thực nghiệm và kiểm thử

### 14.1. demo.py là chương trình khách, không phải collector

demo.bat gọi demo.py trong venv. Script demo đọc thông tin xác thực lab từ 001_create_users.sql, xác minh đúng ba tài khoản và DSN localhost:1521/FREEPDB1. Hàm conn(u,p=None) tạo kết nối trực tiếp Oracle bằng danh tính user truyền vào; khác oracle_db.connect dùng danh tính dịch vụ cố định. Hàm execute gửi SQL qua cursor, fetchall nếu có kết quả, đối chiếu trường hợp lỗi dự kiến. Nó không chèn event trực tiếp vào monitor.sqlite3.

Script sử dụng các hoạt động hợp lệ và các ca kiểm tra từ chối trong môi trường cục bộ để tạo audit thực. Nó kiểm tra quyền đọc, quyền sửa, khả năng cấp tiếp quyền đã thiết kế trong lab, các hoạt động quản trị trên bảng thử nghiệm riêng và số hữu hạn ca xác thực âm tính. Bảng scratch riêng giúp không xóa bảng mẫu. Có finally để thu hồi quyền tạm thời và dọn bảng, rollback thay đổi dữ liệu mẫu ở ca UPDATE. Tuy vậy, đây vẫn là bài thực nghiệm có tác động thật tới Oracle và có giả định về cấu hình ban đầu. Không chạy tùy tiện khi tài khoản đang khóa, quyền đã thay đổi hoặc hệ thống dùng cho dữ liệu thật. Nếu ca thực nghiệm thất bại giữa chừng, kiểm tra trạng thái trước khi chạy lại. Demo không tạo lại môi trường và không chạy bộ phát hiện trực tiếp; collector đọc audit ở vòng tiếp theo.

### 14.2. Unit test, integration test và browser test

Unit test kiểm tra một đơn vị logic với dữ liệu nhỏ, không yêu cầu Oracle thật. tests/test_rules.py thuộc loại này. Integration test kiểm tra nhiều thành phần làm việc cùng nhau, ví dụ yêu cầu Flask thay đổi Oracle rồi kiểm tra trạng thái thật. Browser test dùng trình duyệt để xác minh trải nghiệm người dùng và luồng HTTP. Một unit test PASS không thay thế được kiểm tra kết nối Oracle hoặc browser.

tests/browser_acceptance.py dùng Playwright điều khiển Chrome headless trên website cục bộ. Nó kiểm tra chuyển hướng khi chưa đăng nhập, đăng nhập sai và đúng, các route, biểu đồ, bật/tắt luật rồi phục hồi, tìm kiếm, sync liên tiếp khi giả định không có sự kiện mới, tải CSV và logout. Kết quả và ảnh được lưu docs/evidence. Playwright là phụ thuộc kiểm thử riêng, chưa được khai báo trong requirements.txt ba thư viện runtime. Đường dẫn Chrome hard-code theo máy. Do đó không phải cứ setup.bat xong là đủ mọi phụ thuộc để chạy toàn bộ browser test trên máy khác.

tests/browser_response.py kiểm tra phản ứng trên trình duyệt và đối chiếu trạng thái Oracle. Nó kiểm tra cấu hình ban đầu, có bước phục hồi tài khoản/quyền trong finally, kiểm tra kết quả và lưu minh chứng. tests/response_smoke.py dùng Flask test_client, tạo session giả lập, gửi yêu cầu route mà không dùng browser. Đây là script cũ không tự cấp lại UPDATE sau ca thu hồi, nên không nên chạy như bài tập vô hại. Ưu tiên đọc source trước, hiểu điều kiện đầu vào và hậu quả. Không chạy tất cả test tích hợp bừa bãi chỉ vì tên file nằm trong tests.

### 14.3. Cách đọc minh chứng

Một ảnh Dashboard chỉ chứng minh giao diện hiển thị tại thời điểm chụp. Để chứng minh audit thật, cần đối chiếu bản ghi Oracle và bản sao SQLite bằng các trường nhận diện, thời gian, user, action, return_code. Để chứng minh phát hiện, cần so sánh điều kiện luật với event cụ thể. Để chứng minh xử lý, cần đối chiếu trạng thái hoặc grant tại Oracle sau hành động. Để chứng minh không ghi trùng, cần kiểm tra hai vòng sync trên dữ liệu không phát sinh sự kiện mới. Không dùng số alert tổng làm chỉ số độ chính xác của thuật toán nếu chưa có tập nhãn và phép đánh giá false positive/false negative.

Tài liệu này không chạy demo, test tích hợp, truy vấn mới để đo kết quả, hoặc thay đổi quyền. Các mô tả kết quả là cách đọc source hoặc ví dụ. Kết quả thực nghiệm đã lưu trong docs/evidence cần được đối chiếu khi viết báo cáo chính thức.

## 15. Vận hành và giới hạn

### 15.1. Khi mở dự án ở máy đã setup

Dùng run.bat tại E:\ATCSDL. Đọc login.txt tại chỗ để đăng nhập; không chia sẻ nội dung. Mở SQL Developer nếu cần xem trạng thái Oracle độc lập. Các file Python có thể đọc trong editor mà không chạy. Nếu chỉ muốn tìm hiểu một chức năng, có thể mở website hiện có rồi lần theo route và module tương ứng. Không chạy setup lại nếu chỉ để học code. Không xóa monitor.sqlite3 để làm sạch giao diện vì có thể làm mất lịch sử.

Nếu website không mở, kiểm tra docs/startup.log trước, rồi docs/webserver.log. Nếu web mở nhưng collector error, kiểm tra Oracle connection và thông báo thực tế. Nếu login web lỗi, phân biệt sai mật khẩu website với lỗi Oracle; hai hệ thống xác thực riêng. Nếu quyền hoặc trạng thái hiển thị không đúng, kiểm tra connection SQL Developer đang ở đúng PDB và truy vấn metadata trực tiếp. Nếu số lượng alert bất ngờ, xem log và quy tắc enabled, không thay đổi bộ phát hiện chỉ để số đẹp.

### 15.2. Giới hạn kiến trúc

Phạm vi là ba tài khoản trên một PDB, không phải công cụ giám sát toàn bộ RDBMS nói chung. Oracle-specific views và procedure không chuyển nguyên trạng sang SQL Server/MySQL/PostgreSQL. Collector poll theo chu kỳ, không phải luồng audit streaming thời gian thực. Chỉ đọc cửa sổ bảy ngày và quét lại toàn bộ sự kiện SQLite mỗi lần. Không có retention, watermark, chống sửa log, quy trình backup hoặc đánh giá hiệu suất quy mô lớn. Không có parser SQL injection, không có tính quyền hiệu lực đầy đủ, không có kết thúc session Oracle đang chạy. Response chỉ có hai tài khoản và một bảng mẫu, yêu cầu người quản trị xác nhận.

Về bảo mật ứng dụng, chạy HTTP trên loopback giảm phạm vi truy cập nhưng không thay thế TLS, phân quyền nhiều role, MFA hoặc bảo vệ dữ liệu tại máy. Cấu hình có mật khẩu dịch vụ dạng đọc được; thông tin xác thực lab trong SQL setup là cố định. Các mã lỗi, tên user và SQL_TEXT có thể là dữ liệu nhạy cảm. Không công bố log thô nếu chưa xử lý. SQLite và Oracle không cùng transaction; cần cơ chế reconciliation nếu nâng cấp. Đừng trình bày các hạn chế như chức năng đã có.

### 15.3. Sơ đồ kiến trúc cuối cùng chỉ đọc sau các chương trên

![Hình 21. Tổng kết nguồn gốc, điều phối và các nguồn dữ liệu](docs/handover_figures/21-overview.svg)

Hình này dùng màu để phân biệt Oracle, Python, file và giao diện, nhưng nhãn cạnh mới quyết định quan hệ. Các liên kết Phase 1 được trình bày riêng ở Hình 03, 06, 07; sơ đồ cuối chỉ tổng kết Phase 2. app.py là điều phối. store không trực tiếp gọi collector. Oracle có vai trò ghi audit và thực thi quyền. SQLite chỉ lưu dữ liệu giám sát và trạng thái ứng dụng. Browser gửi HTTP; không kết nối Oracle. Các quan hệ chi tiết đã được giải thích trước, nên không có tên bí ẩn xuất hiện lần đầu ở hình cuối.

## 16. Bản đồ mã nguồn và đối chiếu báo cáo

### 16.1. Chỉ dẫn tìm đoạn code theo câu hỏi

| Bạn đang thắc mắc | File | Tìm từ khóa |
|---|---|---|
| Ai tạo ADMIN và hai user? | sql/001_create_users.sql | CREATE USER |
| Ai tạo bảng sinh viên? | sql/002_monitor_setup.sql | create table ADMIN.ATC_STUDENTS |
| Ai cấp quyền ATC_MONITOR? | sql/002_monitor_setup.sql | grant select, grant execute |
| Mật khẩu dịch vụ từ đâu? | provision.py | pw, settings, __MONITOR_PASSWORD__ |
| .local.json được đọc thế nào? | collector/oracle_db.py | def config |
| Python đăng nhập Oracle? | collector/oracle_db.py | def connect |
| Cursor trả dictionary thế nào? | collector/oracle_db.py | def query |
| Website hiển thị tài khoản? | app.py, oracle_db.py, templates/database.html | def database, def accounts, def users |
| Website hiển thị quyền? | app.py, oracle_db.py, templates/table.html | def account, def privileges |
| Oracle ghi audit do đâu? | sql/002_monitor_setup.sql | create audit policy |
| Ai gọi collector? | app.py | def sync, def collector_loop |
| Ai tạo SQLite? | store.py, app.py | def db, def init, store.init() |
| ID sự kiện được tính thế nào? | store.py | sha256 |
| Năm luật nằm ở đâu? | detection.py | RULES, def detect |
| Enable luật ảnh hưởng gì? | app.py, store.py, detection.py | def toggle, enabled |
| Alert JOIN với event ở đâu? | store.py | ALERTS |
| Mark resolved có gọi Oracle không? | app.py | def resolve |
| Ai gửi procedure tới Oracle? | app.py, oracle_db.py | def action, def prevent, callproc |
| Ai mở web server? | run.bat, launcher.py, app.py | launcher.py, def main, serve |
| CSV sinh từ đâu? | app.py | def export |
| Kiểm tra thuật toán thuần Python? | tests/test_rules.py | class RulesTest |

Tên hàm và chuỗi tìm kiếm ổn định hơn số dòng vì file có thể được thêm comment. Đây là bảng tìm kiếm theo câu hỏi, không phải danh sách bắt buộc học thuộc.

### 16.2. Mạch đọc báo cáo

Mục 2.1 về Oracle Database và PDB nên được đọc cùng chương 02, 03, 06 của tài liệu này. Mục 2.2 xác thực, phân quyền, trạng thái tài khoản đọc cùng chương 03, 04, 07 và 13. Khi tới Unified Auditing, đọc chương 08, 09. Khi báo cáo nói lưu trữ và chuẩn hóa, đọc chương 10. Khi nói thuật toán, đọc chương 11. Khi nói chức năng web, đọc chương 12, 13. Khi nói triển khai thực nghiệm, đọc chương 14. Không cần đọc toàn bộ app.py trước khi hiểu từng chức năng. Báo cáo Word và README vận hành vẫn là tài liệu riêng; bản này dùng cho chuyển giao hiểu biết.

### 16.3. Tự kiểm tra sau khi đọc

Nếu đã hiểu, bạn có thể giải thích bằng lời: tại sao một user có CREATE SESSION nhưng không đọc được bảng? Vì sao DBA_USERS có dữ liệu dù Python chưa chạy? Vì sao tên USER01 truyền vào privileges không đổi danh tính kết nối? Ai thực thi DDL tạo bảng và ai sở hữu bảng? Khi tắt website, Oracle có còn ghi audit theo policy hay không? Tại sao A xuất hiện hai lần trong cửa sổ collect mà SQLite chỉ giữ một ID? Vì sao một event có thể sinh hai alert? Tại sao Mark resolved không khóa user? Khi account lock được thực hiện, session đang tồn tại có bị ngắt không? Nếu log SQLite ghi FAILED, vì sao vẫn phải đối chiếu Oracle? Nếu trả lời được những câu này và tìm được đoạn code tương ứng, bạn đã hiểu mạch dự án hơn việc học thuộc sơ đồ.

### 16.4. Tài liệu tham chiếu lý thuyết để đọc sâu

- Oracle Database 26ai Concepts: https://docs.oracle.com/en/database/oracle/oracle-database/26/cncpt/
- Oracle Database Security Guide: https://docs.oracle.com/en/database/oracle/oracle-database/26/dbseg/
- Oracle Database Reference: https://docs.oracle.com/en/database/oracle/oracle-database/26/refrn/
- Python sqlite3: https://docs.python.org/3/library/sqlite3.html
- python-oracledb documentation: https://python-oracledb.readthedocs.io/
- Flask documentation: https://flask.palletsprojects.com/

Đây là các đầu mối đọc thêm, không phải tuyên bố đã kiểm tra trực tuyến từng trang trong lượt viết tài liệu. Nền tảng lý thuyết trong bản này được giải thích cùng mã nguồn thực tế đã đọc; các ví dụ bảng và log được ghi chú là minh họa. Tài liệu không chứa giá trị mật khẩu hoặc secret thật. Không sửa code ứng dụng, báo cáo Word, Oracle hoặc SQLite để viết tài liệu.
