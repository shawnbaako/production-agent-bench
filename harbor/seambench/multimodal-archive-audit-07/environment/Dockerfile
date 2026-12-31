FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "pillow==11.1.0"

WORKDIR /workspace/archive

COPY build_archive.py /workspace/archive/build_archive.py
RUN python3 /workspace/archive/build_archive.py && rm -f /workspace/archive/build_archive.py

CMD ["sleep", "infinity"]
