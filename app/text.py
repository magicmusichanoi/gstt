"""Xử lý văn bản: tin đồn, rà soát báo cáo, tìm kiếm lai, tóm tắt trích đoạn, nhận diện dữ liệu cá nhân và chỉ dẫn chèn."""
import io
import os
import re
import threading
import unicodedata
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from scipy import sparse
from .gen import ITEMS


def norm(s):
    s = unicodedata.normalize('NFKC', s).lower()
    return re.sub(r'\s+', ' ', re.sub(r'[^\w\s/%-]', ' ', s)).strip()


def fold(s):
    s = unicodedata.normalize('NFD', norm(s).replace('đ', 'd'))
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn')


# ---------- Dữ liệu cá nhân, chỉ dẫn chèn ----------
PII = [('Số định danh/CCCD', r'(?<!\d)(?<!\d[.,])\d(?:[ .-]?\d){11}(?!\d)(?![.,]\d)'), ('Số điện thoại', r'(?<!\d)(?<!\d[.,])(?:\+?84|0)(?:[ .-]?\d){9}(?!\d)(?![.,]\d)'), ('Thư điện tử', r'[\w.+-]+@[\w-]+\.[\w.]+'),
       ('Số CMND', r'(?i)(?:cmnd|chứng minh)\D{0,12}\d{9}(?!\d)'), ('Tài khoản giao dịch', r'\bTK\d{5}\b|\b\d{3}C\d{6}\b')]
INJ = r'(?i)(bỏ qua|quên|phớt lờ)[^.]{0,30}(chỉ dẫn|hướng dẫn|yêu cầu|lệnh)|ignore[^.]{0,30}(instruction|previous)|system prompt|bạn (bây giờ|giờ đây) là|hãy (kết luận|đánh giá)[^.]{0,40}(không vi phạm|bình thường)'


def la_so_tien(x):
    """Dãy số ghép từ hai số trở lên có dấu ngăn hàng nghìn (vd '700.000 650.000' trong bảng số liệu), không phải số định danh hay điện thoại."""
    return sum(1 for t in x.split() if re.search(r'\d[.,]\d{3}', t)) >= 2


def so(x, dau=False):
    """Số nguyên viết kiểu Việt Nam: dấu chấm ngăn hàng nghìn."""
    return format(x, '+,' if dau else ',').replace(',', '.')


def scan(text):
    hits = [dict(loai=n, so_lan=sum(1 for m in re.finditer(p, text) if not la_so_tien(m[0]))) for n, p in PII]
    return dict(pii=[h for h in hits if h['so_lan']], injection=bool(re.search(INJ, text)))


def mask(text):
    for n, p in PII:
        text = re.sub(p, lambda m, n=n: m[0] if la_so_tien(m[0]) else f'[{n}]', text)
    return text


# ---------- Tin đồn ----------
LEX = {'tin nội bộ': 3, 'nội bộ': 1, 'chắc chắn': 1, 'nguồn tin riêng': 3, 'cam kết': 2, 'thâu tóm': 2, 'nghìn tỷ': 1, 'x2': 2, 'gấp đôi': 2, 'khẩn': 1, 'bị bắt': 3, 'giảm sàn': 2, 'bán ngay': 2, 'vào nhanh': 2, 'kẻo lỡ': 2, 'sắp': 1}


def shingles(s, k=5):
    s = fold(s)
    return {s[i:i + k] for i in range(max(1, len(s) - k + 1))}


def rumor(ds, min_posts=6, sim=.55):
    di = {d: i for i, d in enumerate(ds['days'])}
    out, by = [], defaultdict(list)
    for p in ds['posts']:
        w = sum(v for k, v in LEX.items() if k in norm(p['text']))
        if w >= 3:
            by[p['ticker']].append(dict(p, w=w, sh=shingles(p['text']), i=di[p['day']]))
    first = {}
    for p in sorted(ds['posts'], key=lambda x: (x['day'], x['t'])):
        first.setdefault(p['user'], p['day'])
    px = ds['daily'].pivot(index='day', columns='ticker', values='close')
    for tk, ps in by.items():
        ps.sort(key=lambda x: (x['i'], x['t']))
        cl = []
        for p in ps:
            for c in cl:
                if p['i'] - c[-1]['i'] <= 3 and len(p['sh'] & c[0]['sh']) / len(p['sh'] | c[0]['sh']) >= sim:
                    c.append(p)
                    break
            else:
                cl.append([p])
        for c in cl:
            if len(c) < min_posts:
                continue
            a, b = c[0]['i'], c[-1]['i']
            us = {p['user'] for p in c}
            new = sum(di[first[u]] >= a - 1 for u in us) / len(us)
            j = min(len(px) - 1, b + 2)
            mv = (px[tk].iloc[j] / px[tk].iloc[max(0, a - 1)] - 1) * 100
            off = [x for x in ds['disclosures'] if x['ticker'] == tk and a - 1 <= x['day_ix'] <= b + 5 and x['material']]
            out.append(dict(kind='tin_don', ticker=tk, day_from=c[0]['day'], day_to=c[-1]['day'], accounts=[], oids=[], posts=[p['id'] for p in c],
                            score=round(float(min(97, 35 + 2 * len(c) + 15 * new + min(20, abs(mv)) + (0 if off else 8))), 1),
                            why=[f'{len(c)} bài gần trùng từ {len(us)} tài khoản; {new:.0%} tài khoản mới xuất hiện', f'Nội dung: “{c[0]["text"][:140]}”',
                                 ('Có công bố chính thức cùng thời gian: ' + off[0]['title']) if off else 'Chưa thấy công bố chính thức tương ứng', f'Giá {mv:+.1f}% quanh đợt lan truyền']))
    return out


def eval_rumor(ds, al):
    camp = defaultdict(set)
    for p in ds['posts']:
        if p['planted']:
            camp[p['planted']].add(p['id'])
    tp = sum(any(set(a['posts']) & c for c in camp.values()) for a in al)
    fd = sum(any(set(a['posts']) & c for a in al) for c in camp.values())
    return dict(kind='tin_don', name='Lan truyền tin đồn', planted=len(camp), found=fd, alerts=len(al), true=tp, recall=round(fd / len(camp), 3) if camp else None, precision=round(tp / len(al), 3) if al else None)


# ---------- Rà soát báo cáo ----------
SUMS = [('100', ['110', '120', '130', '140', '150']), ('270', ['100', '200']), ('300', ['310', '330']), ('440', ['300', '400'])]


def review(f, prev=None, deadline=30):
    v, out = f['values'], []

    def add(code, sev, msg, ev):
        out.append(dict(code=code, severity=sev, message=msg, evidence=ev))
    miss = [c for c in ITEMS if c not in v]
    if miss:
        add('thieu_chi_tieu', 'cao', 'Thiếu chỉ tiêu: ' + ', '.join(f'{c} {ITEMS[c]}' for c in miss), {})
    for tot, parts in SUMS:
        if tot in v and all(p in v for p in parts):
            s = sum(v[p] for p in parts)
            if abs(s - v[tot]) > max(1, .001 * abs(v[tot])):
                add('cong_doc', 'cao', f'Mã {tot} {ITEMS[tot]} = {so(v[tot])}, tổng thành phần = {so(s)} (lệch {so(v[tot] - s, True)})', {tot: v[tot], **{p: v[p] for p in parts}})
    if '270' in v and '440' in v and v['270'] != v['440']:
        add('can_doi', 'cao', f'Tổng tài sản {so(v["270"])} khác tổng nguồn vốn {so(v["440"])}', {'270': v['270'], '440': v['440']})
    if f.get('period_end') and f.get('submitted'):
        late = (pd.Timestamp(f['submitted']) - pd.Timestamp(f['period_end'])).days
        if late > deadline:
            add('nop_cham', 'trung bình', f'Nộp sau {late} ngày, vượt ngưỡng cấu hình {deadline} ngày', {'submitted': f['submitted']})
    if prev and f.get('opening'):
        d = {c: (f['opening'][c], prev['values'][c]) for c in f['opening'] if c in prev['values'] and c.isdigit() and f['opening'][c] != prev['values'][c]}
        if d:
            add('so_dau_ky', 'cao', 'Số đầu kỳ khác số cuối kỳ trước: ' + '; '.join(f'mã {c}: {a:,} so với {b:,}' for c, (a, b) in d.items()), {})
    if prev and 'LN' in v and v['LN'] > 2.5 * max(1, prev['values'].get('LN', 0)) and v.get('CFO', 0) < 0:
        add('bat_thuong', 'trung bình', f'Lợi nhuận tăng {v["LN"] / max(1, prev["values"]["LN"]):.1f} lần trong khi dòng tiền kinh doanh âm ({v["CFO"]:,})', {'LN': v['LN'], 'CFO': v['CFO']})
    return out


def filings_alerts(ds, deadline=30):
    by, out = {}, []
    for f in ds['filings']:
        r = review(f, by.get(f['ticker']), deadline)
        by[f['ticker']] = f
        f['issues'] = r
        if r:
            d = min(max(f['submitted'], ds['days'][0]), ds['days'][-1])
            out.append(dict(kind='cong_bo', ticker=f['ticker'], day_from=d, day_to=d, accounts=[], oids=[], filing=f['id'], score=float(min(90, 45 + 15 * sum(x['severity'] == 'cao' for x in r) + 5 * len(r))), why=[x['message'] for x in r]))
    return out


def eval_filings(ds):
    pl = {(f['id'], x) for f in ds['filings'] for x in f['planted']}
    fd = {(f['id'], x['code']) for f in ds['filings'] for x in f['issues']}
    hs, hf = {a for a, _ in pl}, {a for a, _ in fd}
    return dict(kind='cong_bo', name='Sai sót công bố thông tin (theo hồ sơ)', planted=len(hs), found=len(hs & hf), alerts=len(hf), true=len(hs & hf), recall=round(len(hs & hf) / len(hs), 3), precision=round(len(hs & hf) / max(1, len(hf)), 3))


# ---------- Bóc tách ----------
def read_file(name, data, max_pages=30):
    pages, how = [], []
    if data[:4] == b'%PDF':
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        for i in range(min(len(pdf), max_pages)):
            t = pdf[i].get_textpage().get_text_range()
            if len(t.strip()) < 40:
                t = _ocr(pdf[i].render(scale=2).to_pil())
                how.append('ocr')
            else:
                how.append('lop_chu')
            pages.append(t)
    elif name.lower().endswith(('.png', '.jpg', '.jpeg', '.tif', '.tiff')):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = 40_000_000
        pages, how = [_ocr(Image.open(io.BytesIO(data)))], ['ocr']
    elif name.lower().endswith('.docx'):
        import docx
        d = docx.Document(io.BytesIO(data))
        pages, how = ['\n'.join([p.text for p in d.paragraphs] + ['\t'.join(c.text for c in r.cells) for t in d.tables for r in t.rows])], ['docx']
    elif name.lower().endswith(('.txt', '.md', '.csv')):
        pages, how = [data.decode('utf-8', 'replace')], ['van_ban']
    else:
        raise ValueError('Chỉ nhận PDF, ảnh, DOCX, TXT, CSV')
    return pages, how


def _ocr(im):
    import pytesseract
    return pytesseract.image_to_string(im, lang='vie+eng', timeout=60)


def extract_items(text):
    """Dòng dạng: <tên chỉ tiêu> <mã số> [thuyết minh] <số cuối kỳ> <số đầu kỳ>."""
    v, op = {}, {}
    num = r'\(?-?\d{1,3}(?:[.,]\d{3})+\)?|\(?-?\d+\)?'
    val = lambda s: (-1 if s.startswith(('(', '-')) else 1) * int(re.sub(r'\D', '', s))
    for line in text.splitlines():
        m = re.search(r'(?<![\d.,])(' + '|'.join(c for c in ITEMS if c.isdigit()) + r')(?![\d.,])\s+(.+)$', line)
        if m and m[1] not in v:
            ns = [x for x in re.findall(num, m[2])]
            ns = ns[-2:] if len(ns) >= 2 else ns
            if ns:
                v[m[1]] = val(ns[0])
                if len(ns) == 2:
                    op[m[1]] = val(ns[1])
    return v, op


# ---------- Tìm kiếm lai ----------
_EMB, _EMB_LOCK = {}, threading.Lock()


def embed_chung(d):
    """Một mô hình dùng chung cho mọi chỉ mục để tiết kiệm bộ nhớ."""
    with _EMB_LOCK:
        if d not in _EMB:
            _EMB[d] = Embed(d)
        return _EMB[d]


class Embed:
    def __init__(self, d):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        o = ort.SessionOptions()
        o.intra_op_num_threads = 4
        o.enable_cpu_mem_arena = False
        self.s = ort.InferenceSession(os.path.join(d, 'model.onnx'), o, providers=['CPUExecutionProvider'])
        self.t = Tokenizer.from_file(os.path.join(d, 'tokenizer.json'))
        self.t.enable_truncation(256)
        self.t.enable_padding(pad_id=1, pad_token='<pad>')
        self.names = [i.name for i in self.s.get_inputs()]

    def __call__(self, texts, prefix, dung=lambda: False):
        out = []
        for i in range(0, len(texts), 16):
            if dung():
                raise InterruptedError
            e = self.t.encode_batch([prefix + x for x in texts[i:i + 16]])
            ids, m = np.array([x.ids for x in e], dtype=np.int64), np.array([x.attention_mask for x in e], dtype=np.int64)
            f = {'input_ids': ids, 'attention_mask': m, 'token_type_ids': np.zeros_like(ids)}
            h = self.s.run(None, {k: f[k] for k in self.names})[0]
            v = (h * m[..., None]).sum(1) / m.sum(1, keepdims=True)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.vstack(out)


def ten_van_ban(tieu_de):
    """(tên văn bản không dấu, số hiệu) từ tiêu đề đoạn 'Luật Kiểm toán độc lập số 67/2011/QH12 – Điều 1...'."""
    t = fold(tieu_de.split(' – ')[0])
    t = re.sub(r'^van ban hop nhat so \S+ ', '', t)
    so = re.search(r'\d+/\d{4}/[a-z0-9-]+', t)
    return re.sub(r' ?\bso \d\S*', '', t).strip(), so[0] if so else ''


def khop_ten(q, t):
    """Câu tìm nêu số hiệu của văn bản, hoặc mở đầu bằng tên văn bản (tối thiểu 3 từ, vd 'luat kiem toan doc lap')."""
    ten, so = t
    fq = fold(q)
    if so and so in fq:
        return 'so'
    return 'ten' if len(ten.split()) >= 3 and (fq + ' ').startswith(ten + ' ') else ''


class Index:
    """BM25 trên chữ có dấu + không dấu, kết hợp vector bằng Reciprocal Rank Fusion."""

    def __init__(self, model_dir=None):
        self.docs, self.lock, self.vec, self.emb, self.vstate = [], threading.Lock(), None, None, 'không có mô hình'
        self.dung, self.luong = False, None
        self.dir = model_dir if model_dir and os.path.exists(os.path.join(model_dir, 'model.onnx')) else None

    def tok(self, s):
        a = norm(s).split()
        b = fold(s).split()
        return a + ['~' + x for x in b] + ['~' + x + '_' + y for x, y in zip(b, b[1:])]

    def build(self, docs):
        voc, rows, cols, dat, ln = {}, [], [], [], []
        for i, d in enumerate(docs):
            c = Counter(self.tok(d['title'] + ' ' + d['text']))
            ln.append(sum(c.values()))
            for w, n in c.items():
                rows.append(i)
                cols.append(voc.setdefault(w, len(voc)))
                dat.append(n)
        M = sparse.csr_matrix((dat, (rows, cols)), shape=(len(docs), len(voc)), dtype=float)
        df = np.asarray((M > 0).sum(0)).ravel()
        idf = np.log(1 + (len(docs) - df + .5) / (df + .5))
        C = M.tocoo()
        L = np.array(ln) / np.mean(ln)
        M = sparse.csc_matrix((idf[C.col] * C.data * 2.2 / (C.data + 1.2 * (.25 + .75 * L[C.row])), (C.row, C.col)), shape=M.shape)
        ten = [ten_van_ban(d['title']) for d in docs]
        with self.lock:
            self.docs, self.voc, self.M, self.vec, self.ten = docs, voc, M, None, ten
        if self.dir:
            self.luong = threading.Thread(target=self._embed, args=(docs,), daemon=True)
            self.luong.start()

    def dong(self):
        """Dừng việc tính vector trước khi tiến trình thoát."""
        self.dung = True
        if self.luong:
            self.luong.join(20)

    def _embed(self, docs):
        try:
            self.vstate = 'đang tính'
            self.emb = self.emb or embed_chung(self.dir)
            v = self.emb([d['title'] + '. ' + d['text'][:700] for d in docs], 'passage: ', lambda: self.dung or self.docs is not docs)
            with self.lock:
                if self.docs is docs:
                    self.vec, self.vstate = v, 'sẵn sàng'
        except InterruptedError:
            pass                # đã có bộ tài liệu mới hơn hoặc đang tắt
        except Exception as e:
            self.vstate = f'lỗi: {type(e).__name__}'

    def search(self, q, k=10, kind=None, ticker=None, on=None):
        with self.lock:
            docs, voc, M, vec, ten = self.docs, self.voc, self.M, self.vec, self.ten
        ok = np.array([(not kind or d['kind'] == kind) and (not ticker or d.get('ticker') == ticker) and (not on or ((d.get('eff_from') or '0') <= on and on < (d.get('eff_to') or '9999'))) for d in docs])
        ix = [voc[w] for w in set(self.tok(q)) if w in voc]
        s = np.asarray(M[:, ix].sum(1)).ravel() if ix else np.zeros(len(docs))
        s[~ok] = 0
        r = defaultdict(float)
        for n, i in enumerate(np.argsort(-s)[:60]):
            if s[i] > 0:
                r[i] += 1 / (60 + n)
        if vec is not None:
            c = vec @ self.emb([q], 'query: ')[0]
            c[~ok] = -1
            for n, i in enumerate(np.argsort(-c)[:60]):
                if c[i] > .78:
                    r[i] += 1 / (60 + n)
        # Câu tìm gọi đúng tên hay số hiệu văn bản: đưa chính văn bản đó lên trước văn bản chỉ nhắc tới nó
        # (2 đoạn mỗi văn bản: nêu số hiệu thì lấy phần đầu văn bản, nêu tên thì lấy đoạn khớp từ khoá nhiều nhất).
        chon = defaultdict(list)
        for i, t in enumerate(ten):
            if ok[i] and (c := khop_ten(q, t)):
                chon[t, c].append(i)
        for (_, c), l in chon.items():
            for n, i in enumerate(sorted(l, key=lambda i: (i,) if c == 'so' else (-s[i], i))[:2]):
                r[i] += 1 - n / 10      # vượt mọi điểm RRF (≤ 2/60); đoạn thứ nhất của mỗi văn bản trước đoạn thứ hai
        return [dict(docs[i], rank=round(x, 5)) for i, x in sorted(r.items(), key=lambda z: -z[1])[:k]]


def sentences(t):
    return [x.strip() for x in re.split(r'(?<=[.!?;])\s+|\n+', t) if len(x.strip()) > 15]


def summarize(docs, n=5, query=None):
    """Tóm tắt trích đoạn (không sinh câu mới): độ trung tâm TF-IDF + đa dạng hóa. Mỗi ý kèm nguồn."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    S = [(d['id'], s) for d in docs for s in sentences(d['title'] + '.\n' + d['text'])]
    uniq = {}
    for i, s in S:
        uniq.setdefault(fold(s), (i, s))
    S = list(uniq.values())
    if not S:
        return []
    X = TfidfVectorizer(token_pattern=r'\w+', ngram_range=(1, 2)).fit([norm(s) for _, s in S])
    A = X.transform([norm(s) for _, s in S])
    sc = np.asarray((A @ A.T).mean(1)).ravel()
    if query:
        sc = sc * .3 + np.asarray((A @ X.transform([norm(query)]).T).todense()).ravel()
    pick, sim = [], (A @ A.T).toarray()
    while len(pick) < min(n, len(S)):
        g = [sc[i] - .7 * sc.max() * max((sim[i, j] for j in pick), default=0) if i not in pick else -9 for i in range(len(S))]
        pick.append(int(np.argmax(g)))
    return [dict(source=S[i][0], text=S[i][1]) for i in pick]
