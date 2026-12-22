"""Kiểm mã băm gói giao diện (echarts, IBM Plex) rồi chép tệp cần dùng."""
import base64
import hashlib
import os
import sys
import tarfile
PK = {'e': ('q0yaFPggC9FUdsWH4blavRWFmxdrIodbkoKNAjJudAI6CA9gNPxHtV2RcZNEepZVlk4yvBYkOkbk6HIVpIyHZA==', ['dist/echarts.min.js', 'LICENSE']),
      'f0': ('hoPG0UApEs3Ih291ylTaf0nRsX8XJOC6xixDJrjyycEUtsNaEG7u4d2YSljBtxfeMtyBJYITGZXq2ssa1J4nQA==', ['files/ibm-plex-sans-latin-400-normal.woff2', 'files/ibm-plex-sans-latin-600-normal.woff2', 'files/ibm-plex-sans-latin-ext-400-normal.woff2', 'files/ibm-plex-sans-latin-ext-600-normal.woff2', 'files/ibm-plex-sans-vietnamese-400-normal.woff2', 'files/ibm-plex-sans-vietnamese-600-normal.woff2', 'LICENSE']),
      'f1': ('FTiS2Eikv25AeMo5qslJhEAV4VWzREQE37VzgXCd3ekccNCGaegEhJdj+rPTvAIxNbshImF1GzOcLFQR9d6T/w==', ['files/ibm-plex-mono-latin-400-normal.woff2', 'files/ibm-plex-mono-latin-600-normal.woff2', 'files/ibm-plex-mono-latin-ext-400-normal.woff2', 'files/ibm-plex-mono-latin-ext-600-normal.woff2', 'files/ibm-plex-mono-vietnamese-400-normal.woff2', 'files/ibm-plex-mono-vietnamese-600-normal.woff2', 'LICENSE'])}
src, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)
for k, (h, files) in PK.items():
    p = f"{src}/{k}.tgz"
    assert base64.b64encode(hashlib.sha512(open(p, "rb").read()).digest()).decode() == h, p
    with tarfile.open(p) as t:
        for f in files:
            n = f"{k}-LICENSE" if f == "LICENSE" else os.path.basename(f)
            open(f"{out}/{n}", "wb").write(t.extractfile("package/" + f).read())
