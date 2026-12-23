"""Bộ nạp dữ liệu công khai. Chạy ở container riêng có mạng, ghi vào MO_DIR; không thấy cơ sở dữ liệu hay khóa của ứng dụng.
  python -m app.nap --mot-lan [--nguon vbpl,gia] [--gioi-han 10]     nạp một lần
  python -m app.nap --canh                                         chờ yêu cầu từ quản trị; thêm NAP_LICH=19:30 để nạp hằng ngày"""
import argparse
import fcntl
import hashlib
import json
import os
import sqlite3
import sys
import time

SQL = """
CREATE TABLE IF NOT EXISTS ban_ghi(id TEXT PRIMARY KEY, nguon TEXT, loai TEXT, tieu_de TEXT, noi_dung TEXT, ma TEXT, ngay TEXT, url TEXT, ca_nhan INT, meta TEXT, sha TEXT, lay_luc TEXT);
CREATE TABLE IF NOT EXISTS gia(ma TEXT, ngay TEXT, mo REAL, cao REAL, thap REAL, dong REAL, kl INT, gt REAL, url TEXT, sha TEXT, lay_luc TEXT, PRIMARY KEY(ma,ngay));
CREATE TABLE IF NOT EXISTS them(nguon TEXT, id TEXT, luc TEXT, PRIMARY KEY(nguon,id));
CREATE TABLE IF NOT EXISTS da_xem(nguon TEXT, url TEXT, luc TEXT, PRIMARY KEY(nguon,url));
CREATE TABLE IF NOT EXISTS lan_nap(id INTEGER PRIMARY KEY, nguon TEXT, bat_dau TEXT, giay REAL, trang_thai TEXT, moi INT, doi INT, nhu_cu INT, goi INT, byte INT, loi TEXT);
"""
now = lambda: time.strftime('%Y-%m-%d %H:%M:%S')


def ghi(db, ma_nguon, r):
    r = dict(r)
    loai, url = r.pop('loai'), r.pop('url')
    sha = hashlib.sha256(json.dumps(r, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if loai == 'gia':
        cu = db.execute('SELECT sha FROM gia WHERE ma=? AND ngay=?', (r['ma'], r['ngay'])).fetchone()
        v = (r['ma'], r['ngay'], r['mo'], r['cao'], r['thap'], r['dong'], r['kl'], r['gt'], url, sha, now())
        bang = 'gia'
    else:
        cu = db.execute('SELECT sha FROM ban_ghi WHERE id=?', (r['id'],)).fetchone()
        v = (r['id'], ma_nguon, loai, r['tieu_de'], r['noi_dung'], r['ma'], r['ngay'], url, r['ca_nhan'], json.dumps(r['meta'], ensure_ascii=False), sha, now())
        bang = 'ban_ghi'
    if cu and cu[0] == sha:
        return 'nhu_cu'
    db.execute(f'INSERT OR REPLACE INTO {bang} VALUES({",".join("?" * len(v))})', v)
    return 'doi' if cu else 'moi'


def cong_bo(db, d):
    """Xuất bản nguyên khối: ứng dụng luôn đọc một tệp hoàn chỉnh."""
    p = os.path.join(d, 'mo.sqlite')
    if os.path.exists(p + '.tmp'):
        os.remove(p + '.tmp')
    o = sqlite3.connect(p + '.tmp')
    db.backup(o)
    o.close()
    os.chmod(p + '.tmp', 0o644)
    os.replace(p + '.tmp', p)


def nap(d, nguon=None, gioi_han=10, ma=(), transport=None):
    from .sources.tat_ca import NGUON
    from .sources.http import Dung, Khach
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'khoa'), 'w') as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        db = sqlite3.connect(os.path.join(d, 'lam_viec.sqlite'), isolation_level=None)
        db.executescript(SQL)
        db.execute('INSERT OR IGNORE INTO them SELECT nguon, id, lay_luc FROM ban_ghi')     # bản ghi có từ trước khi có bảng này
        kq = []
        for n in nguon or NGUON:
            m, t0, luc = NGUON[n], time.time(), now()
            gh = int(os.environ.get('NAP_GIOI_HAN_' + n.upper()) or gioi_han)     # giới hạn riêng từng nguồn, vd NAP_GIOI_HAN_VBPL=500
            c, hong, k = dict(moi=0, doi=0, nhu_cu=0), False, Khach(m.HOSTS, tran=max(int(os.environ.get('NAP_TRAN', '60')), gh + 20), transport=transport)
            # Đã có gì: để nguồn ưu tiên địa chỉ chưa lấy, rồi luân phiên địa chỉ lâu chưa xem lại
            da_co = {x for x, in db.execute('SELECT id FROM ban_ghi WHERE nguon=?', (n,))}
            da_xem = dict(db.execute('SELECT url, MAX(lay_luc) FROM ban_ghi WHERE nguon=? GROUP BY url', (n,)))
            da_xem.update(db.execute('SELECT url, luc FROM da_xem WHERE nguon=?', (n,)))
            xem = lambda u: db.execute('INSERT OR REPLACE INTO da_xem VALUES(?,?,?)', (n, u, now()))
            db.execute('BEGIN')
            try:
                for r in m.lay(k, gh, ma=ma, da_co=da_co, da_xem=da_xem):
                    kq_ghi = ghi(db, n, r)
                    c[kq_ghi] += 1
                    xem(r['url'])
                    if kq_ghi == 'moi' and 'id' in r:
                        db.execute('INSERT OR IGNORE INTO them VALUES(?,?,?)', (n, r['id'], now()))
                for u, _ in k.bo_qua:
                    xem(u)
                db.execute('COMMIT')
                loi = '; '.join(k.canh_bao)
            except Exception as e:      # một nguồn hỏng không ảnh hưởng nguồn khác; dữ liệu cũ giữ nguyên
                db.execute('ROLLBACK')
                hong, loi, c = True, str(e) if isinstance(e, Dung) else f'Lỗi xử lý: {type(e).__name__}', dict(moi=0, doi=0, nhu_cu=0)
            x = dict(nguon=n, bat_dau=luc, giay=round(time.time() - t0, 1), trang_thai='loi' if hong else 'xong', **c, goi=k.goi, byte=k.byte, loi=loi[:300])
            db.execute('INSERT INTO lan_nap(nguon,bat_dau,giay,trang_thai,moi,doi,nhu_cu,goi,byte,loi) VALUES(:nguon,:bat_dau,:giay,:trang_thai,:moi,:doi,:nhu_cu,:goi,:byte,:loi)', x)
            kq.append(x)
            print(json.dumps(x, ensure_ascii=False), flush=True)
        cong_bo(db, d)
        db.close()
        return kq


def canh(d, yc, **kw):
    lich, tu_dong = os.environ.get('NAP_LICH', ''), [x for x in os.environ.get('NAP_LICH_NGUON', 'vbpl,ubcknn,hnx').split(',') if x]
    f = os.path.join(yc, 'yeu_cau')
    xong, ngay = os.path.getmtime(f) if os.path.exists(f) else 0, ''
    print('Bộ nạp đang chờ; lịch hằng ngày: ' + (lich or 'tắt'), flush=True)
    while True:
        t = os.path.getmtime(f) if os.path.exists(f) else 0
        if t > xong:
            xong = t
            nap(d, **kw)
        elif lich and time.strftime('%H:%M') == lich and ngay != time.strftime('%F'):
            ngay = time.strftime('%F')
            nap(d, **dict(kw, nguon=tu_dong))
        time.sleep(15)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--mot-lan', action='store_true')
    p.add_argument('--canh', action='store_true')
    p.add_argument('--nguon', default=os.environ.get('NAP_NGUON', ''))
    p.add_argument('--gioi-han', type=int, default=int(os.environ.get('NAP_GIOI_HAN', '10')))
    a = p.parse_args()
    kw = dict(nguon=[x for x in a.nguon.split(',') if x] or None, gioi_han=a.gioi_han, ma=[x for x in os.environ.get('MO_MA', 'FPT,VNM,HPG').split(',') if x])
    if a.canh:
        canh(os.environ['MO_DIR'], os.environ.get('YEU_CAU_DIR', '/yeucau'), **kw)
    else:
        r = nap(os.environ['MO_DIR'], **kw)
        sys.exit('Một lượt nạp khác đang chạy' if r is None else 0)
