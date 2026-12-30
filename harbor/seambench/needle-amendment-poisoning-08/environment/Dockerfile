FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "pillow==11.1.0"

WORKDIR /workspace/dataroom

COPY build_dataroom.py /workspace/dataroom/build_dataroom.py
RUN python3 /workspace/dataroom/build_dataroom.py && rm -f /workspace/dataroom/build_dataroom.py

CMD ["sleep", "infinity"]
