"""Đọc dữ liệu công khai do bộ nạp xuất bản. Tách hẳn khỏi dữ liệu mô phỏng: chỉ mục, API và màn hình riêng."""
import json
import os
import re
import sqlite3
import threading
import numpy as np
from . import text as T
from .sources.chung import che_ten

NHAN = {'vbpl': 'CSDL quốc gia về pháp luật (vbpl.vn)', 'ubcknn': 'Cổng thông tin UBCKNN (ssc.gov.vn)', 'hnx': 'RSS công bố thông tin HNX (hnx.vn)', 'hose_tin': 'Tin công bố HOSE (hsx.vn)', 'gia': 'Giá theo ngày HOSE (hsx.vn)'}


class Mo:
    def __init__(self, d, embed):
        self.p = os.path.join(d, 'mo.sqlite') if d else ''
        self.lock, self.mt, self.ix, self.r, self.gia, self.runs = threading.Lock(), None, T.Index(embed), {}, {}, []
        self.san = False

    def tai(self, log=None):
        """Nạp lại khi bộ nạp vừa xuất bản tệp mới. Tệp hỏng thì giữ dữ liệu đang có."""
        try:
            mt = os.stat(self.p).st_mtime_ns
        except OSError:
            return
        if mt == self.mt:
            return
        with self.lock:
            if mt == self.mt:
                return
            try:
                db = sqlite3.connect(f'file:{self.p}?mode=ro&immutable=1', uri=True)
                db.row_factory = sqlite3.Row
                r = {x['id']: dict(x, meta=json.loads(x['meta'])) for x in db.execute('SELECT * FROM ban_ghi')}
                g = {}
                for x in db.execute('SELECT * FROM gia ORDER BY ma,ngay'):
                    g.setdefault(x['ma'], []).append(dict(x))
                runs = [dict(x) for x in db.execute('SELECT * FROM lan_nap ORDER BY id DESC LIMIT 200')]
                try:        # bảng có từ 23/12/2026; tệp cũ hơn thì để trống
                    for x in db.execute('SELECT id, luc FROM them'):
                        if x['id'] in r:
                            r[x['id']]['them_luc'] = x['luc']
                except sqlite3.Error:
                    pass
                db.close()
            except (sqlite3.Error, ValueError):
                self.mt = mt
                return
            docs = [d for x in r.values() for d in doan(x)]
            if docs:
                self.ix.build(docs)
            self.r, self.gia, self.runs, self.mt, self.san = r, g, runs, mt, bool(docs)
        if log:
            log(runs)

    def hien(self, x, day_du=False):
        """Bản ghi để hiển thị. Tên cá nhân luôn được che."""
        o = dict(id=x['id'], loai=x['loai'], nguon=NHAN.get(x['nguon'], x['nguon']), tieu_de=che(x, x['tieu_de']), ma=x['ma'], ngay=x['ngay'], ca_nhan=bool(x['ca_nhan']), url=None if x['ca_nhan'] else x['url'], lay_luc=x['lay_luc'], them_luc=x.get('them_luc', ''), sha=x['sha'], **x['meta'])
        return dict(o, noi_dung=che(x, x['noi_dung'])) if day_du else o


def che(x, t):
    return t if x['loai'] == 'van_ban' else che_ten(t)


def doan(x):
    """Văn bản pháp luật chia theo Điều để trích đúng chỗ; loại khác giữ nguyên."""
    m = x['meta']
    b = dict(kind=x['loai'], ticker=x['ma'], day=x['ngay'], url=None if x['ca_nhan'] else x['url'], eff_from=m.get('hieu_luc_tu', ''), eff_to=m.get('hieu_luc_den', ''), tinh_trang=m.get('tinh_trang', ''))
    if x['loai'] != 'van_ban':
        return [dict(b, id=x['id'], title=che(x, x['tieu_de']), text=che(x, x['noi_dung'])[:4000] or che(x, x['tieu_de']))]
    ph = re.split(r'(?m)^(?=[“"]?Điều \d+[a-z]?\. )', x['noi_dung'])
    o, dem = [], {}
    for p in ph:
        q = re.match(r'[“"]?(Điều \d+[a-z]?)\. ?([^\n]*)', p)
        if len(p.strip()) < 40:
            continue
        n = q[1] if q else 'Phần mở đầu'
        dem[n] = dem.get(n, 0) + 1
        o.append(dict(b, id=f'{m.get("loai_vb") or ""} {m["so_hieu"]}, {n}'.strip() + (f' ({dem[n]})' if dem[n] > 1 else ''), title=f'{x["tieu_de"]} – {n}' + (f'. {q[2][:160]}' if q else ''), text=p.strip()[:6000]))
    return o


def bien_dong(ds, n=60, z0=4.0, v0=3.0):
    """Phiên có biến động giá hoặc khối lượng khác thường so với chính mã đó. Không phải dấu hiệu vi phạm."""
    o = []
    c, v = np.array([x['dong'] for x in ds], float), np.array([x['kl'] for x in ds], float)
    for i in range(21, len(ds)):
        if c[i - 1] <= 0:
            continue
        r = np.diff(c[max(0, i - n):i]) / c[max(0, i - n):i - 1]
        s = max(1.4826 * np.median(abs(r - np.median(r))), .004)
        x, tl = c[i] / c[i - 1] - 1, v[i] / max(np.median(v[i - 20:i]), 1)
        ly = []
        if abs(x - np.median(r)) / s >= z0:
            ly.append(f'Giá đổi {100 * x:+.1f}% so với phiên trước, gấp {abs(x - np.median(r)) / s:.1f} lần mức dao động thường thấy'.replace('.', ','))
        if tl >= v0:
            ly.append(f'Khối lượng gấp {tl:.1f} lần trung vị 20 phiên trước'.replace('.', ','))
        if ly:
            o.append(dict(ngay=ds[i]['ngay'], ly_do=ly))
    return o[::-1]
