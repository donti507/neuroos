FROM python:3.12-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml requirements.lock.txt ./
COPY src ./src
COPY references/bump_loss_cases.json ./references/bump_loss_cases.json
COPY references/connectometwin_public ./references/connectometwin_public

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.lock.txt \
    && pip install --no-cache-dir -e . --no-deps

ARG CHESSFLY_COMMIT=c33db9f6fe3d672c89af2d3ddad84c3dc15b976e
RUN git init references/chessfly \
    && git -C references/chessfly remote add origin https://github.com/donti507/chessfly.git \
    && git -C references/chessfly fetch --depth 1 origin "${CHESSFLY_COMMIT}" \
    && git -C references/chessfly checkout FETCH_HEAD \
    && mkdir -p /out

ENV PYTHONPATH=/app/src
ARG GIT_COMMIT=unknown
ENV NEUROOS_COMMIT=$GIT_COMMIT

CMD ["neuroos", "report", "--source", "mcns|neuron|0|0.5", "--target", "fafb", "--out", "/out"]
