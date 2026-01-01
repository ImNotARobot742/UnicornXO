# Docker & Docker Compose

This project includes Dockerfiles and a docker-compose configuration for local development.

Services:
- backend: FastAPI app served by Uvicorn on port 8000
- frontend: Flutter web compiled and served by nginx on port 5000
- db: Postgres for optional persistence

Quick start (requires Docker & Docker Compose):

1) Build and start all services

   docker compose up --build

2) Backend API will be available at http://localhost:8000
3) Frontend (web) will be available at http://localhost:5000

Notes:
- Database credentials are set for local development in `docker-compose.yml` (user: `postgres`, password: `password`). Change for production.
- To publish backend to Render, use the `backend/Dockerfile` (Render can build this Dockerfile directly).
- For the frontend, Render can host the built static files or you can use the `frontend/Dockerfile` to deploy a static site container.
