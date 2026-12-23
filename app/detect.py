"""Bộ phát hiện. Không đọc nhãn cài. Mỗi cảnh báo kèm bằng chứng (mã lệnh) và lý do theo tham số."""
import itertools
from collections import defaultdict
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from .gen import CLOSE

NAMES = {'lenh_ao': 'Đặt lệnh ảo (spoofing)', 'xep_lop': 'Xếp lớp lệnh (layering)', 'khop_cheo': 'Khớp chéo giữa tài khoản liên quan', 'day_gia_dong_cua': 'Đẩy giá cuối phiên',
         'bom_xa': 'Bơm – xả giá có tổ chức', 'truoc_tin': 'Giao dịch trước công bố thông tin', 'ml': 'Hành vi lệch chuẩn (học máy)', 'tin_don': 'Lan truyền tin đồn', 'cong_bo': 'Dấu hiệu sai sót công bố thông tin'}
DEFAULTS = {
    'lenh_ao.size_x': (8.0, 'Khối lượng lệnh ≥ N lần trung vị của mã'), 'lenh_ao.life_s': (150, 'Lệnh bị hủy trong vòng (giây)'), 'lenh_ao.min_n': (3, 'Số lần lặp tối thiểu trong phiên'),
    'xep_lop.levels': (3, 'Số mức giá chồng nhau tối thiểu'), 'khop_cheo.min_n': (5, 'Số lần khớp giữa cùng một cặp trong phiên'), 'khop_cheo.gap_s': (10, 'Hai lệnh cách nhau tối đa (giây)'),
    'day_gia_dong_cua.pct': (2.0, 'Mức tăng/giảm giá 10 phút cuối (%)'), 'day_gia_dong_cua.share': (0.5, 'Tỷ trọng khối lượng chủ động của một tài khoản'),
    'bom_xa.ret': (18.0, 'Mức tăng giá trong 8 phiên (%)'), 'bom_xa.share': (0.3, 'Tỷ trọng mua ròng của một nhóm liên quan'),
    'truoc_tin.ret': (5.0, 'Biến động giá 2 phiên sau tin (%)'), 'truoc_tin.x': (4.0, 'Giá trị mua ≥ N lần mức thường ngày của tài khoản'), 'truoc_tin.min_value': (250.0, 'Giá trị mua tối thiểu (triệu đồng)'),
    'ml.top': (0.0015, 'Tỷ lệ tài khoản–phiên bị gắn cờ'), 'nhom.tau': (0.6, 'Ngưỡng nối hai tài khoản vào cùng nhóm'), 'tin_don.min_posts': (6, 'Số bài gần trùng tối thiểu'),
}


def params(over=None):
    p = {k: v[0] for k, v in DEFAULTS.items()}
    p.update(over or {})
    return p


# ---------- Nhóm tài khoản ----------
def pair_scores(ds):
    """Điểm liên kết: dấu vết nhận dạng (giảm trọng số khi nhiều người dùng chung) + đồng bộ giao dịch."""
    A = ds['accounts']
    ev = defaultdict(dict)
    for col, w in (('device', .65), ('proxy', .6), ('phone', .6), ('ip', .3), ('address', .3)):
        for val, g in A[A[col] != ''].groupby(col).acc:
            m = list(g)
            if 2 <= len(m) <= 12:
                ww = w if len(m) <= 8 or col != 'ip' else w / 2
                for a, b in itertools.combinations(sorted(m), 2):
                    ev[(a, b)][col] = ww
    O = ds['orders']
    n_order = O.groupby('acc').oid.count()
    O = O.assign(b=(O.t // 180).astype(int))
    both = defaultdict(set)
    for off in (0, 90):
        k = ((O.t + off) // 180).astype(int)
        for key, g in O.assign(b=k).groupby(['day', 'ticker', 'side', 'b']).acc:
            m = sorted(set(g))
            if 3 <= len(m) <= 14:
                for p in itertools.combinations(m, 2):
                    both[p].add((key[0], key[1], int(key[3]) // 2))
    for p, s in both.items():
        n = len(s)
        nd = len({x[0] for x in s})
        if n >= 6 and nd >= 3:
            ratio = n / max(6, min(n_order[p[0]], n_order[p[1]]))
            sc = min(.75, ratio * .9)
            if sc >= .2:
                ev[p]['dong_bo'] = round(sc, 3)
    return ev


def clusters(ds, tau, scores=None):
    ev = scores if scores is not None else pair_scores(ds)
    par = {}

    def find(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    links = []
    for (a, b), e in ev.items():
        s = 1 - np.prod([1 - v for v in e.values()])
        if s >= tau:
            par[find(a)] = find(b)
            links.append(dict(a=a, b=b, score=round(float(s), 3), why=e))
    comp = defaultdict(list)
    for x in list(par):
        comp[find(x)].append(x)
    out = [dict(cid=f'N{i:03d}', accounts=sorted(m)) for i, m in enumerate(sorted((c for c in comp.values() if len(c) >= 2), key=len, reverse=True))]
    of = {a: c['cid'] for c in out for a in c['accounts']}
    for c in out:
        c['links'] = [l for l in links if of.get(l['a']) == c['cid']]
    return out, of


# ---------- Kịch bản ----------
def _al(kind, tk, d0, d1, accs, score, why, oids=()):
    return dict(kind=kind, ticker=tk, day_from=d0, day_to=d1, accounts=sorted(set(accs)), score=round(float(min(99, max(1, score))), 1), why=why, oids=[int(x) for x in list(oids)[:200]])


def spoof(ds, p):
    O, T = ds['orders'], ds['trades']
    med = O.groupby('ticker').qty.median()
    big = O[(O.qty >= O.ticker.map(med) * p['lenh_ao.size_x'] * .5) & O.cancelled_at.notna() & (O.filled < .1 * O.qty)]
    big = big[(big.cancelled_at - big.t) <= p['lenh_ao.life_s']]
    sells = {k: g for k, g in T.groupby(['day', 'ticker', 'seller'])}
    buys = {k: g for k, g in T.groupby(['day', 'ticker', 'buyer'])}
    out = []
    for (d, tk, a), g in big.groupby(['day', 'ticker', 'acc']):
        g = g.sort_values('t')
        ep, cur = [], []
        for r in g.itertuples():
            if cur and r.t - cur[0].t > 60:
                ep.append(cur)
                cur = []
            cur.append(r)
        ep.append(cur)
        ok, lv = [], 0
        for e in ep:
            if sum(r.qty for r in e) < med[tk] * p['lenh_ao.size_x']:
                continue
            opp = (sells if e[0].side == 'B' else buys).get((d, tk, a))
            if opp is not None and ((opp.t >= e[0].t - 5) & (opp.t <= max(r.cancelled_at for r in e) + 30)).any():
                ok.append(e)
                lv = max(lv, len({r.price for r in e}))
        if len(ok) >= p['lenh_ao.min_n']:
            kind = 'xep_lop' if lv >= p['xep_lop.levels'] else 'lenh_ao'
            q = sum(r.qty for e in ok for r in e)
            out.append(_al(kind, tk, d, d, [a], 55 + 7 * len(ok), [f'{len(ok)} lần đặt lệnh lớn rồi hủy trong ≤ {p["lenh_ao.life_s"]:.0f} giây', f'Tổng khối lượng hủy {q:,} cổ phiếu, khớp dưới 10%', 'Có lệnh chiều ngược lại được khớp trong lúc lệnh lớn còn treo'] + ([f'Tối đa {lv} mức giá chồng nhau'] if lv > 1 else []), [r.oid for e in ok for r in e]))
    return out


def wash(ds, p, of):
    T, ot = ds['trades'], ds['orders'].set_index('oid').t
    x = T[T.buyer != T.seller].copy()
    x['gap'] = (x.buy_oid.map(ot) - x.sell_oid.map(ot)).abs()
    x = x[x.gap <= p['khop_cheo.gap_s']]
    x['pair'] = [tuple(sorted(z)) for z in zip(x.buyer, x.seller)]
    out = []
    for (d, tk, pr), g in x.groupby(['day', 'ticker', 'pair']):
        if len(g) >= p['khop_cheo.min_n']:
            same = of.get(pr[0]) and of.get(pr[0]) == of.get(pr[1])
            out.append(_al('khop_cheo', tk, d, d, pr, 50 + 3 * len(g) + (20 if same else 0), [f'{len(g)} lần khớp giữa cùng một cặp, hai lệnh cách nhau ≤ {p["khop_cheo.gap_s"]:.0f} giây', f'Khối lượng {int(g.qty.sum()):,} cổ phiếu'] + (['Hai tài khoản thuộc cùng nhóm liên quan'] if same else []), list(g.buy_oid) + list(g.sell_oid)))
    return out


def mark_close(ds, p):
    out = []
    for (d, tk), g in ds['trades'].groupby(['day', 'ticker']):
        w = g[g.t >= CLOSE - 600]
        b = g[g.t < CLOSE - 600]
        if len(w) < 3 or b.empty:
            continue
        ch = (w.price.iloc[-1] / b.price.tail(5).mean() - 1) * 100
        if abs(ch) < p['day_gia_dong_cua.pct']:
            continue
        side = 'B' if ch > 0 else 'S'
        ag = w[w.aggressor == side]
        s = ag.groupby('buyer' if side == 'B' else 'seller').qty.sum() / max(1, w.qty.sum())
        if len(s) and s.max() >= p['day_gia_dong_cua.share']:
            a = s.idxmax()
            out.append(_al('day_gia_dong_cua', tk, d, d, [a], 50 + 6 * abs(ch) + 20 * s.max(), [f'Giá thay đổi {ch:+.1f}% trong 10 phút cuối', f'Một tài khoản chiếm {s.max():.0%} khối lượng cuối phiên'], ag[ag['buyer' if side == 'B' else 'seller'] == a]['buy_oid' if side == 'B' else 'sell_oid']))
    return out


def pump(ds, p, of):
    out, T = [], ds['trades']
    for tk, g in ds['daily'].groupby('ticker'):
        g = g.reset_index(drop=True)
        i, tt = 8, T[T.ticker == tk]
        while i < len(g):
            r = (g.close[i] / g.close[i - 8] - 1) * 100
            if r >= p['bom_xa.ret']:
                while i + 1 < len(g) and g.close[i + 1] > g.close[i]:
                    i += 1
                w = tt[(tt.day >= g.day[i - 8]) & (tt.day <= g.day[i])]
                net = w.groupby('buyer').qty.sum().sub(w.groupby('seller').qty.sum(), fill_value=0)
                grp = net.groupby(net.index.map(lambda a: of.get(a, a))).sum()
                c, sh = grp.idxmax(), grp.max() / max(1, net[net > 0].sum())
                if sh >= p['bom_xa.share'] and str(c).startswith('N'):
                    j = min(len(g) - 1, i + 4)
                    back = (g.close[j] / g.close[i] - 1) * 100
                    out.append(_al('bom_xa', tk, g.day[i - 8], g.day[j], [a for a in net.index if of.get(a) == c], 55 + r * .6 + 30 * sh, [f'Giá tăng {r:.0f}% trong 8 phiên, sau đó {back:+.0f}%', f'Nhóm {c} chiếm {sh:.0%} lượng mua ròng'], w[w.buyer.map(lambda a: of.get(a) == c)].buy_oid))
                i += 8
            i += 1
    return out


def insider(ds, p):
    T, days, out = ds['trades'], ds['days'], []
    val = (T.assign(v=T.qty * T.price / 1000).groupby(['buyer', 'day']).v.sum())
    px = ds['daily'].pivot(index='day', columns='ticker', values='close')
    rel = ds['accounts'].set_index('acc').related
    for c in ds['disclosures']:
        i, tk = c['day_ix'], c['ticker']
        if i + 2 >= len(days) or i < 5:
            continue
        r = (px[tk].iloc[i + 2] / px[tk].iloc[i] - 1) * 100
        if abs(r) < p['truoc_tin.ret'] or r < 0:
            continue
        w = T[(T.ticker == tk) & T.day.isin(days[i - 5:i + 1])]
        v = w.assign(v=w.qty * w.price / 1000).groupby('buyer').v.sum()
        for a, x in v[v >= p['truoc_tin.min_value']].items():
            h = val.get(a)
            hist = h[h.index < days[i - 5]].sum() / max(1, i - 5) * 6 if h is not None else 0
            if x >= p['truoc_tin.x'] * max(hist, 20):
                rl = rel.get(a, '')
                out.append(_al('truoc_tin', tk, days[i - 5], days[i], [a], 45 + min(25, x / max(hist, 20)) + r + (20 if rl else 0), [f'Mua {x:,.0f} triệu đồng trong 5 phiên trước tin “{c["title"]}”', f'Gấp {x / max(hist, 20):.0f} lần mức thường ngày; giá {r:+.1f}% sau tin'] + ([rl] if rl else []), w[w.buyer == a].buy_oid))
    return out


FEATS = {'n': 'số lệnh', 'cancel': 'tỷ lệ hủy', 'maxq': 'lệnh lớn nhất so với trung vị', 'val': 'giá trị khớp', 'one': 'lệch một chiều', 'late': 'tỷ trọng cuối phiên', 'fast': 'hủy nhanh'}


def features(ds):
    O = ds['orders']
    med = O.ticker.map(O.groupby('ticker').qty.median())
    x = O.assign(c=O.cancelled_at.notna(), rq=O.qty / med, v=O.filled * O.price, b=(O.side == 'B') * 1.0, l=O.t >= CLOSE - 900, f=(O.cancelled_at - O.t) < 120)
    g = x.groupby(['acc', 'day'])
    F = pd.DataFrame(dict(n=np.log1p(g.oid.count()), cancel=g.c.mean(), maxq=np.log1p(g.rq.max()), val=np.log1p(g.v.sum()), one=(g.b.mean() - .5).abs() * 2, late=g.l.mean(), fast=np.log1p(g.f.sum())))
    mm = O.groupby('acc').oid.count()
    return F[F.index.get_level_values(0).map(mm) < 1500]


def ml(ds, p):
    F = features(ds)
    F = F[F.n >= np.log1p(3)]
    f = IsolationForest(n_estimators=200, random_state=0, n_jobs=2).fit(F.values)
    s = -f.score_samples(F.values)
    k = max(1, int(len(F) * p['ml.top'] * 5))
    top_i = np.argsort(-s)[:k]
    gt = giai_thich(f, F, top_i, s)
    out, O = [], ds['orders'].groupby(['acc', 'day'])
    for i, g in zip(top_i, gt):
        a, d = F.index[i]
        o = O.get_group((a, d))
        tk = o.groupby('ticker').qty.sum().idxmax()
        chinh = [x for x in g if x['giam'] > .005][:3] or g[:1]
        al = _al('ml', tk, d, d, [a], 25 + 60 * (s[i] - .4), [f'Điểm bất thường {s[i]:.2f} (không phải xác suất)'.replace('.', ','), 'Yếu tố làm điểm tăng nhiều nhất: ' + '; '.join(f'{x["ten"]} – đưa về mức trung vị thì điểm giảm {x["giam"]:.2f}'.replace('.', ',') for x in chinh)], o.oid)
        al['giai_thich'] = g
        out.append(al)
    return out


RAW = {'n': lambda v: np.expm1(v), 'maxq': lambda v: np.expm1(v), 'val': lambda v: np.expm1(v) / 1000, 'fast': lambda v: np.expm1(v)}
DON_VI = {'n': 'lệnh', 'cancel': '%', 'maxq': 'lần', 'val': 'triệu đồng', 'one': '%', 'late': '%', 'fast': 'lệnh'}


def giai_thich(f, F, rows, s):
    """Đóng góp từng yếu tố: thay riêng yếu tố đó bằng trung vị của mọi tài khoản–phiên rồi chấm lại.
    Điểm giảm càng nhiều thì yếu tố đó càng góp phần làm tài khoản–phiên này khác thường."""
    med, cols = F.median(), list(F.columns)
    X = np.repeat(F.values[rows], len(cols), axis=0)
    for j in range(len(cols)):
        X[j::len(cols), j] = med.iloc[j]
    s2 = -f.score_samples(X).reshape(len(rows), len(cols))
    out = []
    for r, i in enumerate(rows):
        v = [dict(yeu_to=c, ten=FEATS[c], gia_tri=round(float(RAW.get(c, lambda x: x)(F.values[i, j])), 3), trung_vi=round(float(RAW.get(c, lambda x: x)(med.iloc[j])), 3),
                  don_vi=DON_VI[c], giam=round(float(s[i] - s2[r, j]), 3)) for j, c in enumerate(cols)]
        out.append(sorted(v, key=lambda x: -x['giam']))
    return out


def run(ds, over=None, scores=None):
    p = params(over)
    cl, of = clusters(ds, p['nhom.tau'], scores)
    al = spoof(ds, p) + wash(ds, p, of) + mark_close(ds, p) + pump(ds, p, of) + insider(ds, p) + ml(ds, p)
    return al, cl, of


# ---------- Đo ----------
def evaluate(ds, alerts):
    out = []
    for k in ('lenh_ao', 'xep_lop', 'khop_cheo', 'day_gia_dong_cua', 'bom_xa', 'truoc_tin'):
        L = [l for l in ds['labels'] if l['kind'] == k]
        A = [a for a in alerts if a['kind'] == k]
        hit = lambda l, a: l['ticker'] == a['ticker'] and set(l['accounts']) & set(a['accounts']) and a['day_from'] <= l['day_to'] and a['day_to'] >= l['day_from']
        tp = sum(any(hit(l, a) for l in L) for a in A)
        rc = sum(any(hit(l, a) for a in A) for l in L)
        out.append(dict(kind=k, name=NAMES[k], planted=len(L), found=rc, alerts=len(A), true=tp, recall=round(rc / len(L), 3) if L else None, precision=round(tp / len(A), 3) if A else None))
    return out


def eval_groups(ds, cl):
    r = {}
    for g in ds['groups']:
        m = set(g['accounts'])
        best = max((len(m & set(c['accounts'])) / len(m | set(c['accounts'])) for c in cl), default=0)
        x = r.setdefault(g['level'], dict(level=g['level'], n=0, found=0))
        x['n'] += 1
        x['found'] += best >= .5
    return list(r.values())
