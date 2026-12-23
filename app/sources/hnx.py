"""Tin công bố thông tin từ kênh RSS chính thức của HNX. Chỉ lấy tiêu đề, thời điểm và đường dẫn."""
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from .chung import co_ca_nhan
from .http import Dung

MA, TEN, HOSTS, LOAI = 'hnx', 'RSS công bố thông tin HNX (hnx.vn)', ('www.hnx.vn',), 'cong_bo'
KENH = {'Sở': '1/vi_vn/thong-tin-cong-bo-tu-so.rss', 'Tổ chức phát hành': '3/vi_vn/thong-tin-cong-bo-tu-to-chuc-phat-hanh.rss'}


def doc_rss(s, kenh):
    if '<!DOCTYPE' in s[:400].upper():
        raise Dung('RSS của HNX có khai báo DTD, từ chối đọc')
    try:
        items = ET.fromstring(s.strip()).findall('./channel/item')
    except ET.ParseError:
        raise Dung('RSS của HNX sai định dạng')
    if not items:
        raise Dung('RSS của HNX rỗng')
    for x in items:
        g, td = (x.findtext('guid') or '').strip(), re.sub(r'\s+', ' ', x.findtext('title') or '').strip()
        if not g.isdigit() or not td:
            raise Dung('RSS của HNX đổi định dạng')
        t = parsedate_to_datetime(x.findtext('pubDate'))
        m = re.search(r'\(([A-Z][A-Z0-9]{2})\)', td)
        yield dict(id='HNX-' + g, loai=LOAI, tieu_de=td, noi_dung='', ma=m[1] if m else '', ngay=t.strftime('%Y-%m-%d'), url=f'https://www.hnx.vn/tin-cung-cap-rss-vi_vn-{g}-1.html',
                   ca_nhan=int(co_ca_nhan(td)), meta=dict(gio=t.strftime('%H:%M'), kenh=kenh))


def lay(k, gioi_han, da_co=(), **_):
    """Lấy cả kênh: mỗi kênh một lời gọi, kênh tổ chức phát hành giữ khoảng 2 ngày (100 tin, 23/12/2026)."""
    for ten, p in KENH.items():
        ds = list(doc_rss(k.get('https://www.hnx.vn/' + p), ten))
        if da_co and not any(x['id'] in da_co for x in ds):
            k.canh_bao.append(f'Kênh {ten}: không tin nào trùng lượt trước, có thể sót tin trước {ds[-1]["ngay"]}')
        yield from ds
