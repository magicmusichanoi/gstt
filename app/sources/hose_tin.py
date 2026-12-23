"""Tin công bố trên trang HOSE (hsx.vn), qua API mà chính trang này gọi công khai. Chỉ lấy tiêu đề, tóm tắt, thời điểm."""
import datetime as dt
import json
import re
from .chung import chu, co_ca_nhan
from .http import Dung

MA, TEN, HOSTS, LOAI = 'hose_tin', 'Tin công bố HOSE (hsx.vn)', ('api.hsx.vn',), 'cong_bo'


def doc(s):
    try:
        ls = json.loads(s)['data']['list']
        for x in ls:       # API ghi giờ Việt Nam dưới dạng epoch UTC, nên đọc thẳng theo UTC
            t, td = dt.datetime.fromtimestamp(x['postedDate'], dt.timezone.utc), re.sub(r'\s+', ' ', x['title']).strip()
            m = re.match(r'([A-Z][A-Z0-9]{2,7}):', td)
            tt = chu(x.get('summary') or '')[:1500]
            yield dict(id=f'HOSE-{int(x["id"])}', loai=LOAI, tieu_de=td, noi_dung=tt, ma=m[1] if m and m[1] != 'HOSE' else '', ngay=t.strftime('%Y-%m-%d'), url=f'https://www.hsx.vn/tin-tuc/{int(x["id"])}',
                       ca_nhan=int(co_ca_nhan(td + '\n' + tt)), meta=dict(gio=t.strftime('%H:%M'), kenh='HOSE'))
    except (KeyError, TypeError, ValueError):
        raise Dung('API tin của HOSE đổi định dạng')


def lay(k, gioi_han, **_):
    h = dt.date.today()
    yield from doc(k.get(f'https://api.hsx.vn/n/api/v1/1/news/newstype/-1/1?pageIndex=1&pageSize={min(50, gioi_han * 5)}&startDate={h - dt.timedelta(days=7)}&endDate={h}'))
