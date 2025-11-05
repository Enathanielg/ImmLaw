# US Immigration Law Updates Platform

This repository provides the foundation for a modernized immigration law updates platform with a FastAPI backend, a Next.js dashboard, and Docker-based local development.

## Getting Started

1. **Copy the environment template**
   ```bash
   cd infra
   cp dev.env.example dev.env
   ```

2. **Launch the stack**
   ```bash
   docker compose up --build
   ```

   The services include:
   - PostgreSQL (`localhost:5432`)
   - Redis (`localhost:6379`)
   - FastAPI (`http://localhost:8000`)
   - Next.js dashboard (`http://localhost:3000`)

3. **Manual refresh**
   - Visit `http://localhost:3000` and use the “Manual Refresh” button.
   - The backend queues a refresh job and ingests the latest Federal Register entries for DHS, DOJ, and State Department immigration notices.

## Architecture Overview

- **Backend (`apps/api`)**
  - FastAPI service exposing `/health`, `/updates`, and `/refresh` endpoints.
  - PostgreSQL persistence for normalized immigration update entries.
  - Redis-backed job queue and worker process with a 12-hour development cron.
  - Federal Register adapter fetching rules, proposed rules, and notices with direct source links.

- **Frontend (`apps/web`)**
  - Next.js App Router client rendering non-RSS styled cards.
  - Manual refresh trigger with optimistic timestamp updates.
  - Source-first card layout emphasizing readable summaries and canonical links.

- **Infrastructure (`infra`)**
  - Docker Compose for Postgres, Redis, API, worker, and web frontend.
  - Environment variables configured via `dev.env`.

## Next Steps

This scaffold corresponds to the first milestone of the new build plan and includes a working Federal Register ingestion path. Upcoming milestones will layer in additional adapters (USCIS, BIA, EOIR), AI-powered context, bookmarking, collections, and exports.
