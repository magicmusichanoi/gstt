"""Bộ nối dữ liệu công khai. Chỉ tiến trình nạp (app.nap) nhập mô-đun này."""
from . import gia, hnx, hose_tin, ubcknn, vbpl

NGUON = {m.MA: m for m in (vbpl, ubcknn, hnx, hose_tin, gia)}
