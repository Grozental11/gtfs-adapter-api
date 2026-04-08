# 🚌 GTFS Israel — Public Transit API

> A self-hostable REST API adapter for the **Israel Ministry of Transport (MOT)** GTFS public-transportation data.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-green.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](https://www.docker.com/)

---

## ✨ Features

- **Stop Search** — by name, code, or GPS coordinates (nearby radius)
- **Route Lookup** — by line number, agency, or stops served
- **Live Schedules** — upcoming arrivals at any stop for a given date/time
- **Auto-Refresh** — downloads and parses the latest MOT GTFS feed on boot
- **Zero-Config Deploy** — single `docker compose up` brings up the API + Redis cache
- **Fully Tested** — unit, service, and API integration tests

## 🏗 Architecture

```
┌──────────────────────────────────────────────────┐
│  FastAPI Application                              │
│  ┌────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │ Router │→ │ Service  │→ │   Repository     │  │
│  │ (API)  │  │ (Logic)  │  │ (Data Access)    │  │
│  └────────┘  └──────────┘  └──────────────────┘  │
│       ↕              ↕              ↕             │
│    Pydantic       Redis          SQLite           │
│    Models         Cache          Database          │
└──────────────────────────────────────────────────┘
```

| Layer        | Responsibility                          |
| ------------ | --------------------------------------- |
| Routers      | HTTP endpoint definitions (thin)        |
| Services     | Business logic, caching, model mapping  |
| Repositories | SQL queries, data access patterns        |
| Models       | Domain (Pydantic) + DB (SQLAlchemy)     |

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/<your-user>/GTFS_ISR.git
cd GTFS_ISR/gtfs-adapter-api

# 2. Copy the example env file
cp .env.example .env

# 3. Start the stack
docker compose up --build
```

On first boot the service will:

1. Download the GTFS feed from MOT (~60 MB)
2. Parse and load it into SQLite (~2–5 min)
3. Start serving at **http://localhost:8080**

Open the interactive API docs at **http://localhost:8080/docs**.

## 📡 API Overview

### Stops

| Method | Endpoint                   | Description                      |
| ------ | -------------------------- | -------------------------------- |
| GET    | `/api/v1/stops`            | Search stops (`q`, `lat`, `lon`, `radius_km`) |
| GET    | `/api/v1/stops/nearby`     | Nearby stops with distance       |
| GET    | `/api/v1/stops/{id}`       | Single stop details              |
| GET    | `/api/v1/stops/{id}/routes` | All lines at this stop          |
| GET    | `/api/v1/stops/{id}/arrivals` | Upcoming arrivals             |

### Routes

| Method | Endpoint                      | Description                     |
| ------ | ----------------------------- | ------------------------------- |
| GET    | `/api/v1/routes`              | Search routes (`q`, `agency_id`) |
| GET    | `/api/v1/routes/{id}`         | Route details                   |
| GET    | `/api/v1/routes/{id}/stops`   | Ordered stops on route          |
| GET    | `/api/v1/routes/{id}/schedule` | Full schedule for a date       |

### Schedules

| Method | Endpoint                        | Description                    |
| ------ | ------------------------------- | ------------------------------ |
| GET    | `/api/v1/schedules/trip/{id}`   | Stop times for a trip          |
| GET    | `/api/v1/schedules/arrivals`    | Batch arrivals at multiple stops |

### System

| Method | Endpoint       | Description      |
| ------ | -------------- | ---------------- |
| GET    | `/health`      | Health check     |
| GET    | `/api/v1/info` | Dataset metadata |

## ⚙️ Configuration

All settings are read from environment variables (or `.env`):

| Variable            | Default                            | Description               |
| ------------------- | ---------------------------------- | ------------------------- |
| `APP_PORT`          | `8080`                             | API port                  |
| `DATABASE_PATH`     | `/data/gtfs.db`                    | SQLite database location  |
| `REDIS_URL`         | `redis://redis:6379/0`             | Redis connection string   |
| `CACHE_TTL_SECONDS` | `3600`                             | Cache TTL (seconds)       |
| `GTFS_URL`          | *(MOT official URL)*               | GTFS data source URL      |

## 🔄 Data Management

```bash
# Refresh GTFS data (zero-downtime)
docker exec gtfs-adapter-api python -m app.loader.cli refresh

# Check dataset status
docker exec gtfs-adapter-api python -m app.loader.cli status
```

## 🧪 Testing

```bash
# Install dev dependencies
pip install pytest httpx

# Run tests
pytest tests/ -v
```

## 🛠 Tech Stack

- **Python 3.12** + **FastAPI**
- **SQLAlchemy 2.0** ORM
- **SQLite** (WAL mode) — ~30K stops, ~7K routes, ~3M stop_times
- **Redis 7** — query caching
- **Docker Compose** — single-command deploy

## 📁 Project Structure

```
gtfs-adapter-api/
├── app/
│   ├── loader/        # GTFS download, parse, ingest
│   ├── models/        # Pydantic + SQLAlchemy models
│   ├── repositories/  # Data access layer
│   ├── routers/       # FastAPI route handlers
│   ├── services/      # Business logic + caching
│   ├── config.py      # Settings via pydantic-settings
│   ├── database.py    # SQLAlchemy engine & session
│   ├── dependencies.py
│   └── main.py        # App entrypoint
├── scripts/
│   └── entrypoint.sh  # Docker entrypoint
├── tests/             # pytest test suite
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](../LICENSE) file for details.

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

> **Data Source:** [Israel Ministry of Transport GTFS Feed](https://gtfs.mot.gov.il/)
