FROM python:3.10.12-slim-bookworm AS builder

ARG TARGETPLATFORM

WORKDIR /app
COPY requirements.txt .

# Build all wheels (including the compiled FUSE one) so the runtime image
# needs no compiler or FUSE headers.
RUN apt-get update && \
    apt-get install -y --no-install-recommends git pkg-config libfuse-dev gcc make && \
    rm -rf /var/lib/apt/lists/* && \
    pip wheel --no-cache-dir --wheel-dir /wheels $(grep -v "fuse\|git+" requirements.txt) && \
    case "$TARGETPLATFORM" in \
        "linux/amd64"|"linux/arm64") \
            pip wheel --no-cache-dir --wheel-dir /wheels fuse-python==1.0.9 \
            ;; \
        "linux/arm/v7"|"linux/arm/v8") \
            pip wheel --no-cache-dir --wheel-dir /wheels git+https://github.com/libfuse/python-fuse@a29837b5797edaf283e0209d6167a477c59f9ee9 \
            ;; \
        *) \
            echo "Unsupported platform: $TARGETPLATFORM" && exit 1 \
            ;; \
    esac

FROM python:3.10.12-slim-bookworm

# git is needed at runtime by GitPython (version check); libfuse2 by the FUSE mount.
RUN apt-get update && \
    apt-get install -y --no-install-recommends git libfuse2 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir $(ls /wheels/*.whl) && rm -rf /wheels

COPY . .

ENV TORBOX_API_KEY=
ENV MOUNT_METHOD=strm
ENV MOUNT_PATH=/torbox

CMD ["python", "main.py"]
