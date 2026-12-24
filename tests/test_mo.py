"""Bộ nối dữ liệu công khai: chạy trên mẫu lưu sẵn (cấu trúc thật, nội dung thay bằng ví dụ), không gọi mạng."""
import datetime as dt
import json
import os
import sqlite3
import tempfile
import httpx
import pytest
from fastapi.testclient import TestClient
from app import main, mo as M, nap as N
from app.sources import gia, hnx, http, hose_tin, ubcknn, vbpl
from app.sources.chung import che_ten, co_ca_nhan
from test_app import H


@pytest.fixture(scope='module')
def c():
    """Cơ sở dữ liệu riêng: test_app có phép thử cố ý phá nhật ký."""
    d, cu = tempfile.mkdtemp(), os.environ['DATA_DIR']
    os.environ['DATA_DIR'] = d
    with TestClient(main.app):
        def as_(n, pw):
            k = TestClient(main.app, headers=H)
            assert k.post('/api/login', json=dict(name=n, password=pw)).status_code == 200
            return k
        yield {l.split('\t')[0]: as_(l.split('\t')[0], l.strip().split('\t')[2]) for l in open(os.path.join(d, 'mat_khau_ban_dau.txt'))}
    os.environ['DATA_DIR'] = cu


DIEU = ''.join(f'<p>Điều {i}. Quy định {i}</p><p>Tổ chức phải công bố thông tin bất thường trong thời hạn 24 giờ, nội dung số {i}.</p>' for i in range(1, 9))


def trang_vb(so='01/2020/TT-VD', tt='Hết hiệu lực một phần', den='2027-03-01T00:00:00', than=DIEU, **k):
    d = dict(id='1' + so[:2], docType=dict(name='Thông tư'), docNum=so, title=f'Thông tư số {so} ví dụ', issueDate='2020-01-02T00:00:00', effFrom='2021-01-01T00:00:00', effTo=den, effStatus=tt and dict(name=tt),
             agencyName='Bộ Ví dụ', updatedDate='2026-12-01T00:00:00', documentContent=dict(content='$26'), **k)
    f = f'5:["$","x"]26:T{len(than.encode()):x},{than}9:{{"initialDoc":{json.dumps(d, ensure_ascii=False)}}}'
    return ''.join(f'<script>self.__next_f.push({json.dumps([1, x], ensure_ascii=False)})</script>' for x in (f[:200], f[200:]))


def rss(*t, goc=100):
    return '<?xml version="1.0"?><rss><channel>' + ''.join(f'<item><guid>{goc + i}</guid><title>{x}</title><pubDate>Tue, 22 Dec 2026 17:12:38 +0700</pubDate></item>' for i, x in enumerate(t)) + '</channel></rss>'


def gia_json(ma='VDU', n=70, sai=False, tu=0):
    t0 = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc)
    o = []
    for i in range(tu, tu + n):
        p = 20000 + 50 * (i % 3) + (4000 if i == 0 else 0)
        o.append(dict(symbol=ma + '     ', reportDate=int((t0 - dt.timedelta(days=i)).timestamp()), openPrice=p, highPrice=p + 100, lowPrice=p - 100, closePrice=p + (9999 if sai else 0), mainVolume=1e5 * (9 if i == 0 else 1), mainValue=2e9))
    return json.dumps(dict(data=dict(list=o), success=True))


TD = 'Xử phạt vi phạm hành chính đối với ông Nguyễn Văn Mẫu'
DS = f'<a class="t" href="/x/chitittinttgs?dDocName=APP0000000001">{TD}</a><span class="time">22/12/2026 </span>'
CT = f'<p>{TD}</p><p>menu</p><h1>{TD}</h1><span>(22/12/2026)</span><p>Quyết định số 99/QĐ-XPHC đối với ông Nguyễn Văn Mẫu (Địa chỉ: 12 phố Ví Dụ). Phạt tiền 50.000.000 đồng do báo cáo không đúng thời hạn quy định.</p><p>Số hiệu văn bản</p>'
TIN = json.dumps(dict(data=dict(list=[dict(id=7, title='VDU: Nghị quyết Hội đồng quản trị', postedDate=1798016617, summary='<p>Tóm tắt</p>')])))


def mang(doi=None):
    """Mạng giả: trả mẫu theo địa chỉ, đếm lời gọi."""
    goi = []
    b = {'https://vbpl.vn/robots.txt': 'User-Agent: *\nDisallow: /api/\n', 'https://vbpl.vn/sitemap.xml': '<loc>https://vbpl.vn/sitemap/1.xml</loc><loc>https://vbpl.vn/sitemap/2.xml</loc>', 'https://vbpl.vn/sitemap/1.xml': '<loc>https://vbpl.vn/van-ban/chi-tiet/tt-chung-khoan--1</loc>', 'https://vbpl.vn/sitemap/2.xml': '',
         'https://vbpl.vn/van-ban/chi-tiet/tt-chung-khoan--1': trang_vb(), f'{ubcknn.GOC}/m/tintc-skin/thanhtra-gimst': DS, f'{ubcknn.GOC}/l/chitittinttgs?dDocName=APP0000000001': CT, **(doi or {})}

    def h(r):
        u = str(r.url)
        goi.append(u)
        if u in b:
            return b[u] if isinstance(b[u], httpx.Response) else httpx.Response(200, text=b[u], headers={'content-type': 'text/plain'})
        if 'rss' in u:
            return httpx.Response(200, text=rss('Nghị quyết (VDU)', 'Trần Thị Mẫu - Kế toán trưởng - đã mua 50.000 CP', goc=100 if '/1/' in u else 200))
        if '/tradingresult/' in u:
            return httpx.Response(200, text=gia_json(n=20 if 'pageIndex=4' not in u else 10, tu=20 * (int(u.split('pageIndex=')[1][0]) - 1)))
        if '/news/newstype/' in u:
            return httpx.Response(200, text=TIN)
        return httpx.Response(404)
    return httpx.MockTransport(h), goi


def dem(d):
    with sqlite3.connect(os.path.join(d, 'mo.sqlite')) as q:
        return q.execute('SELECT count(*) FROM ban_ghi').fetchone()[0], q.execute('SELECT count(*) FROM gia').fetchone()[0]


def test_vbpl_hieu_luc():
    r = vbpl.ban_ghi(trang_vb(), 'u')
    assert 'Điều 8' in r['noi_dung'] and '<' not in r['noi_dung']
    # Hết hiệu lực một phần: mốc effTo không được hiểu là cả văn bản hết hiệu lực
    assert r['meta']['hieu_luc_den'] == '' and r['meta']['ngay_nguon_ghi'] == '2027-03-01'
    assert vbpl.ban_ghi(trang_vb(tt='Hết hiệu lực toàn bộ'), 'u')['meta']['hieu_luc_den'] == '2027-03-01'
    assert 'không ghi' in vbpl.ban_ghi(trang_vb(tt=None), 'u')['meta']['tinh_trang']
    with pytest.raises(http.Dung):
        vbpl.ban_ghi('<html>đổi giao diện</html>', 'u')


def test_doi_dinh_dang_thi_dung():
    for f in (lambda: list(hnx.doc_rss('<rss><channel/></rss>', 'x')), lambda: list(hnx.doc_rss('<!DOCTYPE a [<!ENTITY b "c">]><rss/>', 'x')), lambda: gia.doc('{"data":null}', 'VDU'), lambda: gia.doc(gia_json(sai=True), 'VDU'),
              lambda: gia.doc(gia_json('ABC'), 'VDU'), lambda: list(hose_tin.doc('{}')), lambda: ubcknn.danh_sach('<html/>'), lambda: ubcknn.chi_tiet('<p>khác</p>', TD)):
        with pytest.raises(http.Dung):
            f()


@pytest.mark.parametrize('t,con,mat', [
    ('Trần Thị Mẫu - Kế toán trưởng - đã mua 50.000 CP', 'Kế toán trưởng', 'Mẫu'),
    ('Báo cáo kết quả giao dịch cổ phiếu của người nội bộ - Nguyễn Hữu Mẫu', 'người nội bộ', 'Hữu'),
    ('Lê Văn Mẫu - người có liên quan đến Phó Chủ tịch HĐQT - đã bán 10 CP', 'Phó Chủ tịch', 'Lê Văn'),
    ('John Smith - Thành viên HĐQT - đăng ký mua 10 CP', 'Thành viên', 'Smith'),
    ('Xử phạt đối với bà Đinh Thị Mẫu (Địa chỉ: 12 phố X, quận Y)', 'Xử phạt', 'phố X'),
    ('NGUYỄN VĂN MẪU thông báo giao dịch', 'thông báo', 'MẪU')])
def test_che_ten(t, con, mat):
    assert con in che_ten(t) and mat not in che_ten(t) and co_ca_nhan(t)


def test_khong_che_nham():
    for t in ('Sở Giao dịch Chứng khoán Hà Nội', 'CTCP Tập đoàn Khách sạn Đông Á - người có liên quan đến Ủy viên HĐQT - đã bán 900.000 CP', 'Nghị quyết Hội đồng quản trị', 'Công ty cổ phần Trần Anh công bố'):
        assert che_ten(t) == t


def test_khach_lich_su():
    t, goi = mang({'https://vbpl.vn/dai': httpx.Response(302, headers={'location': 'https://noi-khac.example/'})})
    k = http.Khach(['vbpl.vn'], tran=4, transport=t)
    for u in ('https://vbpl.vn/api/x', 'http://vbpl.vn/', 'https://noi-khac.example/', 'https://vbpl.vn/dai'):
        with pytest.raises(http.Dung):
            k.get(u)
    assert not any('noi-khac' in x or '/api/' in x for x in goi)
    with pytest.raises(http.Dung, match='trần'):
        for _ in range(9):
            k.get('https://vbpl.vn/sitemap/1.xml')
    assert http.Khach(['a']).nhip >= 1 and '@' not in http.UA


def test_nap_lai_khong_trung_va_loi_rieng_tung_nguon(tmp_path):
    d = str(tmp_path)
    t, _ = mang()
    r = N.nap(d, ma=['VDU'], transport=t)
    assert [x['trang_thai'] for x in r] == ['xong'] * 5
    n = dem(d)
    r2 = N.nap(d, ma=['VDU'], transport=mang()[0])
    assert dem(d) == n and all(x['moi'] == x['doi'] == 0 for x in r2)
    # vbpl hỏng: chỉ nguồn đó báo lỗi, dữ liệu cũ còn nguyên
    r3 = N.nap(d, ma=['VDU'], transport=mang({'https://vbpl.vn/van-ban/chi-tiet/tt-chung-khoan--1': 'x'})[0])
    assert [x['trang_thai'] for x in r3] == ['loi'] + ['xong'] * 4 and dem(d) == n
    import fcntl
    with open(os.path.join(d, 'khoa'), 'w') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        assert N.nap(d, transport=t) is None



def test_vbpl_chon_van_ban_moi_roi_luan_phien():
    u = [f'https://vbpl.vn/van-ban/chi-tiet/{x}' for x in ('luat-chung-khoan-so-54-2019-qh14--1', 'tt-chung-khoan--2', 'tt-chung-khoan--3', 'nghi-dinh-khac--4')]
    assert vbpl.chon(u, 2) == u[:2]          # văn bản ưu tiên đứng đầu; không lấy văn bản ngoài chứng khoán
    # Đã xem cả ba: văn bản chưa có lên trước, sau đó văn bản lâu chưa xem lại
    assert vbpl.chon(u, 3, {u[0]: '2026-12-22 19:30:00', u[1]: '2026-12-20 19:30:00'}) == [u[2], u[1], u[0]]
    # Văn bản cốt lõi quá hạn kiểm tra đứng trước cả văn bản mới
    assert vbpl.chon(u, 2, {u[0]: '2026-12-01 19:30:00'}, han_cot_loi='2026-12-16 00:00:00') == [u[0], u[1]]
    assert vbpl.chon(u, 2, {u[0]: '2026-12-20 19:30:00'}, han_cot_loi='2026-12-16 00:00:00') == [u[1], u[2]]
    # Văn bản trái phiếu, quỹ đầu tư cũng thuộc phạm vi, xếp sau văn bản chứng khoán
    v = u + [f'https://vbpl.vn/van-ban/chi-tiet/{x}' for x in ('nd-trai-phieu--5', 'tt-quy-dau-tu--6')]
    assert vbpl.chon(v, 10) == u[:3] + v[4:]


def test_vbpl_lich_nap_khong_lap_lai_va_bo_qua_trang_hong(tmp_path):
    d, g = str(tmp_path), 'https://vbpl.vn/van-ban/chi-tiet/'
    trang = {g + f'tt-chung-khoan--{i}': trang_vb(so=f'0{i}/2020/TT-VD') for i in (1, 2, 3)}
    trang[g + 'tt-chung-khoan--4'] = httpx.Response(404)
    trang[g + 'tt-chung-khoan--5'] = '<html>trang không có toàn văn</html>'
    sm = {'https://vbpl.vn/sitemap/1.xml': ''.join(f'<loc>{x}</loc>' for x in sorted(trang))}
    lay = lambda: N.nap(d, nguon=['vbpl'], gioi_han=2, transport=mang({**sm, **trang})[0])[0]
    ten = lambda: {x for x, in sqlite3.connect(os.path.join(d, 'mo.sqlite')).execute('SELECT url FROM ban_ghi')}
    r1, r2, r3 = lay(), lay(), lay()
    assert r1['moi'] == 2 and r2['moi'] == 1 and len(ten()) == 3        # lượt 2 lấy văn bản mới, không lặp lượt 1
    assert all(x['trang_thai'] == 'xong' for x in (r1, r2, r3)) and 'Bỏ qua' in r2['loi'] and 'Bỏ qua' in r3['loi']
    assert r3['moi'] == 0 and r3['nhu_cu'] == 1                         # trang hỏng đã tính là đã xem, không chặn lượt sau
    r4 = lay()
    assert r4['moi'] == 0 and r4['nhu_cu'] == 2 and not r4['loi']      # hết văn bản mới: xem lại hai văn bản lâu nhất


def test_hnx_lay_ca_kenh_va_bao_co_the_sot():
    k = http.Khach(['www.hnx.vn'], transport=mang({'https://www.hnx.vn/' + p: rss(*[f'Tin {i} (VDU)' for i in range(100)], goc=1000 * (j + 1)) for j, p in enumerate(hnx.KENH.values())})[0])
    assert len(list(hnx.lay(k, 10))) == 200 and not k.canh_bao
    assert len(list(hnx.lay(k, 10, da_co={'HNX-1005'}))) == 200 and len(k.canh_bao) == 1 and 'Tổ chức phát hành' in k.canh_bao[0]

def test_gio_hose():
    x = next(hose_tin.doc(TIN))       # 1798016617 là 09:03 giờ Việt Nam
    assert (x['ngay'], x['meta']['gio'], x['ma']) == ('2026-12-23', '09:03', 'VDU')


def test_bien_dong_trung_tinh():
    x = M.bien_dong(sorted(gia.doc(gia_json(), 'VDU'), key=lambda z: z['ngay']))
    assert x[0]['ngay'] == '2026-12-22' and len(x) == 1 and 'vi phạm' not in str(x)


def test_ung_dung_khi_chua_nap(c):
    k = c['chuyenvien']
    assert k.get('/api/mo/nguon').json()['nguon'][0]['so'] == 0 and k.get('/api/mo/gia').json() == []
    assert k.get('/api/search', params=dict(q='hợp đồng', nguon='mo')).status_code == 404
    assert k.get('/api/search', params=dict(q='hợp đồng')).json()['nguon'] == 'mo_phong'


def test_ung_dung_khi_co_du_lieu(c, monkeypatch):
    d = tempfile.mkdtemp()
    N.nap(d, ma=['VDU'], transport=mang()[0])
    monkeypatch.setattr(main, 'MO', M.Mo(d, None))
    k, kt, qt = c['chuyenvien'], c['kiemtoan'], c['quantri']
    r = k.get('/api/search', params=dict(q='công bố thông tin bất thường', nguon='mo')).json()
    assert r['nguon'] == 'mo' and any('01/2020/TT-VD, Điều' in x['id'] for x in r['results']) and not any(x['id'].startswith('BD') for x in r['results'])
    assert k.get('/api/search', params=dict(q='bất thường', nguon='mo', kind='van_ban', on='2030-01-01')).json()['results']      # hết hiệu lực một phần vẫn tra được
    # Tên cá nhân bị che ở mọi nơi, cả trong kết quả tìm kiếm; bản gốc cần lý do và để lại nhật ký
    for x in (k.get('/api/mo/ban-ghi?loai=xu_phat').text, k.get('/api/mo/ban-ghi?loai=cong_bo').text, k.get('/api/mo/ban-ghi/XP-0000000001').text, k.get('/api/search', params=dict(q='Nguyễn Văn Mẫu', nguon='mo')).text):
        assert 'Văn Mẫu' not in x and 'Thị Mẫu' not in x and 'phố Ví Dụ' not in x
    assert k.get('/api/mo/ban-ghi/XP-0000000001').json()['url'] is None
    u = '/api/mo/ban-ghi/XP-0000000001/reveal'
    assert kt.post(u, json=dict(reason='kiểm tra định kỳ')).status_code == 403 and k.post(u, json=dict(reason='x')).status_code == 400
    assert 'Văn Mẫu' in k.post(u, json=dict(reason='đối chiếu quyết định gốc')).json()['noi_dung']
    a = kt.get('/api/audit?q=công khai').json()
    assert a['verify']['ok'] and sum(x['action'] == 'nạp dữ liệu công khai' for x in a['rows']) == 5 and any('xem tên' in x['action'] for x in a['rows'])
    # Biến động trên mã thật: tắt mặc định; khi bật chỉ vai trò nghiệp vụ thấy
    assert k.get('/api/mo/gia?ma=VDU').json()['bien_dong'] is None
    monkeypatch.setattr(main, 'BIEN_DONG', True)
    assert k.get('/api/mo/gia?ma=VDU').json()['bien_dong'] and kt.get('/api/mo/gia?ma=VDU').json()['bien_dong'] is None
    # Mã thật không lẫn vào phần mô phỏng
    assert 'VDU' not in str(k.get('/api/market').json()) and 'VDU' not in str(k.get('/api/overview').json())
    y = tempfile.mkdtemp()
    monkeypatch.setattr(main, 'YEU_CAU', y)
    assert k.post('/api/mo/nap-lai', json={}).status_code == 403 and qt.post('/api/mo/nap-lai', json={}).status_code == 200 and qt.post('/api/mo/nap-lai', json={}).status_code == 429
    # Văn bản thêm ở lượt nạp gần nhất được đánh dấu; lượt sau không còn văn bản mới thì hết đánh dấu
    vb = k.get('/api/mo/ban-ghi?loai=van_ban').json()
    assert vb and all(x['vua_them'] and x['them_luc'] for x in vb)
    import time as _t
    _t.sleep(1.1)
    N.nap(d, nguon=['vbpl'], transport=mang()[0])
    main.MO.mt = 0
    assert not any(x['vua_them'] for x in k.get('/api/mo/ban-ghi?loai=van_ban').json())
    # Tệp xuất bản hỏng: giữ dữ liệu đang có
    open(os.path.join(d, 'mo.sqlite'), 'wb').write(b'hong')
    assert k.get('/api/mo/ban-ghi?loai=van_ban').json()


def test_ung_dung_khong_nhap_bo_nap():
    import subprocess
    import sys
    o = subprocess.run([sys.executable, '-c', 'import app.main,sys;print([m for m in sys.modules if m in ("app.nap","app.sources.http","app.sources.tat_ca")])'], capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__)))
    assert o.stdout.strip() == '[]', o.stderr[-300:]


def test_bao_luot_nap_loi_sot_va_qua_han(c, monkeypatch):
    d = tempfile.mkdtemp()
    N.nap(d, ma=['VDU'], transport=mang()[0])
    monkeypatch.setattr(main, 'MO', M.Mo(d, None))
    k = c['chuyenvien']
    monkeypatch.delenv('NAP_LICH', raising=False)
    assert k.get('/api/mo/nguon').json()['canh_bao'] == [] and k.get('/api/overview').json()['nap'] == []
    N.nap(d, ma=['VDU'], transport=mang({'https://vbpl.vn/van-ban/chi-tiet/tt-chung-khoan--1': 'x'})[0])
    main.MO.mt = 0
    cb = k.get('/api/mo/nguon').json()['canh_bao']
    assert [x['muc'] for x in cb] == ['loi'] and 'vbpl' in cb[0]['nguon'].lower() and cb[0]['noi_dung']
    assert k.get('/api/overview').json()['nap'] == cb
    # Theo lịch mà lần thành công gần nhất đã quá 36 giờ
    monkeypatch.setenv('NAP_LICH', '19:30')
    real = main.bay_gio
    monkeypatch.setattr(main, 'bay_gio', lambda: real() + 40 * 3600)
    muc = {(x['muc'], x['nguon']) for x in k.get('/api/mo/nguon').json()['canh_bao']}
    assert sum(m == 'cu' for m, _ in muc) == 3        # vbpl, ubcknn, hnx theo lịch; giá và tin HOSE không theo lịch


def test_tim_dung_ten_van_ban_len_truoc():
    from app.text import Index
    vb = lambda i, td, t: dict(id=i, kind='van_ban', title=td, text=t)
    ds = [vb(f'HD{n}', f'Nghị định số {n}/2012/NĐ-CP Hướng dẫn Luật kiểm toán độc lập – Điều {n}', 'Luật kiểm toán độc lập quy định; Luật kiểm toán độc lập có hiệu lực; doanh nghiệp kiểm toán theo Luật kiểm toán độc lập.') for n in range(1, 6)]
    ds += [vb('L1', 'Luật Kiểm toán độc lập số 67/2011/QH12 – Điều 1. Phạm vi điều chỉnh', 'Luật này quy định nguyên tắc, điều kiện, phạm vi, hình thức hoạt động kiểm toán độc lập.'),
           vb('L2', 'Luật Kiểm toán độc lập số 67/2011/QH12 – Điều 2. Đối tượng áp dụng', 'Luật này áp dụng đối với kiểm toán viên hành nghề.'),
           vb('L3', 'Luật Kiểm toán độc lập số 67/2011/QH12 – Điều 3. Giải thích từ ngữ', 'Trong Luật này các từ ngữ dưới đây được hiểu như sau.'),
           vb('S1', 'Luật sửa đổi, bổ sung một số điều của Luật Kế toán và Luật Kiểm toán độc lập số 62/2026/QH16 – Điều 2', 'Sửa đổi Luật kiểm toán độc lập.')]
    ix = Index()
    ix.build(ds)
    assert [d['id'] for d in ix.search('Luật Kiểm toán độc lập', 12)][:2] == ['L1', 'L2']      # 2 đoạn mỗi văn bản, đoạn đầu trước
    assert ix.search('Luật số 67/2011/QH12', 12)[0]['id'] == 'L1'                          # nêu số hiệu: phần đầu văn bản
    assert ix.search('Luật số 62/2026/QH16', 12)[0]['id'] == 'S1'
    assert ix.search('doanh nghiệp kiểm toán', 12)[0]['id'].startswith('HD')                   # câu tìm thường không đổi


def test_van_ban_qua_lon_bo_qua_khong_dung_luot():
    # 1 văn bản phản hồi > 8 MB: bỏ qua văn bản đó, các văn bản khác vẫn nạp
    big = httpx.Response(200, text='x' * (http.MAXB + 10), headers={'content-type': 'text/html'})
    sm1 = '<loc>https://vbpl.vn/van-ban/chi-tiet/to-chuc-tin-dung--big</loc><loc>https://vbpl.vn/van-ban/chi-tiet/tt-chung-khoan--1</loc>'
    t, _ = mang({'https://vbpl.vn/sitemap/1.xml': sm1, 'https://vbpl.vn/van-ban/chi-tiet/to-chuc-tin-dung--big': big})
    k = http.Khach(['vbpl.vn'], tran=50, transport=t)
    with pytest.raises(http.LoiTrang):
        k.get('https://vbpl.vn/van-ban/chi-tiet/to-chuc-tin-dung--big')
    out = list(vbpl.lay(k, 10))
    assert len(out) == 1 and any('vượt 8 MB' in m for _, m in k.bo_qua)
