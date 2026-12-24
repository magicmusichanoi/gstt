"""Văn bản pháp luật: Cơ sở dữ liệu quốc gia về pháp luật (vbpl.vn). Lấy địa chỉ từ sitemap, tránh /api/ và /Pages/."""
import json
import os
import re
import time
from .chung import chu
from .http import Dung, LoiTrang

MA, TEN, HOSTS, LOAI = 'vbpl', 'CSDL quốc gia về pháp luật (vbpl.vn)', ('vbpl.vn',), 'van_ban'
UU_TIEN = ['luat-chung-khoan-so-54-2019-qh14', 'luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-chung-khoan-so-26-2026-qh16', '-155-2020-nd-cp', 'nghi-dinh-so-156-2020-nd-cp', 'nghi-dinh-so-128-2021-nd-cp', 'nghi-dinh-so-306-2025-nd-cp',
           'thong-tu-so-96-2020-tt-btc', 'thong-tu-so-138-2025-tt-btc', 'thong-tu-so-95-2020-tt-btc', 'thong-tu-so-120-2020-tt-btc', 'van-ban-hop-nhat-so-102-vbhn-vpqh-2026']
# Văn bản thuộc thị trường chứng khoán, nhận theo địa chỉ (tiêu đề không dấu). Thứ tự = thứ tự ưu tiên lấy.
TU_KHOA = ['chung-khoan', 'trai-phieu', 'co-phieu', 'quy-dau-tu', 'niem-yet', 'chao-ban', 'cong-ty-dai-chung', 'phong-chong-rua-tien', 'luat-doanh-nghiep', 'dau-tu-gian-tiep',
           'kiem-toan', 'ke-toan', 'bao-cao-tai-chinh', 'co-phan-hoa', 'tai-san-ma-hoa',
           'thue-thu-nhap', 'quan-ly-thue', 'ngoai-hoi', 'to-chuc-tin-dung']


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


def chon(u, gioi_han, da_xem=None, han_cot_loi=None):
    """Thứ tự: văn bản cốt lõi quá hạn kiểm tra (han_cot_loi: mốc thời gian), văn bản chưa có (theo thứ tự ưu tiên),
    rồi văn bản lâu chưa xem lại nhất."""
    da_xem = da_xem or {}
    ck = list(dict.fromkeys(x for w in TU_KHOA for x in u if w in x))
    ut = []
    for p in UU_TIEN:
        ut += [x for x in ck + u if p in x and 'sua-doi' not in x.split(p)[0] and 'hop-nhat' not in x.split(p)[0]][:1]
    ds = list(dict.fromkeys(ut + ck))
    qua_han = [x for x in ut if x in da_xem and han_cot_loi and da_xem[x] < han_cot_loi]
    cu = sorted((x for x in ds if x in da_xem and x not in qua_han), key=lambda x: da_xem[x])
    return (qua_han + [x for x in ds if x not in da_xem] + cu)[:gioi_han]


def sitemap(k):
    """Địa chỉ văn bản trong mọi sitemap con mà robots.txt khai báo."""
    con = re.findall(r'<loc>(https://vbpl\.vn/sitemap/\d+\.xml)</loc>', k.get('https://vbpl.vn/sitemap.xml'))
    if not con:
        raise Dung('vbpl.vn đổi định dạng: danh mục sitemap rỗng')
    u = []
    for x in con[:10]:
        u += re.findall(r'<loc>(https://vbpl\.vn/van-ban/chi-tiet/[^<]+)', k.get(x))
    if not u:
        raise Dung('Sitemap vbpl.vn rỗng')
    return u


def lay(k, gioi_han, da_xem=None, **_):
    han = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time() - 86400 * int(os.environ.get('NAP_COT_LOI_NGAY', '7'))))
    u = sitemap(k)
    ds, tot = chon(u, gioi_han, da_xem, han), 0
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
