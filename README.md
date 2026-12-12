# ATCSDL — Oracle Security Monitor

Local educational project for Oracle FREEPDB1. Run on Windows. No external web server or cloud dependency.

## Start

Double-click run.bat. The launcher checks the actual Oracle connection, FREEPDB1 and audit access, reuses an existing ATCSDL web server or starts a new one, then opens http://127.0.0.1:8765. If Oracle is unavailable, approve the Windows UAC dialog to allow the scoped Oracle repair helper. A mounted/open Oracle instance is never automatically restarted. Startup diagnostics are in docs/startup.log; web server output is in docs/webserver.log. Read login.txt locally for the administrator login. Do not publish login.txt or .local.json.

Oracle and listener must be running. The environment, Oracle users, table and policy have already been initialized on this machine. Do not rerun sql/001_create_users.sql or provision.py against the existing database. On a fresh lab, create the three users using 001_create_users.sql as SYSTEM@FREEPDB1, then run setup.bat as an Oracle OS administrator. Provisioning is one-time and is not transactional; inspect any failure before repeating.

## Demonstrate

Open Activity monitoring or Security alerts. Run demo.bat to generate real Oracle audit events from the three existing lab users. It uses the passwords in the original SQL script locally. Demo requires all three accounts OPEN, SELECT with grant option and UPDATE for USER01, and no SELECT grant to USER02. A temporary table is created and removed within ADMIN; student rows are unchanged. Three intentionally invalid USER02 login attempts are generated. Collector polls every 10 seconds; refresh the page or click Sync now.

The UI allows account lock/unlock and revocation of SELECT, INSERT, UPDATE or DELETE on ADMIN.ATC_STUDENTS for USER01/USER02. It requires explicit confirmation. Existing sessions are not killed by ACCOUNT LOCK. ADMIN and non-lab accounts cannot be modified through the application. To restore a revoked grant, use ADMIN in SQL Developer and grant the relevant object privilege.

## Components

- sql/001_create_users.sql: existing original script; unchanged.
- sql/002_monitor_setup.sql: sample table, local Unified Audit policy, scoped response procedures.
- collector/oracle_db.py: Oracle Thin driver, metadata, privileges and audit collector.
- detection.py: five heuristic rules.
- store.py: SQLite normalized events, enabled rules, alerts and incident history.
- app.py: Flask routes and background collector, local Waitress server.
- templates/, static/: Bootstrap and Chart.js stored locally, custom dashboard.
- tests/test_rules.py: five unit tests. Run .venv\Scripts\python.exe -m unittest discover -s tests -v.
- tests/response_smoke.py: live response smoke test; it locks/unlocks USER02 and revokes UPDATE from USER01. Only run on the lab, and restore UPDATE afterward with ADMIN (GRANT UPDATE ON ADMIN.ATC_STUDENTS TO USER01).
- demo.py: actual audit demonstration.
- monitor.sqlite3: persistent activity, alerts and response history.

## Scope and limitations

Oracle audit policy applies only to ADMIN, USER01 and USER02. Collector imports the latest seven days of Oracle activity and retains collected data in SQLite. Times are UTC for audit events. The collector deduplicates records and recomputes detection against stored events. Rule thresholds are demonstration defaults, not evidence of malicious intent. R02 includes Oracle audit return code 2004 as verified in this lab. R03 flags DROP/TRUNCATE even if legitimate. R04 flags a GRANT by a normal user; R05 flags a burst of suspicious events. Disabling rules stops new matching alerts but retains historical alerts. Re-enabling rules may match historical events.

ATC_MONITOR is a dedicated application database user with audit and metadata read access, plus execute on two narrowly constrained procedures. ATC_GUARD is a no-authentication schema with ALTER USER used only through its allowlisted lock procedure. Neither is a DBA account. The app is bound to loopback only. Local credential files are sensitive; this is a teaching application, not production security infrastructure.

The app supports CSV reports and administrator-confirmed response. It does not automatically block attacks, terminate existing sessions, monitor all Oracle users, or provide production-grade audit retention/authorization. Avoid sharing real credentials or audit SQL containing sensitive data.


## GitHub source checkout

The real local Oracle lab credentials are not versioned. On a fresh checkout, copy sql/001_create_users.example.sql to sql/001_create_users.sql and replace all three password placeholders with unique local passwords before running the setup SQL. The demo and integration tests read the local SQL file. Do not run the template directly, or rerun setup against an existing database without checking its state. .local.json, login.txt, SQLite, audit evidence and report drafts are intentionally local. Follow the original setup instructions after preparing the local SQL file.
