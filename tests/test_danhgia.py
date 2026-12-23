import hashlib
import json
import os
import tempfile
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from app import danhgia as G, detect as D, gen


def dau_van_tay(ds):
    h = hashlib.sha256()
    for k in ('orders', 'trades', 'daily', 'accounts'):
        h.update(pd.util.hash_pandas_object(ds[k], index=True).values.tobytes())
    h.update(json.dumps([ds['labels'], ds['groups'], ds['posts'], ds['filings'], ds['disclosures']], sort_keys=True, ensure_ascii=False, default=str).encode())
    return h.hexdigest()


def test_them_bien_the_kho_khong_doi_du_lieu_hieu_chinh():
    # dấu vân tay lấy từ bộ sinh trước khi thêm biến thể khó (gstt-thu 9e51be4)
    assert dau_van_tay(gen.generate(2026)) == '78710948d9559043f3065add91dbb6a154ced7771886be7a2aa85d3de9093a2b'


def test_bien_the_kho_kin_dao_hon():
    a, b = gen.generate(7101), gen.generate(7101, kho=True)
    lb = lambda ds, k: [l for l in ds['labels'] if l['kind'] == k]
    assert len(lb(a, 'lenh_ao')) == len(lb(b, 'lenh_ao'))
    for ds in (a, b):
        ds['_q'] = ds['orders'][ds['orders'].acc.isin({x for l in lb(ds, 'lenh_ao') for x in l['accounts']}) & ds['orders'].cancelled_at.notna()].qty.max()
    assert b['_q'] < a['_q']
    assert all(len(range(*[a['days'].index(l['day_from']), a['days'].index(l['day_to']) + 1])) == 3 for l in lb(b, 'truoc_tin'))


def test_tong_hop_trung_binh_va_do_lech_chuan():
    lan = [dict(seed=s, rows=[dict(kind='x', name='X', planted=4, found=f, recall=f / 4, precision=p)], groups=[dict(level='day_du', n=4, found=f)]) for s, f, p in ((1, 4, 1.0), (2, 2, .5), (3, 3, None))]
    r = G.tong_hop(lan)['rows'][0]
    assert (r['found'], r['planted']) == (9, 12) and r['recall']['tb'] == .75 and r['recall']['dlc'] == .25 and r['recall']['nn'] == .5
    assert r['precision']['n'] == 2 and r['precision']['tb'] == .75
    assert G.tong_hop(lan)['groups'] == [dict(level='day_du', n=12, found=9)]


def test_giu_kin_chay_va_luu_theo_khoa_tham_so(monkeypatch):
    monkeypatch.setattr(G, 'HAT', {'thuong': [7101], 'kho': [7201]})
    d = tempfile.mkdtemp()
    kq = G.chay({}, d)
    f = os.path.join(d, f'giu_kin_{G.khoa({})}.json')
    assert os.path.exists(f) and kq['thuong']['seeds'] == [7101] and kq['kho']['seeds'] == [7201]
    assert {r['kind'] for r in kq['thuong']['rows']} >= {'lenh_ao', 'khop_cheo', 'tin_don', 'cong_bo'}
    assert G.khoa({'lenh_ao.size_x': 9.0}) != G.khoa({})
    os.utime(f, (1, 1))
    assert G.chay({}, d)['luc'] == kq['luc']          # lần sau đọc lại, không chạy lại


def test_giai_thich_dua_yeu_to_ve_trung_vi():
    rng = np.random.default_rng(0)
    F = pd.DataFrame(rng.normal(size=(400, 7)), columns=list(D.FEATS))
    F.iloc[0, 1] = 9.0                                # chỉ 'cancel' bất thường
    f = IsolationForest(n_estimators=200, random_state=0).fit(F.values)
    s = -f.score_samples(F.values)
    g = D.giai_thich(f, F, [0], s)[0]
    assert g[0]['yeu_to'] == 'cancel' and g[0]['giam'] > 5 * max(abs(x['giam']) for x in g[1:])


def test_ghep_nhom_cong_don_bang_chung_yeu_khong_keo_nham():
    ds = gen.generate(7103)
    p, ev = D.params(), D.pair_scores(ds)
    cai = {a for g in ds['groups'] for a in g['accounts']}
    truoc, _ = D.clusters(ds, p['nhom.tau'], ev, 99)
    sau, _ = D.clusters(ds, p['nhom.tau'], ev, 2)
    m = lambda cl: {a for c in cl for a in c['accounts']}
    assert len(m(sau)) > len(m(truoc)) and m(sau) <= cai


def test_canh_bao_cong_diem_nhom_va_ghi_ly_do():
    ds = gen.generate(2026)
    al, cl, of = D.run(ds)
    co = [a for a in al if a['kind'] in ('lenh_ao', 'xep_lop', 'day_gia_dong_cua', 'truoc_tin', 'ml') and any(x in of for x in a['accounts'])]
    assert co and all(any(w.startswith('Tài khoản thuộc nhóm liên quan') for w in a['why']) for a in co)
    khong = [a for a in al if a['kind'] in ('lenh_ao', 'xep_lop') and not any(x in of for x in a['accounts'])]
    assert all(not any('nhóm liên quan' in w for w in a['why']) for a in khong)
