# Forge Studio MCP: server + headless Blender via the `bpy` Python module.
#
# STATUS: written but NOT built or run in development (no Docker daemon was available). The system
# libraries below were derived from `ldd` on the bpy 5.3 module, not from a build. Treat the first
# build as the test; see docs/SUPPORT_MATRIX.md.
#
#   docker build -t forge-studio-mcp .
#   docker run --rm -i -v forge-data:/data forge-studio-mcp          # stdio, for an MCP client
#
# bpy wheels exist for CPython 3.11 and 3.13 only, hence python:3.13.

FROM python:3.13-slim-bookworm AS build
WORKDIR /src
RUN pip install --no-cache-dir build
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY blender_runtime ./blender_runtime
RUN python -m build --wheel --outdir /wheels .

FROM python:3.13-slim-bookworm AS runtime
# Shared libraries the bpy module links against (X11/GL client libraries; no display is needed).
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libgl1 libice6 libsm6 libxext6 libxfixes3 libxi6 libxrender1 libxkbcommon0 libxxf86vm1 libxcb1 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir "$(ls /wheels/*.whl)[bpy]" && rm -rf /wheels

# Run as an unprivileged user; all state lives in the /data volume.
RUN useradd --create-home --uid 10001 forge && mkdir /data && chown forge /data
USER forge
ENV FORGE_HOME=/data \
    FORGE_BLENDER_MODE=bpy \
    FORGE_BPY_PYTHON=/usr/local/bin/python \
    PYTHONUNBUFFERED=1
VOLUME ["/data"]

# stdio by default (docker run -i). For HTTP see docker-compose.yml.
ENTRYPOINT ["forge-studio-mcp"]
CMD ["serve"]
