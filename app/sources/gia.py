"""Giá, khối lượng theo ngày của HOSE, qua API mà trang hsx.vn gọi công khai.
HOSE chưa công bố nội dung điều khoản sử dụng (trang chỉ có tiêu đề, kiểm tra 23/12/2026): chỉ nạp mẫu nhỏ, không đặt lịch, không phát lại ra ngoài."""
import datetime as dt
import json
import re
from .http import Dung

MA, TEN, HOSTS, LOAI = 'gia', 'Giá theo ngày HOSE (hsx.vn)', ('api.hsx.vn',), 'gia'
SO_TRANG = 4


def doc(s, ma):
    try:
        o = []
        for x in json.loads(s)['data']['list']:
            if x['symbol'].strip() != ma:
                raise ValueError
            r = dict(ma=ma, ngay=dt.datetime.fromtimestamp(x['reportDate'], dt.timezone.utc).strftime('%Y-%m-%d'), mo=x['openPrice'] / 1000, cao=x['highPrice'] / 1000, thap=x['lowPrice'] / 1000,
                     dong=x['closePrice'] / 1000, kl=int(x['mainVolume']), gt=x['mainValue'] / 1e9)
            if r['kl'] and not 0 < r['thap'] <= min(r['mo'], r['dong']) <= max(r['mo'], r['dong']) <= r['cao']:
                raise ValueError
            o.append(r)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Dung('API giá của HOSE đổi định dạng hoặc số liệu không hợp lệ')
    if not o:
        raise Dung(f'HOSE không trả dữ liệu cho mã {ma}')
    return o


def lay(k, gioi_han, ma=(), **_):
    h = dt.date.today()
    for m in list(ma)[:gioi_han]:
        if not re.fullmatch(r'[A-Z][A-Z0-9]{2}', m):
            raise Dung('Mã chứng khoán không hợp lệ')
        for trang in range(1, SO_TRANG + 1):        # máy chủ luôn trả 20 phiên mỗi trang
            u = f'https://api.hsx.vn/mk/api/v1/market/securities/tradingresult/{m}?startDate={h - dt.timedelta(days=150)}&endDate={h}&pageIndex={trang}&pageSize=20'
            ds = doc(k.get(u), m)
            for r in ds:
                yield dict(r, loai=LOAI, url=u)
            if len(ds) < 20:
                break
