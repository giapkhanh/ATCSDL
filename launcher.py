"""ATCSDL launcher: validate Oracle and web app, repair only the local FREE lab."""

# === 1. ĐƯỜNG DẪN, DỊCH VỤ VÀ CẤU HÌNH KHỞI ĐỘNG ===
import ctypes
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "docs" / "startup.log"
HOME = Path(r"E:\OracleAIDatabaseApp\dbhomeFree")
SQLPLUS = HOME / "bin" / "sqlplus.exe"
DB_SERVICE = "OracleServiceFREE"
LISTENER_SERVICE = "OracleOraDB23Home1TNSListener"
URL = "http://127.0.0.1:8765"
# Truyền Oracle Home/SID riêng cho tiến trình con; không đổi biến môi trường hệ thống.
ENV = dict(os.environ, ORACLE_SID="FREE", ORACLE_HOME=str(HOME))
ENV["PATH"] = str(HOME / "bin") + os.pathsep + ENV.get("PATH", "")
LOG.parent.mkdir(exist_ok=True)


# === 2. HÀM HỖ TRỢ ===
# Ghi cùng thông báo ra console và startup.log.
def log(message):
    text = str(message)
    print(text, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(datetime.datetime.now().isoformat(timespec="seconds") + " " + text + "\n")


# Chạy tiến trình con, thu stdout/stderr và mã thoát, có timeout.
def run(args, timeout=40, input=None):
    result = subprocess.run(
        [str(a) for a in args],
        input=input,
        text=True,
        capture_output=True,
        errors="replace",
        cwd=ROOT,
        env=ENV,
        timeout=timeout,
    )
    return result.returncode, result.stdout + result.stderr


# Gọi PowerShell để kiểm tra dịch vụ Windows.
def ps(script, timeout=90):
    code, out = run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], timeout
    )
    if code:
        raise RuntimeError(out.strip() or f"PowerShell exit code {code}")
    return out.strip()


# Gọi SQL*Plus bằng xác thực hệ điều hành cho tác vụ quản trị.
def sql(statement, timeout=120, check=True):
    commands = (
        "set heading off feedback off pagesize 0 linesize 250 trimspool on\nwhenever sqlerror exit sql.sqlcode\n"
        + statement
        + "\nexit\n"
    )
    code, out = run([SQLPLUS, "-L", "-S", "/", "as", "sysdba"], timeout, commands)
    log(out.strip() or "(SQL*Plus completed without output)")
    if check and (code or re.search(r"\b(?:ORA|SP2)-\d+", out)):
        raise RuntimeError("SQL*Plus failed; see startup.log")
    return code, out


# Đọc trạng thái thực tế của instance, phân biệt với trạng thái Windows Service.
def instance():
    _, out = sql("select 'ATC_INSTANCE=' || status from v$instance;", check=False)
    m = re.search(r"ATC_INSTANCE=(OPEN|MOUNTED|STARTED|OPEN MIGRATE)\b", out)
    return (m.group(1) if m else None), out


# Đọc trạng thái dịch vụ Windows theo tên.
def service_state(name):
    return ps(f"(Get-Service -Name '{name}' -ErrorAction Stop).Status.ToString()")


# Chỉ khởi động dịch vụ nếu chưa Running.
def ensure_service(name):
    if service_state(name) == "Running":
        return
    log("Starting " + name)
    ps(
        f"$ErrorActionPreference='Stop'; Start-Service -Name '{name}'; (Get-Service -Name '{name}').WaitForStatus('Running',[TimeSpan]::FromSeconds(60))"
    )


# === 3. KIỂM TRA KẾT NỐI THẬT ===
# Đăng nhập bằng tài khoản dịch vụ, kiểm tra PDB, ba user và quyền đọc audit.
def probe():
    try:
        from collector.oracle_db import config
        import oracledb

        c = config()
        if (
            c["dsn"].lower() not in ("localhost:1521/freepdb1", "127.0.0.1:1521/freepdb1")
            or c["db_user"].upper() != "ATC_MONITOR"
        ):
            raise ValueError("Unexpected Oracle DSN or account; refusing automatic repair")
        # Giới hạn chờ kết nối và số lần retry của driver.
        params = oracledb.ConnectParams(tcp_connect_timeout=3, retry_count=0)
        with oracledb.connect(
            user=c["db_user"], password=c["db_password"], dsn=c["dsn"], params=params
        ) as db, db.cursor() as cur:
            db.call_timeout = 5000
            cur.execute("select sys_context('USERENV','CON_NAME') from dual")
            if cur.fetchone()[0] != "FREEPDB1":
                raise RuntimeError("Wrong PDB")
            cur.execute(
                "select count(*) from dba_users where username in ('ADMIN','USER01','USER02')"
            )
            if cur.fetchone()[0] != 3:
                raise RuntimeError("Lab accounts missing; no provisioning attempted")
            cur.execute(
                "select count(*) from (select 1 from unified_audit_trail where rownum=1)"
            )
            cur.fetchone()
        return True, ""
    except Exception as e:
        return False, str(e)


# Thử lại probe trong cửa sổ thời gian giới hạn.
def wait_db(seconds=30):
    deadline = time.monotonic() + seconds
    last = ""
    while time.monotonic() < deadline:
        ok, last = probe()
        if ok:
            return True
        time.sleep(2)
    log("Database probe failed: " + last)
    return False


# Xác minh DSN, tài khoản dịch vụ và đường dẫn SQL*Plus trước khi xử lý.
def check_config():
    from collector.oracle_db import config

    c = config()
    if (
        c["dsn"].lower() not in ("localhost:1521/freepdb1", "127.0.0.1:1521/freepdb1")
        or c["db_user"].upper() != "ATC_MONITOR"
    ):
        raise RuntimeError("Unexpected database configuration. Repair stopped.")
    if not SQLPLUS.is_file():
        raise RuntimeError("Oracle SQL*Plus not found: " + str(SQLPLUS))


# === 4. KHÔI PHỤC ORACLE CỤC BỘ ===
# Giới hạn ở dịch vụ FREE; từ chối restart nếu instance đang OPEN/MOUNTED hoặc trạng thái không rõ.
def restart_failed_instance():
    state, out = instance()
    if state in ("OPEN", "OPEN MIGRATE", "MOUNTED"):
        raise RuntimeError("Instance is mounted/open; refusing service restart")
    if state not in (None, "STARTED"):
        raise RuntimeError("Unexpected instance state; refusing service restart")
    if state is None and not re.search(r"ORA-(01034|01012|27101|12560)", out):
        raise RuntimeError("Unknown instance state; refusing service restart")
    # Confirm the Windows service is the expected installation and the only Oracle instance process.
    expected = str(HOME / "bin" / "ORACLE.EXE")
    script = r"""
$ErrorActionPreference='Stop'
$s=Get-CimInstance Win32_Service -Filter "Name='OracleServiceFREE'"
if(-not $s -or $s.PathName -notmatch '^"?(.+?\\ORACLE\.EXE)"?\s+FREE\s*$'){throw 'Unexpected Oracle service path'}
if($Matches[1] -ine '__EXPECTED__'){throw 'Oracle home mismatch'}
$others=@(Get-CimInstance Win32_Process -Filter "Name='oracle.exe'" | Where-Object {$_.ProcessId -ne $s.ProcessId})
if($others.Count -ne 0){throw 'Another Oracle instance exists; restart refused'}
if((Get-Service OracleServiceFREE).Status -ne 'Stopped'){
 Stop-Service -Name OracleServiceFREE
 (Get-Service OracleServiceFREE).WaitForStatus('Stopped',[TimeSpan]::FromSeconds(90))
}
Start-Service -Name OracleServiceFREE
(Get-Service OracleServiceFREE).WaitForStatus('Running',[TimeSpan]::FromSeconds(90))
'OracleServiceFREE restarted.'
""".replace("__EXPECTED__", expected)
    log(ps(script, timeout=210))


# Kiểm tra dịch vụ, instance, trạng thái PDB và đăng ký với listener.
def bring_up():
    check_config()
    ensure_service(LISTENER_SERVICE)
    ensure_service(DB_SERVICE)
    if wait_db(8):
        log("Oracle connection already healthy.")
        return
    # Xác định instance hiện tại để chọn startup, mount hoặc open.
    state, out = instance()
    if state is None:
        if not re.search(r"ORA-(01034|01012|27101)", out):
            raise RuntimeError("Unable to determine instance status; no repair attempted")
        code, out = sql("startup", timeout=180, check=False)
    elif state == "STARTED":
        code, out = sql(
            "alter database mount;\nalter database open;", timeout=180, check=False
        )
    elif state == "MOUNTED":
        code, out = sql("alter database open;", timeout=180, check=False)
    elif state == "OPEN":
        code, out = 0, ""
    else:
        raise RuntimeError("Unexpected instance mode: " + str(state))
    # Chỉ thử khôi phục các lỗi đã nhận diện; lỗi khác dừng và ghi nhật ký.
    if code or re.search(r"\b(?:ORA|SP2)-\d+", out):
        if re.search(r"ORA-0?1102|ORA-09341|OSD-04400|ORA-01012|ORA-01034", out):
            log("Recognized mount/semaphore failure. One scoped service restart.")
            restart_failed_instance()
            if wait_db(25):
                log("Oracle healthy after service restart.")
                return
            state, out = instance()
            if state is None and re.search(r"ORA-(01034|01012|27101)", out):
                sql("startup", timeout=180)
            elif state == "STARTED":
                sql("alter database mount;\nalter database open;", timeout=180)
            elif state == "MOUNTED":
                sql("alter database open;", timeout=180)
            elif state != "OPEN":
                raise RuntimeError("Unexpected instance state after restart")
        else:
            raise RuntimeError("Unrecognized Oracle startup failure. No forced recovery.")
    # Xác nhận instance OPEN trước khi kiểm tra FREEPDB1.
    state, _ = instance()
    if state != "OPEN":
        raise RuntimeError("Oracle instance did not reach OPEN")
    _, out = sql("select 'ATC_PDB=' || open_mode from v\u0024pdbs where name='FREEPDB1';")
    if "ATC_PDB=MOUNTED" in out:
        sql("alter pluggable database FREEPDB1 open;")
    elif "ATC_PDB=READ WRITE" not in out:
        raise RuntimeError("FREEPDB1 not in an expected open mode")
    sql("alter system register;")
    if not wait_db(60):
        raise RuntimeError("Oracle monitor login not ready; see startup.log")
    log("Oracle, PDB, listener and audit access verified.")


# === 5. KIỂM TRA WEB SERVER ===
# Đọc trang login để nhận diện website đang chạy.
def web_status():
    try:
        with urllib.request.urlopen(URL + "/login", timeout=3) as response:
            data = response.read(262144).decode("utf-8", errors="replace")
            return (
                response.status == 200
                and "ATCSDL" in data
                and "Administrator sign in" in data
            )
    except Exception:
        return False


# Kiểm tra cổng 8765; tránh khởi động trùng hoặc dừng nhầm dịch vụ.
def port_in_use():
    import socket

    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", 8765)) == 0


# === 6. QUYỀN ADMINISTRATOR WINDOWS ===
# Chỉ helper khôi phục Oracle yêu cầu UAC; website vẫn chạy với quyền người dùng.
def elevated_repair():
    # Use the standard Windows UAC dialog; no changes to UAC settings.
    log("Requesting Administrator approval to repair Oracle services.")
    args = subprocess.list2cmdline([str(ROOT / "launcher.py"), "--repair-oracle"])
    exe = str(Path(sys.executable))

    # ShellExecuteEx waits for the elevated helper. Exit status is confirmed independently with a DB probe.
    def quote(s):
        return "'" + s.replace("'", "''") + "'"

    command = f"$ErrorActionPreference='Stop'; $p=Start-Process -FilePath {quote(exe)} -ArgumentList {quote(args)} -WorkingDirectory {quote(str(ROOT))} -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
    code, out = run(["powershell.exe", "-NoProfile", "-Command", command], timeout=600)
    if out.strip():
        log(out.strip())
    if code:
        raise RuntimeError(
            "Oracle repair did not complete; check UAC approval and startup.log"
        )
    if not wait_db(15):
        raise RuntimeError("Oracle still unavailable after repair")


# === 7. LUỒNG CHÍNH ===
# run.bat gọi main(), kiểm tra DB rồi mới mở hoặc khởi động web.
def main():
    log("=== ATCSDL startup ===")
    check_config()
    # Nhánh helper được chạy khi người dùng chấp nhận nâng quyền.
    if "--repair-oracle" in sys.argv:
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise RuntimeError("Oracle service repair requires Administrator permission")
        bring_up()
        return
    # Kiểm tra đường kết nối trước; không sửa Oracle nếu đã hoạt động.
    ok, error = probe()
    if not ok:
        log("Oracle not ready: " + error)
        if not re.search(
            r"DPY-600[015]|DPY-4011|ORA-(12514|12541|12528|01034|27101)|connection refused|timed out",
            error,
            re.I,
        ):
            raise RuntimeError(
                "Database configuration, permission or authentication problem; no service restart attempted"
            )
        elevated_repair()
    else:
        log("Oracle connection and audit access OK.")
    # Tái sử dụng web server đang chạy nếu nhận diện đúng ATCSDL.
    if web_status():
        log("ATCSDL server already running. Opening existing website.")
        if "--no-browser" not in sys.argv:
            webbrowser.open(URL)
        return
    if port_in_use():
        raise RuntimeError(
            "Port 8765 occupied by an unidentified service. No process stopped."
        )
    log("Starting ATCSDL server at " + URL)
    # The app retains the original user's privileges. Do not run the launcher as Administrator.
    # Chạy app.py bằng tiến trình riêng, lưu đầu ra vào webserver.log.
    app_log = ROOT / "docs" / "webserver.log"
    with app_log.open("a", encoding="utf-8") as f:
        p = subprocess.Popen(
            [sys.executable, str(ROOT / "app.py")],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    # Chờ HTTP sẵn sàng; dừng nếu tiến trình con thoát.
    for _ in range(35):
        if web_status():
            log("Website ready. " + URL)
            if "--no-browser" not in sys.argv:
                webbrowser.open(URL)
            return
        if p.poll() is not None:
            break
        time.sleep(1)
    raise RuntimeError("Web server did not become ready. See docs/webserver.log")


# === 8. ĐIỂM VÀO VÀ BÁO LỖI ===
if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log("ERROR: " + str(exc))
        sys.exit(1)
