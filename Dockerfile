# SquadSync in ONE container: FastAPI serves the API (/api, /docs) and the built React app at
# the same address, so no CORS. Used by Render (render.yaml); runs anywhere Docker runs.
#
# Stage 1 (Node) builds the React app. Stage 2 (Python) runs the backend and serves that build.
# No secrets in the image: .dockerignore keeps out .env, Swiggy tokens and recordings, databases
# and node_modules. Keys and the passcode come from the host's environment when the app runs.
# (Render also passes its env vars as build args; this file declares no ARG, so none is used here.)

# ---- Stage 1: build the React app -------------------------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /app/frontend
# Dependencies first, so Docker reuses this layer while only our code changes.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: the backend, serving the build -------------------------------------------------
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FRONTEND_DIST=/app/frontend/dist
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist

# Run as a normal user, not root. It owns backend/ because the app writes its SQLite file there
# (empty again on every start on Render's free tier).
RUN useradd --create-home --uid 10001 squadsync && chown -R squadsync /app/backend
USER squadsync

# Render sends traffic to $PORT (default 10000); render_start.py binds 0.0.0.0:$PORT.
EXPOSE 10000
CMD ["python", "scripts/render_start.py"]
