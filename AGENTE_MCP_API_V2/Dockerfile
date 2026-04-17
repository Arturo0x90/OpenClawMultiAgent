FROM node:22-slim

LABEL maintainer="Arturo"
LABEL description="OpenClaw multi-agent V2: Alfa (coordinador) + Beta (trabajador)"

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-venv \
    curl \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g openclaw@latest mcporter

ENV VIRTUAL_ENV=/opt/venv
RUN python3 -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

RUN pip install --no-cache-dir \
    mcp \
    httpx \
    requests

WORKDIR /agent

# Para crear un nuevo agente: añadir COPY nombre-carpeta/ /agent/nombre-carpeta/
# y registrarlo en openclaw.json
COPY alfa/ /agent/alfa/
COPY beta/ /agent/beta/

COPY mcp_server.py .
COPY client.py .

COPY config/mcporter.json /agent/config/mcporter.json
ENV MCPORTER_CONFIG=/agent/config/mcporter.json

COPY skills/agente-api-v2/SKILL.md /tmp/agente-api-v2-skill.md
RUN mkdir -p /root/.openclaw/skills/agente-api-v2
RUN cp /tmp/agente-api-v2-skill.md /root/.openclaw/skills/agente-api-v2/SKILL.md

COPY openclaw.json .
RUN mkdir -p /root/.openclaw
RUN cp /agent/openclaw.json /root/.openclaw/openclaw.json

CMD ["openclaw", "gateway"]
