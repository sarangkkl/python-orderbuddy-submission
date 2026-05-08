# OrderBuddy — Python / FastAPI Implementation

A production-grade rewrite of the OrderBuddy NestJS checkout endpoint in **Python + FastAPI**, built as a response to the migration task spec.

---

## Table of Contents

1. [What Was Built](#what-was-built)
2. [Project Structure](#project-structure)
3. [Quick Start](#quick-start)
4. [Running the API](#running-the-api)
5. [Running Tests](#running-tests)
6. [Benchmarking vs NestJS](#benchmarking-vs-nestjs)
7. [Architecture Decisions](#architecture-decisions)
8. [Task Deliverables](#task-deliverables)

---

## What Was Built

### Part 1 — The Migration

**Endpoint:** `POST /api/v1/orders/checkout`

Replicates the NestJS `POST /order-app/cart/preview-order` with full contract fidelity:

| Requirement | Implementation |
|---|---|
| Contract Fidelity | All field names match the NestJS/MongoDB schema exactly (camelCase). Pydantic v2 models with strict validation. |
| Menu Item Availability | `@field_validator` on `OrderItemSchema` enforces non-empty IDs; service raises `ValidationException` for unavailable items |
| Complex Validation | `@model_validator` prevents duplicate items with the same variant in a single checkout |
| Retry Pattern | `tenacity` — exponential backoff, 3 retries on transient payment errors |
| Circuit Breaker | Custom `CircuitBreaker` class — opens after 5 consecutive failures, recovers after 30s |
| Async ODM | **Beanie** (Motor-backed) — non-blocking MongoDB I/O |

### Part 2 — Architecture Document

See [`docs/architecture.md`](docs/architecture.md) — covers all 4 required topics:
1. DI Container Mapping (NestJS IoC → FastAPI `Depends()`)
2. GIL vs Event Loop — impact on AI-native features + `run_in_executor` pattern
3. PWA Real-Time Sync — WebSocket scalability comparison
4. AI Latency & Cancellation — `asyncio.wait_for` + Task cancellation patterns

---

## Project Structure

```
python_orderbuddy/
├── app/
│   ├── app.py                        # FastAPI app factory + lifespan
│   ├── config.py                     # Pydantic settings (reads .env)
│   ├── database.py                   # Motor + Beanie async connection
│   ├── core/
│   │   ├── exception_handlers.py     # Global error → JSON response mapping
│   │   ├── exceptions.py             # NotFoundException, ValidationException, etc.
│   │   ├── middleware.py             # Request context (request ID, timing)
│   │   └── responses.py             # ApiResponse[T] envelope
│   ├── repository/
│   │   └── base.py                   # Generic async CRUD (Beanie)
│   └── domains/
│       ├── orders/
│       │   ├── models.py             # Order, CartItem, CustomerInfo (Beanie)
│       │   ├── schemas.py            # CheckoutRequest, OrderConfirmationResponse
│       │   ├── service.py            # Checkout business logic (pricing, tax, discount)
│       │   ├── repository.py         # OrderRepository
│       │   ├── routes.py             # POST /checkout
│       │   ├── payment.py            # PaymentGatewayService + CircuitBreaker
│       │   └── dependencies.py       # FastAPI dependency factories
│       ├── menu/
│       │   ├── models.py             # Menu + all nested embedded models
│       │   └── repository.py         # MenuRepository
│       └── campaign/
│           ├── models.py             # Campaign + CampaignReward
│           └── repository.py         # CampaignRepository (ObjectId-aware lookup)
├── docs/
│   └── architecture.md               # Part 2 — Migration Strategy Document
├── scripts/
│   ├── seed.py                       # Seeds all MongoDB collections for benchmarking
│   └── benchmark.py                  # Automated NestJS vs Python benchmark (uses hey)
├── tests/
│   ├── conftest.py                   # Pytest fixtures, Beanie test setup, seed data
│   ├── test_checkout.py              # Full checkout flow tests (53 passing)
│   ├── test_exception_handlers.py    # Exception handler coverage
│   └── test_payment.py              # Payment gateway + circuit breaker tests
├── bencmarking_prep/
│   ├── bench_nestjs.txt              # Raw hey output — NestJS
│   ├── bench_python.txt              # Raw hey output — Python
│   └── benchmarking_report.md        # Benchmark analysis write-up
├── main.py                           # Uvicorn entry point
├── requirements.txt                  # Runtime dependencies
├── requirements-dev.txt              # Dev/test dependencies
└── .env                              # Environment config
```

---

## Quick Start

### Prerequisites

- Python 3.11+
- MongoDB (local or Atlas)
- `hey` for benchmarking: `brew install hey`

### 1. Create virtualenv and install dependencies

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 2. Configure environment

Create a `.env` file in the project root:

```env
APP_NAME=OrderBuddy
DEBUG=true
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=orderbuddy
CORS_ORIGINS=["http://localhost:3000"]

# Payment gateway (optional — only needed for card payments)
PAYMENT_GATEWAY_URL=https://api.emergepay-sandbox.chargeitpro.com/virtualterminal/v1
PAYMENT_GATEWAY_TIMEOUT=5.0
PAYMENT_RETRY_MAX_ATTEMPTS=3
PAYMENT_CIRCUIT_BREAKER_THRESHOLD=5
PAYMENT_CIRCUIT_BREAKER_RECOVERY_TIMEOUT=30.0
```

For MongoDB Atlas, replace `MONGO_URI` with your connection string:
```env
MONGO_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/
MONGO_DB_NAME=<your-db-name>
```

### 3. Seed the database

```bash
python -m scripts.seed
```

This inserts all required collections: restaurants, locations, origins, stations, menus (with full item/modifier/variant data), and a campaign with a 500-cent flat discount.

Output prints the generated IDs and a ready-to-use curl:
```
Done! locationId=..., menuId=...
originIds=[...]

Sample checkout curl:
curl -X POST http://localhost:8000/api/v1/orders/checkout \
  -H 'Content-Type: application/json' \
  -d '{"originId":"...","menuId":"...","items":[...],...}'
```

---

## Running the API

```bash
# Single worker (development with auto-reload)
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 4 workers (benchmark / production-like)
uvicorn main:app --workers 4 --host 0.0.0.0 --port 8000
```

**Swagger UI:** `http://localhost:8000/docs`

### Example request

```bash
curl -X POST http://localhost:8000/api/v1/orders/checkout \
  -H 'Content-Type: application/json' \
  -d '{
    "originId": "<origin_id_from_seed>",
    "menuId": "<menu_id_from_seed>",
    "items": [
      {
        "menuItemId": "item_classic_burger",
        "quantity": 1,
        "variantId": "var_single",
        "modifiers": [
          {
            "id": "mod_toppings",
            "options": [{"id": "opt_cheese"}]
          }
        ]
      }
    ],
    "paymentMethod": "wallet",
    "customerInfo": {
      "name": "Alice",
      "phone": "1234567890"
    }
  }'
```

**Response:**
```json
{
  "ok": true,
  "data": {
    "orderId": "...",
    "createdAt": "2026-05-08T03:00:00+00:00",
    "status": "pending",
    "totalPriceCents": 906
  }
}
```

### Pricing breakdown for the above order

| Component | Calculation | Amount |
|---|---|---|
| Base price (Single Patty variant) | variant replaces base price | 1299¢ |
| Cheese topping (1st choice, free) | freeChoices=2, index 0 → free | 0¢ |
| Subtotal | | 1299¢ |
| Sales tax (8.25%) | round(1299 × 0.0825) | 107¢ |
| Total before discount | | 1406¢ |
| Campaign discount (flat 500¢) | Welcome Discount campaign | −500¢ |
| **Final total** | | **906¢** |

This matches the NestJS `preview-order` result exactly — verified during development.

---

## Running Tests

Tests use a local MongoDB `orderbuddy_test` database. Ensure MongoDB is running at `mongodb://localhost:27017`.

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage report
python -m pytest tests/ --cov=app --cov-report=term-missing

# Run a specific test file
python -m pytest tests/test_checkout.py -v
```

**Current status: 53 tests passing, 98% coverage.**

Tests clean up after themselves — no manual teardown needed.

---

## Benchmarking vs NestJS

The benchmark script automatically reads live IDs from MongoDB, builds the correct payload for each API, runs `hey`, and prints a side-by-side comparison.

### Prerequisites

Install `hey`:
```bash
brew install hey
```

Both servers must be running:
```bash
# NestJS (from the NestJS repo root)
npm run start:dev          # starts on port 8002

# Python (from this directory)
uvicorn main:app --workers 4 --host 0.0.0.0 --port 8000
```

Both APIs must point to **the same MongoDB database** so they read the same seeded data.

### Run the benchmark

```bash
# Benchmark using existing seeded data
python -m scripts.benchmark

# Re-seed database then benchmark
python -m scripts.benchmark --seed
```

The script will:
1. Read live IDs from MongoDB (auto-seeds if the DB is empty)
2. Build correct payloads for both NestJS and Python APIs
3. Run 3 scenarios: Cold Start (5 req), Steady State (100 req / 10 concurrent), Heavy Load (1000 req / 50 concurrent)
4. Print a side-by-side comparison table with winner per metric
5. Save raw `hey` output → `bencmarking_prep/bench_nestjs.txt` and `bench_python.txt`

### Sample results (MongoDB Atlas, 4 Uvicorn workers)

```
Scenario: Heavy Load (1000 req, 50 concurrent)
──────────────────────────────────────────────────────────
Metric                       NestJS       Python     Winner
──────────────────────────────────────────────────────────
Requests/sec                 3169.9       1447.5     NestJS
Avg latency (ms)               12.9         32.2     NestJS
p50 latency (ms)                9.0         30.6     NestJS
p95 latency (ms)               22.3         59.8     NestJS
p99 latency (ms)              155.9         82.3     Python   ← more consistent
Slowest (ms)                  203.1         94.2     Python   ← fewer outliers
Error rate (%)                  0.0          0.0       tie
──────────────────────────────────────────────────────────
```

See [`bencmarking_prep/benchmarking_report.md`](bencmarking_prep/benchmarking_report.md) for detailed analysis.

---

## Architecture Decisions

### Beanie (async ODM) over MongoEngine (sync)

MongoEngine blocks the event loop on every DB call — under 50 concurrent requests with 4 workers, effective concurrency is just 4. Beanie is built on Motor (async MongoDB driver), releasing the event loop while awaiting DB responses. This matters most on cloud MongoDB (Atlas) where each query has 5–20ms network latency.

### Circuit Breaker placement

The `CircuitBreaker` instance lives at **module level** in `dependencies.py` — shared across all requests in a worker process. This gives singleton semantics without a DI container. Each worker tracks failures independently (no cross-process state), so a single flaky worker won't open the breaker for all workers.

### Payment resilience stack

```
Request → CircuitBreaker.ensure_closed()
              ↓ (closed)
          _charge_with_retry()  ← tenacity: 3 retries, exponential backoff
              ↓ (success)
          CircuitBreaker.record_success()

          On 5xx / timeout → PaymentTransientError → retry
          On 4xx           → PaymentPermanentError → fail immediately, no retry
          After 5 failures → CircuitBreaker opens → CircuitOpenError (fast fail)
          After 30s        → CircuitBreaker half-opens → next request probes
```

### DI: factory functions over a container

The dependency graph is shallow (route → service → repositories). A full DI container (like `dependency-injector`) adds boilerplate without benefit at this scale. FastAPI's `Depends()` with plain factory functions provides full testability via `dependency_overrides` — no mocking framework needed.

---

## Task Deliverables

| Deliverable | Location |
|---|---|
| `POST /checkout` endpoint | `app/domains/orders/routes.py` |
| Pydantic contract models | `app/domains/orders/schemas.py` |
| Availability + duplicate validation | `app/domains/orders/schemas.py` + `service.py` |
| Retry (Tenacity) + Circuit Breaker | `app/domains/orders/payment.py` |
| Test suite (53 tests, 98% coverage) | `tests/` |
| Migration Strategy Document | `docs/architecture.md` |
| Benchmark script | `scripts/benchmark.py` |
| Benchmark results | `bencmarking_prep/` |
# orderbuddy-python-submission
# orderbuddy-python-submission
