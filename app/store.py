"""Lưu trữ, đăng nhập, phân quyền, nhật ký kiểm toán chỉ-thêm có khóa HMAC và điểm neo ngoài cơ sở dữ liệu."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import pyotp

ROLES = {'CV': 'Chuyên viên giám sát', 'TP': 'Trưởng phòng', 'KT': 'Kiểm toán', 'QT': 'Quản trị hệ thống', 'TD': 'Trình diễn (chỉ xem)'}
SQL = """
CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, role TEXT, pw TEXT, totp TEXT, fails INT DEFAULT 0, locked REAL DEFAULT 0, active INT DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions(h TEXT PRIMARY KEY, name TEXT, created REAL, seen REAL);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts TEXT, who TEXT, action TEXT, target TEXT, detail TEXT, ok INT, mac TEXT);
CREATE TRIGGER IF NOT EXISTS audit_nu BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'nhật ký chỉ được thêm'); END;
CREATE TRIGGER IF NOT EXISTS audit_nd BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'nhật ký chỉ được thêm'); END;
CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, title TEXT, ticker TEXT, priority TEXT, status TEXT, owner TEXT, created_by TEXT, created REAL, due REAL, alerts TEXT, pending TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, case_id INT, ts REAL, who TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS feedback(alert TEXT PRIMARY KEY, kind TEXT, good INT, who TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS params(id INTEGER PRIMARY KEY, ts REAL, by TEXT, approved_by TEXT, status TEXT, reason TEXT, values_json TEXT);
CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, kind TEXT, title TEXT, text TEXT, ticker TEXT, eff_from TEXT, eff_to TEXT, by TEXT, ts REAL, sha TEXT);
CREATE TABLE IF NOT EXISTS watch(id INTEGER PRIMARY KEY, who TEXT, name TEXT, query TEXT, ticker TEXT, seen TEXT);
"""


def hash_pw(p, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ':' + hashlib.scrypt(p.encode(), salt=salt, n=2**14, r=8, p=1).hex()


class Store:
    def __init__(self, d):
        os.makedirs(d, exist_ok=True)
        self.dir, self.lock = d, threading.RLock()
        self.db = sqlite3.connect(os.path.join(d, 'gstt.sqlite'), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('PRAGMA journal_mode=WAL;' + SQL)
        self.key = self._key()
        self.anchor = os.path.join(d, 'neo_nhat_ky.txt')
        if not self.q('SELECT 1 FROM users'):
            self._bootstrap()

    def _key(self):
        if os.environ.get('AUDIT_KEY'):
            return os.environ['AUDIT_KEY'].encode()
        p = os.path.join(self.dir, 'khoa_nhat_ky')
        if not os.path.exists(p):
            with open(os.open(p, os.O_CREAT | os.O_WRONLY, 0o600), 'w') as f:
                f.write(secrets.token_hex(32))
        return open(p).read().encode()

    def _bootstrap(self):
        p = os.path.join(self.dir, 'mat_khau_ban_dau.txt')
        with open(os.open(p, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), 'w') as f:
            for n, r in (('chuyenvien', 'CV'), ('truongphong', 'TP'), ('kiemtoan', 'KT'), ('quantri', 'QT')):
                pw = secrets.token_urlsafe(12)
                self.x('INSERT INTO users(name,role,pw) VALUES(?,?,?)', n, r, hash_pw(pw))
                f.write(f'{n}\t{ROLES[r]}\t{pw}\n')

    def q(self, s, *a):
        with self.lock:
            return [dict(r) for r in self.db.execute(s, a).fetchall()]

    def x(self, s, *a):
        with self.lock, self.db:
            return self.db.execute(s, a).lastrowid

    # --- Nhật ký ---
    def mac(self, prev, r):
        return hmac.new(self.key, json.dumps([prev, r['id'], r['ts'], r['who'], r['action'], r['target'], r['detail'], r['ok']], ensure_ascii=False).encode(), 'sha256').hexdigest()

    def log(self, who, action, target='', detail='', ok=True):
        with self.lock, self.db:
            last = self.db.execute('SELECT id,mac FROM audit ORDER BY id DESC LIMIT 1').fetchone()
            r = dict(id=(last['id'] if last else 0) + 1, ts=time.strftime('%Y-%m-%d %H:%M:%S'), who=who, action=action, target=str(target), detail=detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False), ok=int(ok))
            m = self.mac(last['mac'] if last else '', r)
            self.db.execute('INSERT INTO audit VALUES(?,?,?,?,?,?,?,?)', (*r.values(), m))
            with open(self.anchor, 'a') as f:
                f.write(f'{r["id"]} {m}\n')

    def verify(self):
        prev, anc = '', {}
        if os.path.exists(self.anchor):
            anc = dict(l.split() for l in open(self.anchor) if len(l.split()) == 2)
        rows = self.q('SELECT * FROM audit ORDER BY id')
        for n, r in enumerate(rows, 1):
            if r['id'] != n or not hmac.compare_digest(self.mac(prev, r), r['mac']):
                return dict(ok=False, count=len(rows), error=f'Bản ghi {n} bị sửa, chèn hoặc mất')
            if anc.get(str(n)) != r['mac']:
                return dict(ok=False, count=len(rows), error=f'Bản ghi {n} không khớp điểm neo')
            prev = r['mac']
        if len(anc) != len(rows):
            return dict(ok=False, count=len(rows), error='Nhật ký bị cắt bớt so với điểm neo')
        return dict(ok=True, count=len(rows), error=None)

    # --- Đăng nhập ---
    def login(self, name, pw, code=''):
        u = (self.q('SELECT * FROM users WHERE name=? AND active=1', name) or [None])[0]
        ref = u['pw'] if u else hash_pw('x', b'0' * 16)
        good = hmac.compare_digest(hash_pw(pw, bytes.fromhex(ref.split(':')[0])), ref) and bool(u)
        if u and u['role'] != 'TD' and u['locked'] > time.time():
            return None, 'Tài khoản đang tạm khóa 15 phút do nhập sai nhiều lần'
        if good and u['totp'] and not pyotp.TOTP(u['totp']).verify(code, valid_window=1):
            good = False
            if not code:
                return None, 'Cần mã xác thực hai lớp'
        if not good:
            if u and u['role'] != 'TD':      # mật khẩu trình diễn công khai: không khóa, để không ai khóa được người xem khác
                n = u['fails'] + 1
                self.x('UPDATE users SET fails=?, locked=? WHERE name=?', 0 if n >= 5 else n, time.time() + 900 if n >= 5 else 0, name)
            return None, 'Sai tên đăng nhập, mật khẩu hoặc mã xác thực'
        t = secrets.token_urlsafe(32)
        self.x('UPDATE users SET fails=0 WHERE name=?', name)
        self.x('INSERT INTO sessions VALUES(?,?,?,?)', hashlib.sha256(t.encode()).hexdigest(), name, time.time(), time.time())
        return t, None

    def who(self, token):
        if not token:
            return None
        h, now = hashlib.sha256(token.encode()).hexdigest(), time.time()
        r = self.q('SELECT s.*,u.role,u.totp,u.active FROM sessions s JOIN users u USING(name) WHERE h=?', h)
        if not r or not r[0]['active'] or now - r[0]['created'] > 36000 or now - r[0]['seen'] > 3600:
            return None
        if now - r[0]['seen'] > 30:
            self.x('UPDATE sessions SET seen=? WHERE h=?', now, h)
        return dict(name=r[0]['name'], role=r[0]['role'], mfa=bool(r[0]['totp']), h=h)
