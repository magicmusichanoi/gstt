"""Thông báo xử phạt vi phạm hành chính trên Cổng thông tin UBCKNN (ssc.gov.vn), mục Thanh tra - giám sát."""
import html
import re
from .chung import chu, co_ca_nhan, ngay
from .http import Dung

MA, TEN, HOSTS, LOAI = 'ubcknn', 'Cổng thông tin UBCKNN (ssc.gov.vn)', ('ssc.gov.vn',), 'xu_phat'
GOC = 'https://ssc.gov.vn/webcenter/portal/ubck/pages_r'


def danh_sach(s):
    s = html.unescape(s)
    o = []
    for m in re.finditer(r'<a[^>]+href="[^"]*chitittinttgs\?dDocName=(\w+)"[^>]*>(.*?)</a>.*?class="time">\s*(\d\d/\d\d/\d{4})', s, re.S):
        o.append((m[1], re.sub(r'\s+', ' ', chu(m[2])), ngay(m[3])))
    if not o:
        raise Dung('ssc.gov.vn đổi định dạng: không thấy danh sách tin')
    return list(dict.fromkeys(o))


def chi_tiet(s, tieu_de):
    t = chu(s)
    m = re.search(r'\s+'.join(map(re.escape, tieu_de.split())) + r'\s*\(\d\d/\d\d/\d{4}\)', t)
    i = m.start() if m else -1
    b = re.split(r'\n(?:Số hiệu văn bản|Các tin khác|Tin liên quan|Tin khác|Bản quyền|Trang chủ)', t[i:])[0] if i >= 0 else ''
    if len(b) < len(tieu_de) + 80:
        raise Dung('ssc.gov.vn đổi định dạng: không tách được nội dung tin')
    return b[:12000]


def lay(k, gioi_han, **_):
    for ma, td, ng in danh_sach(k.get(f'{GOC}/m/tintc-skin/thanhtra-gimst'))[:gioi_han]:
        url = f'{GOC}/l/chitittinttgs?dDocName={ma}'
        t = chi_tiet(k.get(url), td)
        q = re.search(r'Quyết định số (\d+/QĐ-\w+)', t)
        yield dict(id='XP-' + ma[-10:], loai=LOAI, tieu_de=td, noi_dung=t, ma='', ngay=ng, url=url, ca_nhan=int(co_ca_nhan(td) or not re.search(r'(?i)công ty|quỹ|ngân hàng|ctcp', td)), meta=dict(so_hieu=q[1] if q else ''))
