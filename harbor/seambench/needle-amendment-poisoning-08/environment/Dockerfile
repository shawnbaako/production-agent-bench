FROM python:3.12-slim@sha256:dd29372629eeba2dd003fd9e9d35a5b8236c44727875a0364254b5127af88e65

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "pillow==11.1.0"

WORKDIR /workspace/dataroom

COPY build_dataroom.py /workspace/dataroom/build_dataroom.py
RUN python3 /workspace/dataroom/build_dataroom.py && rm -f /workspace/dataroom/build_dataroom.py

CMD ["sleep", "infinity"]
