"""Văn bản pháp luật: Cơ sở dữ liệu quốc gia về pháp luật (vbpl.vn). Lấy địa chỉ từ sitemap, tránh /api/ và /Pages/."""
import json
import re
from .chung import chu
from .http import Dung, LoiTrang

MA, TEN, HOSTS, LOAI = 'vbpl', 'CSDL quốc gia về pháp luật (vbpl.vn)', ('vbpl.vn',), 'van_ban'
UU_TIEN = ['luat-chung-khoan-so-54-2019-qh14', 'luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-chung-khoan-so-26-2026-qh16', '-155-2020-nd-cp', 'nghi-dinh-so-156-2020-nd-cp', 'nghi-dinh-so-128-2021-nd-cp', 'nghi-dinh-so-306-2025-nd-cp',
           'thong-tu-so-96-2020-tt-btc', 'thong-tu-so-138-2025-tt-btc', 'thong-tu-so-95-2020-tt-btc', 'thong-tu-so-120-2020-tt-btc', 'van-ban-hop-nhat-so-102-vbhn-vpqh-2026']


def doc_trang(s):
    """Trả (siêu dữ liệu, toàn văn). Nguồn đổi định dạng thì báo lỗi thay vì ghi dữ liệu hỏng."""
    j = ''.join(json.loads(m)[1] for m in re.findall(r'self\.__next_f\.push\((\[1,.*?\])\)</script>', s, re.S))
    i = j.find('"initialDoc":')
    if i < 0:
        raise Dung('vbpl.vn đổi định dạng: không thấy initialDoc')
    d, _ = json.JSONDecoder().raw_decode(j[i + 13:])
    ref = str((d.get('documentContent') or {}).get('content') or '')
    t = ref
    if re.fullmatch(r'\$[0-9a-f]+', ref):
        # Khối văn bản Next.js: "<mã>:T<độ dài byte hex>,<nội dung>"
        m = re.search(rf'(?<![0-9a-f]){ref[1:]}:T([0-9a-f]+),', j)
        if not m:
            raise Dung('vbpl.vn đổi định dạng: không thấy khối nội dung')
        t = j[m.end():].encode()[:int(m[1], 16)].decode('utf-8', 'ignore')
    t = chu(t)
    if not d.get('docNum') or len(t) < 300:
        raise Dung('vbpl.vn đổi định dạng: thiếu số hiệu hoặc toàn văn')
    return d, t


def ban_ghi(s, url):
    d, t = doc_trang(s)
    f = lambda k: (d.get(k) or '')[:10]
    tt = d.get('effStatus') or {'name': 'Nguồn không ghi tình trạng'}      # thường gặp ở văn bản hợp nhất
    # effTo của văn bản "hết hiệu lực một phần" không có nghĩa cả văn bản hết hiệu lực vào ngày đó
    mot_phan = 'một phần' in tt['name'].lower()
    return dict(id='VB-' + str(d['id'])[:36], loai=LOAI, tieu_de=d['title'].strip(), noi_dung=t, ma='', ngay=f('issueDate'), url=url, ca_nhan=0,
                meta=dict(so_hieu=d['docNum'], loai_vb=(d.get('docType') or {}).get('name'), co_quan=d.get('agencyName'), hieu_luc_tu=f('effFrom'), hieu_luc_den='' if mot_phan else f('effTo'),
                          ngay_nguon_ghi=f('effTo') if mot_phan else '', tinh_trang=tt['name'], nguon_cap_nhat=f('updatedDate')))


def chon(u, gioi_han, da_xem=None):
    """Văn bản chứng khoán trong sitemap: chưa có lên trước (theo thứ tự ưu tiên), rồi văn bản xem lâu nhất."""
    da_xem = da_xem or {}
    ck = [x for x in u if 'chung-khoan' in x]
    ut = []
    for p in UU_TIEN:
        ut += [x for x in ck + u if p in x and 'sua-doi' not in x.split(p)[0] and 'hop-nhat' not in x.split(p)[0]][:1]
    ds = list(dict.fromkeys(ut + ck))
    return ([x for x in ds if x not in da_xem] + sorted((x for x in ds if x in da_xem), key=lambda x: da_xem[x]))[:gioi_han]


def lay(k, gioi_han, da_xem=None, **_):
    u = []
    for i in (1, 2):
        u += re.findall(r'<loc>(https://vbpl\.vn/van-ban/chi-tiet/[^<]+)', k.get(f'https://vbpl.vn/sitemap/{i}.xml'))
    if not u:
        raise Dung('Sitemap vbpl.vn rỗng')
    ds, tot = chon(u, gioi_han, da_xem), 0
    for x in ds:
        # Trang lỗi hay khác dạng (văn bản không có toàn văn...) thì bỏ qua để không chặn các lượt sau;
        # trần lời gọi, mất kết nối vẫn dừng cả nguồn.
        try:
            r = ban_ghi(k.get(x), x)
        except LoiTrang as e:
            k.bo_qua.append((x, str(e)))
            continue
        except Dung as e:
            if 'đổi định dạng' not in str(e):
                raise
            k.bo_qua.append((x, str(e)))
            continue
        tot += 1
        yield r
    if ds and not tot:
        raise Dung('Không đọc được văn bản nào: ' + k.bo_qua[0][1])
    if k.bo_qua:
        k.canh_bao.append(f'Bỏ qua {len(k.bo_qua)} văn bản: ' + k.bo_qua[0][1])
