-- === 1. CAU HINH SQL*PLUS VA CHON PDB ===
whenever sqlerror exit sql.sqlcode
set define off
set echo off
set feedback on
-- Chuyen phien SYSDBA sang FREEPDB1 va xac minh dung container.
alter session set container=FREEPDB1;
begin
 if sys_context('USERENV','CON_NAME') <> 'FREEPDB1' then raise_application_error(-20001,'Wrong container'); end if;
end;
/
-- === 2. TAI KHOAN DICH VU ===
-- Mat khau placeholder duoc provision.py thay truoc khi gui SQL.
create user ATC_MONITOR identified by "__MONITOR_PASSWORD__" default tablespace users;
-- Cap quyen dang nhap va doc audit.
grant create session, audit_viewer to ATC_MONITOR;
-- Cap quyen doc cac view metadata phuc vu Database Management.
grant select on sys.dba_users to ATC_MONITOR;
grant select on sys.dba_sys_privs to ATC_MONITOR;
grant select on sys.dba_tab_privs to ATC_MONITOR;
grant select on sys.dba_role_privs to ATC_MONITOR;
grant select on sys.v_$database to ATC_MONITOR;
-- === 3. SCHEMA VA THU TUC XU LY ===
-- NO AUTHENTICATION: schema khong dung de dang nhap bang mat khau.
create user ATC_GUARD no authentication;
grant alter user to ATC_GUARD;
-- Thu tuc chay voi quyen schema dinh nghia, kiem tra tham so trong Oracle.
create or replace procedure ATC_GUARD.lock_lab(p_user varchar2, p_lock number) authid definer as
begin
 if p_user is null or p_user not in ('USER01','USER02') or p_lock is null or p_lock not in (0,1) then
   raise_application_error(-20002,'Only lab users allowed');
 end if;
 execute immediate 'ALTER USER ' || p_user || case when p_lock=1 then ' ACCOUNT LOCK' else ' ACCOUNT UNLOCK' end;
end;
/
show errors procedure ATC_GUARD.lock_lab
-- ATC_MONITOR duoc goi thu tuc da gioi han.
grant execute on ATC_GUARD.lock_lab to ATC_MONITOR;
-- === 4. BANG MAU VA QUYEN THU NGHIEM ===
create table ADMIN.ATC_STUDENTS(id number primary key, full_name varchar2(100), score number(4,2));
-- Them du lieu mau, sau do commit.
insert into ADMIN.ATC_STUDENTS values(1,'Nguyen Van A',8.5);
insert into ADMIN.ATC_STUDENTS values(2,'Tran Thi B',7.0);
insert into ADMIN.ATC_STUDENTS values(3,'Le Van C',9.0);
commit;
-- USER01 duoc doc va cap tiep quyen SELECT; UPDATE dung de kiem thu phan quyen.
grant select on ADMIN.ATC_STUDENTS to USER01 with grant option;
grant update on ADMIN.ATC_STUDENTS to USER01;
-- Thu tuc thu hoi quyen doi tuong tren bang mau, gioi han tham so.
create or replace procedure ADMIN.atc_revoke(p_user varchar2, p_priv varchar2) authid definer as
begin
 if p_user is null or p_user not in ('USER01','USER02') or p_priv is null or p_priv not in ('SELECT','INSERT','UPDATE','DELETE') then
   raise_application_error(-20003,'Only lab object privileges allowed');
 end if;
 execute immediate 'REVOKE ' || p_priv || ' ON ADMIN.ATC_STUDENTS FROM ' || p_user;
end;
/
show errors procedure ADMIN.atc_revoke
-- Cap quyen goi thu tuc cho tai khoan dich vu.
grant execute on ADMIN.atc_revoke to ATC_MONITOR;
-- === 5. CHINH SACH KIEM TOAN ===
-- Dinh nghia nhom hanh dong duoc ghi nhat ky.
create audit policy ATC_LAB_POLICY actions select, insert, update, delete, drop table, truncate table, grant, revoke;
-- Bat chinh sach cho ba tai khoan thu nghiem.
audit policy ATC_LAB_POLICY by ADMIN, USER01, USER02;
-- === 6. KIEM TRA TRANG THAI THU TUC ===
select owner,object_name,status from dba_objects where (owner='ATC_GUARD' and object_name='LOCK_LAB') or (owner='ADMIN' and object_name='ATC_REVOKE');
exit
