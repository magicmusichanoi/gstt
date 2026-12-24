"""Khách HTTP lịch sự: danh sách máy chủ cho phép, robots.txt, giãn nhịp, trần số lời gọi và dung lượng."""
import os
import ssl
import time
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
import certifi
import httpx

UA = 'gstt-mo/1.1 (research prototype)'
MAXB = 8 * 1024 * 1024


class Dung(Exception):
    """Dừng nguồn này, giữ dữ liệu cũ."""


class LoiTrang(Dung):
    """Một trang trả mã lỗi; nguồn có danh sách trang có thể bỏ qua trang đó."""


def ctx():
    c = ssl.create_default_context(cafile=certifi.where())
    # www.hnx.vn không gửi chứng chỉ trung gian; bổ sung bản lấy từ GlobalSign, vẫn xác minh tới CA gốc.
    c.load_verify_locations(os.path.join(os.path.dirname(__file__), 'globalsign-ev-2025.pem'))
    return c


class Khach:
    def __init__(self, hosts, tran=60, nhip=1.2, transport=None):
        self.hosts, self.tran, self.nhip = set(hosts), tran, max(1.0, nhip) if transport is None else 0
        self.c = httpx.Client(headers={'User-Agent': UA}, timeout=30, follow_redirects=False, transport=transport, verify=ctx())
        self.goi, self.byte, self.cuoi, self.rb = 0, 0, 0.0, {}
        self.canh_bao, self.bo_qua = [], []      # ghi vào lượt nạp; trang bỏ qua vẫn tính là đã xem

    def _raw(self, url):
        for _ in range(6):
            p = urlsplit(url)
            if p.scheme != 'https' or p.hostname not in self.hosts:
                raise Dung(f'Địa chỉ ngoài danh sách cho phép: {p.hostname}')
            if self.goi >= self.tran:
                raise Dung(f'Chạm trần {self.tran} lời gọi')
            time.sleep(max(0, self.cuoi + self.nhip - time.time()))
            self.goi += 1
            try:
                with self.c.stream('GET', url) as r:
                    b = b''
                    for x in r.iter_bytes():
                        b += x
                        if len(b) > MAXB:
                            raise LoiTrang('Phản hồi vượt 8 MB')      # bỏ qua trang này, không dừng cả lượt
            except httpx.HTTPError as e:
                raise Dung(f'Không kết nối được {p.hostname}: {type(e).__name__}')
            finally:
                self.cuoi = time.time()
            self.byte += len(b)
            if r.is_redirect:
                url = urljoin(url, r.headers['location'])
                continue
            return r.status_code, b, r.headers.get('content-type', '')
        raise Dung('Chuyển hướng quá nhiều lần')

    def robots(self, host):
        if host not in self.rb:
            st, b, ct = self._raw(f'https://{host}/robots.txt')
            rp = RobotFileParser()
            if st == 200 and 'html' not in ct:
                rp.parse(b.decode('utf-8', 'replace').splitlines())
            elif st in (401, 403) or st >= 500:
                raise Dung(f'{host}/robots.txt trả {st}')
            else:
                rp.parse([])        # không có robots.txt
            self.rb[host] = rp
        return self.rb[host]

    def get(self, url):
        if not self.robots(urlsplit(url).hostname).can_fetch(UA, url):
            raise Dung(f'robots.txt không cho phép: {urlsplit(url).path}')
        st, b, _ = self._raw(url)
        if st != 200:
            raise LoiTrang(f'{urlsplit(url).hostname} trả {st}')
        return b.decode('utf-8-sig', 'replace')
