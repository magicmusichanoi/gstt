FROM python:3.12-slim AS base
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
ARG E5=614241f622f53c4eeff9890bdc4f31cfecc418b3
ADD https://huggingface.co/intfloat/multilingual-e5-small/resolve/${E5}/onnx/model.onnx /models/model.onnx
ADD https://huggingface.co/intfloat/multilingual-e5-small/resolve/${E5}/onnx/tokenizer.json /models/tokenizer.json
ADD https://registry.npmjs.org/echarts/-/echarts-6.1.0.tgz /tmp/e.tgz
ADD https://registry.npmjs.org/@fontsource/ibm-plex-sans/-/ibm-plex-sans-5.3.1.tgz /tmp/f0.tgz
ADD https://registry.npmjs.org/@fontsource/ibm-plex-mono/-/ibm-plex-mono-5.3.2.tgz /tmp/f1.tgz
COPY scripts/vendor.py /tmp/vendor.py
COPY app app
RUN python /tmp/vendor.py /tmp app/static/vendor && rm -f /tmp/*.tgz /tmp/vendor.py \
 && chmod -R a+rX /models app && useradd -u 1000 gstt
ENV DATA_DIR=/data EMBED_DIR=/models PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=4 TZ=Asia/Ho_Chi_Minh
FROM base AS test
RUN pip install --no-cache-dir pytest==9.0.2
COPY tests tests
CMD ["python","-m","pytest","-q","tests","-p","no:cacheprovider"]
FROM base AS run
USER 1000
EXPOSE 8000
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--workers","1","--no-server-header"]
