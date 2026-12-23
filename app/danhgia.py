"""Đánh giá trên tập GIỮ KÍN: dữ liệu mô phỏng sinh bằng hạt giống khác hạt giống 2026 dùng để hiệu chỉnh.

- Ngưỡng được chốt trước (tham số đang áp dụng), rồi mới chạy trên tập giữ kín; màn Hiệu chỉnh không thấy tập này.
- Hai bộ: 'thuong' (cùng cách cài hành vi như tập hiệu chỉnh) và 'kho' (biến thể kín đáo hơn, bộ phát hiện chưa được chỉnh theo).
- Báo trung bình, độ lệch chuẩn (mẫu) và nhỏ nhất – lớn nhất qua các hạt giống.
Vẫn là dữ liệu do cùng một người viết sinh ra: số đo trung thực hơn, nhưng không thay được dữ liệu thật.
"""
import gc
import hashlib
import json
import os
import time
import numpy as np
from . import gen, detect as D, text as T

HAT = {'thuong': [7301, 7302, 7303, 7304, 7305], 'kho': [7401, 7402, 7403, 7404, 7405]}
# Hạt giống đã lộ: đã dùng để xem lỗi và sửa bộ phát hiện, nên không còn là tập giữ kín.
DA_DUNG = [dict(hat='7101–7105, 7201–7205', luc='23/12/2026', viec='Sửa lệnh ảo/xếp lớp, đẩy giá cuối phiên, trước công bố, ghép nhóm')]
PHIEN_BAN = 2      # tăng khi đổi bộ sinh hoặc bộ phát hiện để bỏ kết quả lưu cũ


def khoa(p):
    return hashlib.sha256(json.dumps([PHIEN_BAN, D.params(p), HAT], sort_keys=True).encode()).hexdigest()[:16]


def mot_lan(seed, kho, p):
    ds = gen.generate(seed, kho=kho)
    al, cl, _ = D.run(ds, p)
    T.filings_alerts(ds)      # gắn kết quả rà soát vào từng hồ sơ để đo
    rows = D.evaluate(ds, al) + [T.eval_rumor(ds, T.rumor(ds, D.params(p)['tin_don.min_posts'])), T.eval_filings(ds)]
    return dict(seed=seed, rows=rows, groups=D.eval_groups(ds, cl))


def _tk(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return dict(tb=round(float(np.mean(xs)), 3), dlc=round(float(np.std(xs, ddof=1)), 3) if len(xs) > 1 else 0.0, nn=round(min(xs), 3), ln=round(max(xs), 3), n=len(xs))


def tong_hop(lan):
    kinds = [r['kind'] for r in lan[0]['rows']]
    out = []
    for k in kinds:
        rs = [next(r for r in l['rows'] if r['kind'] == k) for l in lan]
        out.append(dict(kind=k, name=rs[0]['name'], planted=sum(r['planted'] for r in rs), found=sum(r['found'] for r in rs),
                        recall=_tk([r['recall'] for r in rs]), precision=_tk([r['precision'] for r in rs])))
    nh = {}
    for l in lan:
        for g in l['groups']:
            x = nh.setdefault(g['level'], dict(level=g['level'], n=0, found=0))
            x['n'] += g['n']
            x['found'] += g['found']
    return dict(rows=out, groups=list(nh.values()), seeds=[l['seed'] for l in lan])


def chay(p, thu_muc, bao=None):
    """Chạy đủ hai bộ, lưu kết quả theo khóa tham số. Trả về kết quả (đọc lại nếu đã có)."""
    f = os.path.join(thu_muc, f'giu_kin_{khoa(p)}.json') if thu_muc else None
    if f and os.path.exists(f):
        return json.load(open(f))
    t0, kq = time.time(), {}
    for bo, hat in HAT.items():
        lan = []
        for s in hat:
            lan.append(mot_lan(s, bo == 'kho', p))
            gc.collect()
            if bao:
                bao(sum(len(v) for v in HAT.values()), sum(len(v['seeds']) for v in kq.values()) + len(lan))
        kq[bo] = tong_hop(lan)
    kq.update(da_dung=DA_DUNG, khoa=khoa(p), params=D.params(p), luc=time.time(), giay=round(time.time() - t0), bien_the=dict(thuong=gen.THUONG, kho=gen.KHO))
    if f:
        tmp = f + '.tmp'
        json.dump(kq, open(tmp, 'w'), ensure_ascii=False)
        os.replace(tmp, f)
    return kq


if __name__ == '__main__':      # chạy riêng tiến trình, mức ưu tiên thấp, để không làm chậm ứng dụng
    import sys
    os.nice(10)
    p, d = json.loads(sys.argv[1]), sys.argv[2]
    tien_do = os.path.join(d, f'giu_kin_{khoa(p)}.tien_do')

    def bao(tong, xong):
        with open(tien_do, 'w') as f:
            f.write(f'{xong} {tong}')
    try:
        chay(p, d, bao)
    finally:
        if os.path.exists(tien_do):
            os.remove(tien_do)
