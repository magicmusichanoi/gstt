"""Sinh dữ liệu MÔ PHỎNG: lệnh, khớp lệnh, tài khoản, công bố thông tin, bài đăng, báo cáo tài chính.

Mọi mã, tên, số giấy tờ đều hư cấu. Nhãn cài (labels) chỉ dùng để đo, không đưa vào bộ phát hiện.
"""
import heapq
import numpy as np
import pandas as pd

TICK = 0.05
OPEN, CLOSE = 9 * 3600 + 900, 14 * 3600 + 2700
HO = 'Nguyễn Trần Lê Phạm Hoàng Vũ Đặng Bùi Đỗ Hồ Ngô Dương'.split()
DEM = 'Văn Thị Minh Đức Thanh Ngọc Quang Hữu Thu Gia'.split()
TEN = 'An Bình Chi Dũng Giang Hà Hải Khánh Lan Long Mai Nam Nga Phong Quân Sơn Tâm Thảo Trung Vy Yến'.split()


def tick(p):
    return round(round(p / TICK) * TICK, 2)


def match(orders):
    """Khớp lệnh liên tục ưu tiên giá – thời gian cho một mã, một phiên. orders: list dict đã có t, cancel_t."""
    ev = [(o['t'], 1, i) for i, o in enumerate(orders)] + [(o['cancel_t'], 0, i) for i, o in enumerate(orders) if o['cancel_t']]
    ev.sort()
    left = [o['qty'] for o in orders]
    dead, bids, asks, trades = set(), [], [], []
    for t, kind, i in ev:
        if kind == 0:
            if left[i] > 0:
                dead.add(i)
                orders[i]['cancelled_at'] = t
            continue
        o = orders[i]
        buy = o['side'] == 'B'
        opp, own = (asks, bids) if buy else (bids, asks)
        while left[i] > 0 and opp:
            key, _, j = opp[0]
            if j in dead or left[j] == 0:
                heapq.heappop(opp)
                continue
            price = key if buy else -key
            if (buy and price > o['price'] + 1e-9) or (not buy and price < o['price'] - 1e-9):
                break
            q = min(left[i], left[j])
            left[i] -= q
            left[j] -= q
            b, s = (i, j) if buy else (j, i)
            trades.append(dict(t=t, price=price, qty=q, buy_oid=orders[b]['oid'], sell_oid=orders[s]['oid'],
                               buyer=orders[b]['acc'], seller=orders[s]['acc'], aggressor=o['side']))
        if left[i] > 0:
            heapq.heappush(own, ((-o['price'] if buy else o['price']), t, i))
    for i, o in enumerate(orders):
        o['filled'] = o['qty'] - left[i]
    return trades


def _accounts(rng, n):
    rows = []
    for i in range(n):
        rows.append(dict(acc=f'TK{i:05d}', holder=f'{rng.choice(HO)} {rng.choice(DEM)} {rng.choice(TEN)}',
                         id_no=f'{rng.integers(10**11, 10**12)}', phone=f'09{rng.integers(10**7, 10**8)}',
                         address=f'Số {rng.integers(1, 900)} đường {rng.integers(1, 120)}, phường {rng.integers(1, 60)}',
                         device=f'DV{rng.integers(10**8, 10**9)}', ip=f'10.{rng.integers(0, 255)}.{rng.integers(0, 255)}.{rng.integers(1, 255)}',
                         proxy='', broker=f'CTCK{rng.integers(1, 9)}', related=''))
    df = pd.DataFrame(rows)
    # Trùng lặp hợp pháp (gia đình, văn phòng) làm nhiễu
    for _ in range(n // 25):
        a = rng.choice(n, 2, replace=False)
        df.loc[a[1], 'address'] = df.loc[a[0], 'address']
    for _ in range(n // 80):
        a = rng.choice(n, 6, replace=False)
        df.loc[a, 'ip'] = df.loc[a[0], 'ip']
    return df


# Biến thể khó: hành vi cài kín đáo hơn, bộ phát hiện KHÔNG được chỉnh theo các giá trị này.
# Giữ nguyên số lần gọi rng để dữ liệu mặc định (kho=False) không đổi.
THUONG = dict(spoof_q=(120, 220), spoof_life=(25, 90), layer_lv=5, layer_q=(50, 90), wash_gap=1.5, close_step=.005, close_q=4500, pump_up=.042, insider_q=(35, 60), insider_days=4)
KHO = dict(spoof_q=(70, 140), spoof_life=(60, 200), layer_lv=3, layer_q=(35, 60), wash_gap=9.0, close_step=.0025, close_q=3000, pump_up=.032, insider_q=(20, 40), insider_days=3)


def generate(seed=2026, n_acc=700, n_tk=20, n_day=50, kho=False):
    rng = np.random.default_rng(seed)
    K = KHO if kho else THUONG
    acc = _accounts(rng, n_acc)
    tks = [f'MP{chr(65 + i)}' for i in range(n_tk)]
    days = [d.strftime('%Y-%m-%d') for d in pd.bdate_range(end='2026-12-18', periods=n_day)]
    pool = list(rng.permutation(n_acc))
    take = lambda k: [f'TK{pool.pop():05d}' for _ in range(k)]
    mm = take(12)
    labels, plant, drift = [], {}, {}

    def lab(kind, tk, ds, accs, **kw):
        labels.append(dict(kind=kind, ticker=tk, day_from=days[ds[0]], day_to=days[ds[-1]], accounts=list(accs), **kw))

    def put(tk, d, fn):
        plant.setdefault((tk, d), []).append(fn)

    # --- Nhóm tài khoản đứng tên hộ, ba mức dấu vết ---
    groups = []
    for g in range(12):
        ms = take(int(rng.integers(4, 8)))
        level = ['day_du', 'mot_phan', 'nhieu'][g % 3]
        ix = acc.index[acc.acc.isin(ms)]
        if level == 'day_du':
            acc.loc[ix, 'device'] = acc.loc[ix[0], 'device']
            acc.loc[ix, 'ip'] = acc.loc[ix[0], 'ip']
            acc.loc[ix, 'proxy'] = f'Người ủy quyền {g:02d}'
        elif level == 'mot_phan':
            acc.loc[ix[:2], 'device'] = acc.loc[ix[0], 'device']
        else:
            other = rng.choice(n_acc, 3, replace=False)
            acc.loc[list(ix[:2]) + list(other), 'ip'] = acc.loc[ix[0], 'ip']
        groups.append(dict(gid=f'G{g:02d}', level=level, accounts=ms))
        tk = tks[g % n_tk]
        start = int(rng.integers(3, n_day - 14))
        if g < 4:      # bơm – xả
            for k in range(11):
                drift[(tk, start + k)] = K['pump_up'] if k < 7 else -0.045
                put(tk, start + k, ('group', ms, 'B' if k < 7 else 'S', 3.0))
            lab('bom_xa', tk, range(start, start + 11), ms, gid=f'G{g:02d}')
        else:
            for k in sorted(rng.choice(10, 6, replace=False)):
                put(tk, start + int(k), ('group', ms, 'B' if rng.random() < .5 else 'S', 1.0))
        if g % 2 == 0:  # khớp chéo trong nhóm
            for d in sorted(rng.choice(n_day, 2, replace=False)):
                put(tk, int(d), ('wash', ms[:2]))
                lab('khop_cheo', tk, [int(d)], ms[:2])
    for k in range(8):
        for kind in ('spoof', 'layer', 'close'):
            tk, d, a = tks[int(rng.integers(n_tk))], int(rng.integers(2, n_day)), take(1)
            put(tk, d, (kind, a))
            lab({'spoof': 'lenh_ao', 'layer': 'xep_lop', 'close': 'day_gia_dong_cua'}[kind], tk, [d], a)

    # --- Công bố thông tin và giao dịch trước tin ---
    disc = []
    for i, tk in enumerate(tks):
        for d in sorted(rng.choice(range(10, n_day - 3), 3, replace=False)):
            disc.append(dict(ticker=tk, day=int(d), title=rng.choice(['Nghị quyết HĐQT về chi trả cổ tức', 'Báo cáo tình hình quản trị', 'Thay đổi nhân sự kế toán trưởng', 'Giải trình biến động lợi nhuận']), material=False))
    for k in range(5):
        tk, d = tks[n_tk - 1 - k], int(rng.integers(14, n_day - 4))
        a = take(2)
        exec_name = f'{rng.choice(HO)} {rng.choice(DEM)} {rng.choice(TEN)}'
        acc.loc[acc.acc.isin(a), 'related'] = f'Người liên quan của {exec_name}, thành viên HĐQT {tk}'
        disc.append(dict(ticker=tk, day=d, title=f'{tk} công bố ký hợp đồng lớn, dự kiến tăng mạnh doanh thu', material=True))
        drift[(tk, d + 1)] = 0.06
        drift[(tk, d + 2)] = 0.04
        for b in range(1, K['insider_days'] + 1):
            put(tk, d - b, ('insider', a))
        lab('truoc_tin', tk, range(d - K['insider_days'], d), a)

    # --- Dòng lệnh ---
    orders, trades, daily = [], [], []
    oid = 0
    base = {tk: float(rng.uniform(12, 70)) for tk in tks}
    liq = {tk: int(rng.integers(55, 120)) for tk in tks}
    normal = [a for a in acc.acc if a not in mm]
    act = rng.pareto(1.6, len(normal)) + .15
    act /= act.sum()
    for d in range(n_day):
        for tk in tks:
            p0 = base[tk]
            r = float(np.clip(rng.normal(0, .011) + drift.get((tk, d), 0), -.068, .068))
            fair = lambda t: p0 * (1 + r * (t - OPEN) / (CLOSE - OPEN))
            day = []

            def add(t, a, side, price, qty, life=None):
                nonlocal oid
                t = float(np.clip(t, OPEN, CLOSE - 1))
                price = tick(float(np.clip(price, p0 * .93, p0 * 1.07)))
                day.append(dict(oid=oid, day=days[d], ticker=tk, t=round(t, 2), acc=a, side=side, price=price,
                                qty=int(max(1, round(qty / 100)) * 100), cancel_t=round(min(t + life, CLOSE), 2) if life else None, cancelled_at=None, filled=0))
                oid += 1

            for t in np.arange(OPEN, CLOSE, 900):
                a, b = rng.choice(mm, 2, replace=False)
                f = fair(t)
                add(t, a, 'B', f * .996, 3000, 900)
                add(t, b, 'S', f * 1.004, 3000, 900)
            n = rng.poisson(liq[tk])
            who = rng.choice(normal, n, p=act)
            for t, a in zip(rng.uniform(OPEN, CLOSE, n), who):
                s = 'B' if rng.random() < .5 else 'S'
                sg = 1 if s == 'B' else -1
                add(t, a, s, fair(t) * (1 + sg * rng.normal(.0005, .004)), rng.lognormal(6.4, .8), rng.exponential(2400) + 20 if rng.random() < .3 else None)
            for job in plant.get((tk, d), []):
                kind, a = job[0], job[1]
                if kind == 'group':
                    for w in rng.uniform(OPEN + 600, CLOSE - 1200, 4):
                        for m in a:
                            if rng.random() < .85:
                                t = w + rng.uniform(0, 150)
                                sg = 1 if job[2] == 'B' else -1
                                add(t, m, job[2], fair(t) * (1 + sg * .005), rng.lognormal(6.6, .4) * job[3])
                elif kind == 'wash':
                    for k2, w in enumerate(rng.uniform(OPEN + 600, CLOSE - 900, 10)):
                        x, y = (a if rng.random() < .5 else a[::-1])
                        q, p = rng.integers(10, 30) * 100, fair(w)
                        add(w, x, 'S', p, q, 30)
                        add(w + (K['wash_gap'] if k2 % 2 else 1.5), y, 'B', p, q, 30)
                elif kind in ('spoof', 'layer'):
                    for w in rng.uniform(OPEN + 600, CLOSE - 900, 5):
                        f = fair(w)
                        if kind == 'spoof':
                            add(w, a[0], 'B', f * .994, rng.integers(*K['spoof_q']) * 100, rng.uniform(*K['spoof_life']))
                        else:
                            life = rng.uniform(50, 110)
                            for lv in range(5):
                                q = rng.integers(*K['layer_q']) * 100
                                if lv < K['layer_lv']:
                                    add(w + lv, a[0], 'B', f * (.9945 - lv * .0025), q, life)
                        add(w + 12, a[0], 'S', f * .9965, 800)
                elif kind == 'close':
                    for k2, w in enumerate(np.linspace(CLOSE - 540, CLOSE - 20, 9)):
                        add(w, a[0], 'B', fair(w) * (1.008 + K['close_step'] * k2), K['close_q'])
                elif kind == 'insider':
                    for m in a:
                        for w in rng.uniform(OPEN, CLOSE - 60, 3):
                            add(w, m, 'B', fair(w) * 1.005, rng.integers(*K['insider_q']) * 100)
            tr = match(day)
            for x in tr:
                x.update(day=days[d], ticker=tk)
            orders += day
            trades += tr
            px = [x['price'] for x in tr]
            daily.append(dict(day=days[d], ticker=tk, ref=round(p0, 2), open=px[0], high=max(px), low=min(px), close=px[-1], volume=sum(x['qty'] for x in tr)))
            base[tk] = max(3.0, fair(CLOSE))
    for i, x in enumerate(disc):
        x.update(id=f'CB{i:04d}', day_ix=x['day'], day=days[x['day']], time='17:30')
    out = dict(orders=pd.DataFrame(orders), trades=pd.DataFrame(trades), daily=pd.DataFrame(daily), accounts=acc, groups=groups,
               labels=labels, disclosures=disc, days=days, tickers=tks, seed=seed)
    out['posts'] = _posts(rng, out)
    out['filings'] = _filings(rng, tks)
    return out


def _posts(rng, ds):
    days, posts = ds['days'], []
    normal = ['{tk} hôm nay thanh khoản ổn, theo dõi vùng giá này.', 'Ai còn giữ {tk} không, mình đang lưỡng lự.', 'Kết quả quý của {tk} cũng bình thường.',
              '{tk} chia cổ tức khi nào vậy mọi người?', 'Thị trường chung yếu, {tk} chịu ảnh hưởng.', 'Mình mua {tk} dài hạn, không lướt sóng.', 'Đồ thị {tk} đang đi ngang.']
    rumor = ['Tin nội bộ chắc chắn: {tk} sắp được đối tác nước ngoài thâu tóm giá gấp đôi, vào nhanh kẻo lỡ',
             'Nguồn tin riêng báo {tk} chuẩn bị ký hợp đồng nghìn tỷ, tuần sau công bố, cam kết x2',
             'Khẩn: lãnh đạo {tk} sắp bị bắt, bán ngay trước khi giảm sàn nhiều phiên']
    n = 0

    def add(d, tk, text, user, planted=None):
        nonlocal n
        posts.append(dict(id=f'BD{n:05d}', day=days[d], t=round(float(rng.uniform(7, 23)), 2), ticker=tk, user=user, text=text, likes=int(rng.poisson(4)), planted=planted))
        n += 1
    for d in range(len(days)):
        for tk in ds['tickers']:
            for _ in range(rng.poisson(1.6)):
                add(d, tk, str(rng.choice(normal)).format(tk=tk), f'user{rng.integers(1, 400)}')
    camp = [(l['ticker'], days.index(l['day_from'])) for l in ds['labels'] if l['kind'] == 'bom_xa']
    camp += [(str(rng.choice(ds['tickers'])), int(rng.integers(5, len(days) - 4))) for _ in range(5)]
    for c, (tk, d0) in enumerate(camp):
        base = rumor[c % 3].format(tk=tk)
        users = [f'moi{rng.integers(1000, 9999)}' for _ in range(6)]
        for k in range(14):
            w = base.split()
            if rng.random() < .7:
                w.insert(int(rng.integers(len(w))), str(rng.choice(['nhé', 'anh em', '!!!', 'thật', 'nha'])))
            add(min(d0 + int(rng.integers(0, 3)), len(days) - 1), tk, ' '.join(w), str(rng.choice(users)), f'CD{c:02d}')
    return posts


ITEMS = {'100': 'Tài sản ngắn hạn', '110': 'Tiền và tương đương tiền', '120': 'Đầu tư tài chính ngắn hạn', '130': 'Phải thu ngắn hạn', '140': 'Hàng tồn kho', '150': 'Tài sản ngắn hạn khác',
         '200': 'Tài sản dài hạn', '270': 'Tổng cộng tài sản', '300': 'Nợ phải trả', '310': 'Nợ ngắn hạn', '330': 'Nợ dài hạn', '400': 'Vốn chủ sở hữu', '440': 'Tổng cộng nguồn vốn',
         'DT': 'Doanh thu thuần', 'LN': 'Lợi nhuận sau thuế', 'CFO': 'Lưu chuyển tiền thuần từ kinh doanh'}


def _filings(rng, tks):
    out = []
    for i, tk in enumerate(tks):
        prev = None
        for q, end in (('Q2/2026', '2026-06-30'), ('Q3/2026', '2026-09-30')):
            a = [int(rng.integers(20, 400)) for _ in range(5)]
            v = dict(zip(['110', '120', '130', '140', '150'], a))
            v['100'] = sum(a)
            v['200'] = int(rng.integers(200, 1500))
            v['270'] = v['100'] + v['200']
            v['300'] = int(v['270'] * rng.uniform(.3, .65))
            v['310'] = int(v['300'] * rng.uniform(.5, .9))
            v['330'] = v['300'] - v['310']
            v['400'] = v['270'] - v['300']
            v['440'] = v['270']
            v['DT'] = int(rng.integers(100, 900)) if not prev else int(prev['DT'] * rng.uniform(.85, 1.2))
            v['LN'] = int(v['DT'] * rng.uniform(.04, .12))
            v['CFO'] = int(v['LN'] * rng.uniform(.6, 1.5))
            opening = dict(prev) if prev else None
            late, planted = int(rng.integers(5, 19)), []
            if q == 'Q3/2026':
                k = i % 10
                if k == 1: v['130'] += 45; planted.append('cong_doc')
                if k == 3: v['440'] -= 30; planted.append('can_doi')
                if k == 5: late = 41; planted.append('nop_cham')
                if k == 7: opening['270'] += 60; planted.append('so_dau_ky')
                if k == 8: v['LN'] = int(v['LN'] * 3.2); v['CFO'] = -abs(v['CFO']); planted.append('bat_thuong')
                if k == 9: v.pop('310'); planted.append('thieu_chi_tieu')
            out.append(dict(id=f'HS-{tk}-{q[:2]}', ticker=tk, period=q, period_end=end, submitted=(pd.Timestamp(end) + pd.Timedelta(days=late)).strftime('%Y-%m-%d'),
                            values={k: int(x) for k, x in v.items()}, opening=opening, planted=planted))
            prev = dict(v)
    return out
