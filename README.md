# MERCHDROP API

High-concurrency e-commerce backend API and interactive storefront for limited-edition merch drops, built with **FastAPI**, **SQLAlchemy 2.0 (Async)**, and **PostgreSQL**.

---

## Key Engineering Highlights

- **Overselling & Deadlock Prevention:** Order creation locks target `product_variants` rows via pessimistic row-level locking (`SELECT ... FOR UPDATE`) with deterministic ascending ID sorting (`ORDER BY product_variants.id`) to minimize race conditions and prevent deadlocks during concurrent checkout bursts.
- **Cryptographic Webhook Verification & Idempotency:** Payment webhooks (`POST /api/v1/payments/webhook`) verify the `X-Webhook-Signature` header using constant-time `hmac.compare_digest` (HMAC-SHA256) and safely handle duplicate gateway deliveries without double-processing.
- **Atomic Inventory Restocking:** Failed payment events (`payment_intent.payment_failed`) and manual order cancellations (`POST /api/v1/orders/{id}/cancel`) atomically transition orders to `cancelled` and restore reserved stock quantities.
- **Layered Architecture:** Clean separation of concerns across API routers (`api/v1`), Pydantic v2 validation schemas (`schemas`), transactional business logic (`services`), and async ORM models (`models`).
- **Interactive Storefront & Sandbox:** Lightweight dark-mode storefront served directly by FastAPI (`/`), featuring live stock indicators, cart management, one-click catalog seeding, and server-side signed webhook simulation.
- **Integration & Concurrency Test Suite:** Automated `pytest` suite covering catalog flows, HMAC signature rejection (`401`), idempotent webhook delivery, stock restocking, and parallel checkout race conditions (`asyncio.gather`).

---

## Tech Stack

- **Language & Runtime:** Python 3.12 (`uv`)
- **Web Framework:** FastAPI, Pydantic v2, `pydantic-settings`
- **Database & ORM:** PostgreSQL 16 (Neon / Docker), SQLAlchemy 2.0 (`asyncpg`), Alembic
- **Frontend Storefront:** HTML5, Tailwind CSS, Vanilla JavaScript
- **Testing & Code Quality:** `pytest`, `pytest-asyncio`, `httpx`, `ruff`
- **Containerization:** Multi-stage `Dockerfile`, `docker-compose.yml`

---

## Project Structure

```text
merchdrop-api/
├── alembic/                  # Database schema migrations
├── src/merchdrop_api/
│   ├── api/v1/               # FastAPI route handlers (catalog, orders, payment, health)
│   ├── core/                 # Config, async DB engine/session, domain exceptions
│   ├── models/               # SQLAlchemy 2.0 ORM models (Drop, Product, ProductVariant, Order, OrderItem)
│   ├── schemas/              # Pydantic v2 request/response DTOs
│   ├── services/             # Transactional business logic & locking
│   ├── static/               # Storefront UI (index.html)
│   └── main.py               # Application entrypoint
├── tests/                    # Integration & concurrency test suite
├── Dockerfile                # Multi-stage production image
├── docker-compose.yml        # API + PostgreSQL stack
└── pyproject.toml            # Dependencies & Ruff/Pytest configuration
```

---

## API Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Interactive Storefront UI |
| `GET` | `/docs` | OpenAPI / Swagger UI documentation |
| `GET` | `/api/v1/health` | Service & database health check |
| `GET` | `/api/v1/catalog/drops` | List active merch drops |
| `GET` | `/api/v1/catalog/drops/{slug}` | Get drop details with products and variant stock |
| `POST` | `/api/v1/catalog/seed` | Seed demo merch drop for storefront testing |
| `POST` | `/api/v1/orders` | Create order and atomically reserve stock (`FOR UPDATE`) |
| `GET` | `/api/v1/orders/{id}` | Retrieve order status and line items |
| `POST` | `/api/v1/orders/{id}/cancel` | Cancel pending order and restore inventory |
| `POST` | `/api/v1/payments/checkout/{order_id}` | Initialize payment intent for a pending order |
| `POST` | `/api/v1/payments/webhook` | Process signed HMAC-SHA256 payment gateway webhook |
| `POST` | `/api/v1/payments/demo-simulate/{order_id}` | Simulate signed gateway webhook from storefront UI |

---

## Quick Start

### Option 1: Docker Compose (Recommended)

```bash
docker compose up --build
```

- **Storefront UI:** `http://localhost:8000`
- **Swagger UI:** `http://localhost:8000/docs`

### Option 2: Local Development (`uv`)

1. **Install dependencies:**
   ```bash
   uv sync
   ```

2. **Configure environment variables:**
   Create a `.env` file in the project root (see `.env.example`):
   ```env
   DATABASE_URL=postgresql+asyncpg://merchdrop:merchdrop_secret@localhost:5432/merchdrop
   PAYMENT_WEBHOOK_SECRET=whsec_change_me
   ```

3. **Apply database migrations:**
   ```bash
   uv run alembic upgrade head
   ```

4. **Start the server:**
   ```bash
   uv run uvicorn merchdrop_api.main:app --reload
   ```

---

## Running Tests & Linter

```bash
uv run ruff check .
uv run pytest -v
```