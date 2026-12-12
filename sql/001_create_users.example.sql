-- TEMPLATE ONLY: copy to 001_create_users.sql and set unique local passwords before execution.

-- ==========================================
-- File: 001_create_users.sql
-- Execute as: SYSTEM@FREEPDB1
-- ==========================================

-- Dung script khi Oracle bao loi, tra ma loi cho SQL*Plus.
WHENEVER SQLERROR EXIT SQL.SQLCODE;

-- 1. Verify current connection
-- Xac minh dang dung SYSTEM trong FREEPDB1 truoc khi tao user.
BEGIN
    IF SYS_CONTEXT('USERENV', 'SESSION_USER') <> 'SYSTEM'
       OR SYS_CONTEXT('USERENV', 'CON_NAME') <> 'FREEPDB1'
    THEN
        RAISE_APPLICATION_ERROR(
            -20001, 'Required SYSTEM@FREEPDB1'
        );
    END IF;
END;
/

-- 2. Create users
-- ADMIN so huu bang mau; QUOTA cap khong gian luu tru.
CREATE USER ADMIN
IDENTIFIED BY "REPLACE_ADMIN_PASSWORD"
DEFAULT TABLESPACE USERS
QUOTA 50M ON USERS;

-- Hai tai khoan thu nghiem, chua cap quyen doi tuong tai buoc nay.
CREATE USER USER01
IDENTIFIED BY "REPLACE_USER01_PASSWORD"
DEFAULT TABLESPACE USERS;

CREATE USER USER02
IDENTIFIED BY "REPLACE_USER02_PASSWORD"
DEFAULT TABLESPACE USERS;

-- 3. Grant privileges
-- CREATE SESSION cho phep dang nhap; CREATE TABLE cho phep ADMIN tao bang.
GRANT CREATE SESSION, CREATE TABLE TO ADMIN;
GRANT CREATE SESSION TO USER01;
GRANT CREATE SESSION TO USER02;

-- 4. Verify users
-- Doc trang thai tai khoan vua tao tu tu dien du lieu Oracle.
SELECT USERNAME, ACCOUNT_STATUS
FROM DBA_USERS
WHERE USERNAME IN ('ADMIN', 'USER01', 'USER02')
ORDER BY USERNAME;

-- 5. Verify privileges
-- Doi chieu cac quyen he thong vua cap.
SELECT GRANTEE, PRIVILEGE
FROM DBA_SYS_PRIVS
WHERE GRANTEE IN ('ADMIN', 'USER01', 'USER02')
ORDER BY GRANTEE, PRIVILEGE;
