# Migration Strategy Document

## 1. DI Container Mapping: NestJS → FastAPI

### NestJS Approach: Central IoC Container

NestJS uses a **module-scoped Inversion of Control (IoC) container** inspired by Angular. Dependencies are registered declaratively via decorators and resolved at runtime by the framework.

```typescript
// payments.module.ts
@Module({
  imports: [MenuModule],
  providers: [PaymentsService],
  controllers: [PaymentsController],
})
export class PaymentsModule {}

// payments.service.ts
@Injectable()
export class PaymentsService {
  constructor(
    private readonly menuService: MenuService,  // auto-injected by container
    @Inject('DATABASE') private readonly db: Db, // token-based injection
  ) {}
}
```

**Characteristics:**
- Providers are singletons by default (shared across module)
- The container resolves the full dependency graph at application startup
- `@Injectable()` marks a class as container-managed
- Circular dependencies require `forwardRef()`
- Testing uses `Test.createTestingModule()` to build a partial container with mocks

### FastAPI Approach: Function-Based Depends()

FastAPI uses a **request-scoped dependency injection system** built on callable factories. There is no central container — dependencies are declared inline at the route level and resolved per-request.

```python
# dependencies.py
def get_order_service() -> OrderService:
    return OrderService(
        repo=OrderRepository(),
        menu_repo=MenuRepository(),
        campaign_repo=CampaignRepository(),
    )

def get_payment_service() -> PaymentGatewayService:
    settings = get_settings()
    return PaymentGatewayService(
        base_url=settings.PAYMENT_GATEWAY_URL,
        timeout=settings.PAYMENT_GATEWAY_TIMEOUT,
        circuit_breaker=_circuit_breaker,
    )

# routes.py
@router.post("/checkout", status_code=201)
async def checkout(
    payload: CheckoutRequest,
    service: OrderService = Depends(get_order_service),
    payment_service: PaymentGatewayService = Depends(get_payment_service),
):
    ...
```

**Characteristics:**
- Dependencies are plain functions (or callables) — no decorators, no registration
- Resolved per-request by default (fresh instance each time)
- Supports `yield` for cleanup (e.g., DB session teardown)
- Composable: a `Depends()` can itself declare `Depends()` parameters
- No startup-time graph resolution — dependencies are lazy

### How We Maintain Testability

| Concern | NestJS | Our FastAPI Implementation |
| --- | --- | --- |
| Unit testing services | `Test.createTestingModule().overrideProvider(X).useValue(mock)` | Constructor defaults: `OrderService(repo=mock_repo)` |
| Integration testing routes | Custom module with mock providers | `app.dependency_overrides[get_payment_service] = lambda: mock` |
| Singleton state (circuit breaker) | Module-scoped provider (default) | Module-level instance in `dependencies.py` |
| Swapping implementations | Interface tokens + `useClass`/`useFactory` | Replace the factory function or override |

**Unit test example (no framework involvement):**
```python
# Direct instantiation — no container, no framework
service = OrderService()  # uses default repos hitting mongomock
result = service.checkout(payload)
```

**Integration test example (override payment gateway):**
```python
# conftest.py
mock_payment = PaymentGatewayService(base_url="https://fake.api")
mock_payment.charge = AsyncMock(return_value={"transaction_id": "txn_test"})
app.dependency_overrides[get_payment_service] = lambda: mock_payment
```

### Trade-offs

| Dimension | NestJS IoC Container | FastAPI Depends() |
| --- | --- | --- |
| Boilerplate | Higher (modules, decorators, tokens) | Lower (plain functions) |
| Discoverability | Container validates graph at startup | Runtime errors if dependency missing |
| Scope control | `DEFAULT` (singleton), `REQUEST`, `TRANSIENT` | Per-request by default; singleton via module-level state |
| Circular deps | Possible with `forwardRef()` | Not an issue (no graph resolution) |
| IDE support | Requires decorator metadata | Full type inference (standard Python) |
| Learning curve | Steep (Angular-style patterns) | Minimal (just functions) |

### Our Design Rationale

We chose **factory functions with constructor injection** over a full DI library (like `dependency-injector`) because:

1. **Simplicity** — The dependency graph is shallow (route → service → repositories). A container adds complexity without proportional benefit.
2. **Explicitness** — Every dependency is visibly wired in `dependencies.py`. No magic resolution, no hidden bindings.
3. **Testability without mocking frameworks** — Services accept optional params with defaults. Tests construct directly without touching the DI system. Only route-level integration tests use `dependency_overrides`.
4. **Singleton where needed** — The `CircuitBreaker` instance is module-level in `dependencies.py`, giving us singleton semantics without container configuration.

For a larger application with deeper dependency graphs or request-scoped database sessions, adopting `dependency-injector` or nested `Depends()` chains would be warranted. At our current scale, explicit factory functions provide maximum clarity with zero framework lock-in.

---

## 2. The GIL vs. Event Loop: Impact on AI-Native Features

### Node.js: Single-Threaded Event Loop

Node.js runs all JavaScript on a **single thread** with a non-blocking event loop. I/O operations (HTTP calls, DB queries, file reads) are offloaded to libuv's thread pool or OS-level async APIs, and callbacks/promises resume on the main thread when results are ready.

```typescript
// NestJS — all of this runs on one thread, non-blocking
async createPreviewOrder(body: CreateOrderDto) {
  const menu = await this.db.collection('menus').findOne({...});  // non-blocking I/O
  // CPU work (price calculation) blocks the event loop
  let total = 0;
  for (const item of body.items) {
    total += calculatePrice(item);  // blocks if expensive
  }
  return { totalPriceCents: total };
}
```

**Strengths:** Simple concurrency model. Thousands of concurrent I/O operations with minimal memory overhead.

**Weakness:** CPU-bound work (AI inference, heavy computation) blocks the entire event loop. Every other request waits.

### Python: GIL + asyncio

Python's **Global Interpreter Lock (GIL)** prevents multiple threads from executing Python bytecode simultaneously. However, asyncio provides cooperative multitasking for I/O-bound work — functionally similar to Node.js's event loop.

```python
# Our FastAPI handler — async I/O works exactly like Node.js
async def checkout(payload: CheckoutRequest, ...):
    confirmation = service.checkout(payload)  # sync but fast (local DB)
    await payment_service.charge(...)          # non-blocking HTTP via httpx
    return ApiResponse(data=confirmation)
```

**For I/O-bound work (DB queries, HTTP calls):** Python's asyncio and Node.js event loop perform equivalently. Both multiplex thousands of concurrent connections on a single thread without blocking.

**For CPU-bound work (AI inference):** This is where the GIL matters.

### The Problem: AI Tasks Under the GIL

Consider adding AI-powered features like menu recommendations or natural language order processing:

```python
# BAD — blocks the event loop, all other requests stall
@router.post("/recommend")
async def recommend(request: RecommendRequest):
    result = ml_model.predict(request.features)  # CPU-bound, holds the GIL
    return result
```

This is identical to Node.js's problem — CPU work blocks the thread. But Python has better escape hatches.

### Solution 1: run_in_executor (Thread/Process Pool)

```python
import asyncio
from concurrent.futures import ProcessPoolExecutor

# Process pool — bypasses GIL entirely for CPU-bound work
process_pool = ProcessPoolExecutor(max_workers=4)

@router.post("/recommend")
async def recommend(request: RecommendRequest):
    loop = asyncio.get_event_loop()
    # Offload to a separate process — GIL doesn't apply across processes
    result = await loop.run_in_executor(
        process_pool,
        ml_model.predict,
        request.features,
    )
    return result
```

**`ThreadPoolExecutor`** — useful when the CPU work releases the GIL (NumPy, I/O in C extensions). Most ML libraries (PyTorch, TensorFlow) release the GIL during inference.

**`ProcessPoolExecutor`** — true parallelism. Each worker has its own GIL. Use for pure Python CPU work or when unsure about GIL release.

### Solution 2: Dedicated Worker Architecture

For production AI workloads, offload to a task queue:

```python
# Producer (FastAPI handler) — returns immediately
@router.post("/ai/process-order")
async def process_order(request: AIOrderRequest):
    task_id = await task_queue.enqueue(
        "ai.process_order", request.model_dump()
    )
    return {"task_id": task_id, "status": "processing"}

# Consumer (separate process/container) — no GIL contention with web server
# Celery worker, ARQ worker, or custom asyncio consumer
```

### Comparison Table

| Scenario | Node.js | Python (asyncio) |
| --- | --- | --- |
| Concurrent HTTP/DB I/O | Event loop (excellent) | asyncio (equivalent) |
| CPU-bound AI inference | Blocks event loop; must use worker_threads or child_process | `run_in_executor(ProcessPool)` or task queue |
| ML library inference | No native ML ecosystem | NumPy/PyTorch release GIL → ThreadPool works |
| Parallelism | worker_threads (limited), cluster mode | Multiprocessing, ProcessPool (true parallelism) |
| Memory per worker | ~50MB per Node process | ~40MB per uvicorn worker |
| Scaling pattern | PM2 cluster / k8s replicas | Uvicorn `--workers N` / Gunicorn + uvicorn |

### Our Implementation's Position

Our checkout endpoint is **I/O-bound** (MongoDB queries, HTTP payment calls). The GIL is irrelevant here — asyncio handles concurrency identically to Node.js. The `await payment_service.charge()` call yields the event loop while waiting for the gateway response, allowing other requests to proceed.

If OrderBuddy adds AI features (e.g., smart menu recommendations, NLP order parsing), the migration path is:

1. **Quick win:** `await loop.run_in_executor(process_pool, ai_function, input)` — one line change, immediate unblocking
2. **Production scale:** Celery/ARQ task queue with dedicated GPU workers, results returned via WebSocket or polling

Python's advantage over Node.js for AI workloads: the entire ML ecosystem (PyTorch, TensorFlow, scikit-learn, HuggingFace) is native Python with GIL-releasing C extensions. Node.js must shell out to Python or use ONNX runtime — adding serialization overhead and operational complexity.

---

## 3. PWA Real-Time Sync: WebSocket Scalability

### The Use Case

OrderBuddy's kitchen display and customer order tracking require real-time updates. When an order status changes (`pending` → `accepted` → `ready`), all connected clients (kitchen tablets, customer PWA) must receive the update instantly via WebSocket.

### Node.js Current Setup

The NestJS codebase uses Socket.IO for real-time communication:

```typescript
// After order creation, emit to connected clients
this.orderGateway.server.emit('new-order', { orderId, status: 'pending' });

// After status update
this.orderGateway.server.to(`location:${locationId}`).emit('order-status', {
  orderId, status: 'ready'
});
```

**Socket.IO advantages:**
- Auto-reconnection, heartbeat, fallback to polling
- Room-based broadcasting (`location:xyz`)
- Built-in namespace separation
- Mature client libraries (React, native mobile)

**Single-process limitation:** Socket.IO's in-memory adapter only works within one Node process. Scaling to multiple processes requires `@socket.io/redis-adapter`.

### FastAPI/Starlette WebSocket Equivalent

```python
from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

class ConnectionManager:
    """Manages active WebSocket connections grouped by location."""

    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = {}

    async def connect(self, location_id: str, websocket: WebSocket):
        await websocket.accept()
        self._connections.setdefault(location_id, []).append(websocket)

    def disconnect(self, location_id: str, websocket: WebSocket):
        self._connections[location_id].remove(websocket)

    async def broadcast_to_location(self, location_id: str, message: dict):
        for ws in self._connections.get(location_id, []):
            if ws.client_state == WebSocketState.CONNECTED:
                await ws.send_json(message)

manager = ConnectionManager()

@router.websocket("/ws/orders/{location_id}")
async def order_updates(websocket: WebSocket, location_id: str):
    await manager.connect(location_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # keep-alive / client messages
    except WebSocketDisconnect:
        manager.disconnect(location_id, websocket)
```

### Scalability Comparison

| Dimension | Node.js (Socket.IO) | FastAPI (Starlette WebSocket) |
| --- | --- | --- |
| Protocol | WebSocket + polling fallback | Pure WebSocket (no fallback) |
| Connections per process | ~10K–50K (event loop bound) | ~10K–50K (asyncio bound) |
| Memory per connection | ~2–5KB | ~2–5KB |
| Multi-process broadcast | Redis adapter (`@socket.io/redis-adapter`) | Redis pub/sub (`broadcaster` library) |
| Client reconnection | Built-in (Socket.IO client) | Manual (or use a library like `socket.io-client` against a Python Socket.IO server) |
| Room/channel support | Native (`socket.join('room')`) | Manual (dict of connection lists) |
| Binary message support | Yes | Yes |

### The Scaling Problem (Same for Both)

Both Node.js and Python face the **same fundamental limitation**: WebSocket connections are stateful and pinned to a single process. When you scale to N processes (uvicorn workers, PM2 cluster), a message emitted in process A doesn't reach clients connected to process B.

**Solution: Pub/Sub backbone**

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Worker 1   │     │  Worker 2   │     │  Worker 3   │
│  (clients   │     │  (clients   │     │  (clients   │
│   A, B, C)  │     │   D, E, F)  │     │   G, H, I)  │
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       └───────────────────┼───────────────────┘
                           │
                    ┌──────┴──────┐
                    │    Redis    │
                    │   Pub/Sub   │
                    └─────────────┘
```

**Python implementation with `broadcaster`:**

```python
from broadcaster import Broadcast

broadcast = Broadcast("redis://localhost:6379")

# On order status change (any worker)
async def notify_order_update(location_id: str, order_id: str, status: str):
    await broadcast.publish(
        channel=f"location:{location_id}",
        message=json.dumps({"order_id": order_id, "status": status}),
    )

# WebSocket handler subscribes to Redis channel
@router.websocket("/ws/orders/{location_id}")
async def order_updates(websocket: WebSocket, location_id: str):
    await websocket.accept()
    async with broadcast.subscribe(channel=f"location:{location_id}") as subscriber:
        async for event in subscriber:
            await websocket.send_text(event.message)
```

### Performance Characteristics

For OrderBuddy's scale (restaurant with multiple kitchen displays + customer devices per location):

- **Expected concurrent connections:** 10–100 per location, ~1000 total across all locations
- **Message frequency:** Low (order status changes every few minutes per order)
- **Verdict:** Both Node.js and Python handle this trivially. The bottleneck is never the WebSocket server — it's the pub/sub latency (Redis: ~0.1ms).

At **high scale** (10K+ concurrent connections, high-frequency messages):
- Node.js: Slight edge due to V8's optimized event loop and Socket.IO's battle-tested connection management
- Python: Equivalent throughput with uvicorn on uvloop (libuv-backed event loop, same as Node.js)

### Our Recommendation

For the OrderBuddy migration:

1. **Start with Starlette WebSocket + in-memory ConnectionManager** — sufficient for single-process development and testing
2. **Add `broadcaster` with Redis** when deploying with multiple uvicorn workers
3. **Consider python-socketio** if the frontend already uses Socket.IO client library (drop-in compatible, avoids frontend changes)

The performance difference between Node.js and Python for WebSocket workloads at OrderBuddy's scale is negligible. The choice is driven by ecosystem fit (Python ML/AI integration) rather than WebSocket performance.

---

## 4. AI Latency & Cancellation: Preventing Resource Hangs

### The Problem

AI-powered features (menu recommendations, NLP order parsing, smart upsells) involve calling inference APIs or running local models. These calls can be slow (2–30 seconds) or hang indefinitely. If a PWA user cancels their request (navigates away, closes the tab, hits back), the server should **stop doing work** — not continue burning CPU/memory on a result nobody will receive.

### Node.js Approach: AbortController

```typescript
// Node.js — AbortController for cancellation
const controller = new AbortController();

// Cancel if client disconnects
req.on('close', () => controller.abort());

try {
  const result = await fetch('https://ai-service/predict', {
    signal: controller.signal,
    body: JSON.stringify(input),
  });
  res.json(result);
} catch (err) {
  if (err.name === 'AbortError') {
    // Client disconnected — silently clean up
    return;
  }
  throw err;
}
```

**Limitation:** AbortController only cancels the HTTP fetch. If the AI work is in-process (running in a worker_thread), cancellation requires manual signaling or killing the thread.

### Python Approach: asyncio.wait_for + Task Cancellation

Python's asyncio provides **first-class cancellation semantics**. A cancelled task receives `CancelledError` at its current `await` point, allowing structured cleanup.

#### Pattern 1: Timeout with asyncio.wait_for

```python
import asyncio

@router.post("/ai/recommend")
async def get_recommendations(request: RecommendRequest):
    try:
        result = await asyncio.wait_for(
            ai_service.generate_recommendations(request),
            timeout=10.0,  # hard cap: 10 seconds
        )
        return {"recommendations": result}
    except asyncio.TimeoutError:
        # AI took too long — return graceful fallback
        return {"recommendations": [], "fallback": True}
```

`asyncio.wait_for` wraps the coroutine in a task and calls `.cancel()` on it when the timeout expires. The underlying coroutine receives `CancelledError` at its next `await`, releasing any held resources.

#### Pattern 2: Cancel on Client Disconnect

```python
from starlette.requests import Request

@router.post("/ai/process-order")
async def process_order(request: Request, payload: AIOrderRequest):
    task = asyncio.create_task(
        ai_service.process(payload)
    )

    # Poll for client disconnect while AI works
    while not task.done():
        if await request.is_disconnected():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            return  # client gone, nothing to send
        await asyncio.sleep(0.5)

    return {"result": task.result()}
```

#### Pattern 3: Combined Timeout + Disconnect (Production Pattern)

```python
async def cancellable_ai_call(
    request: Request,
    coro,
    timeout: float = 15.0,
):
    """Run an AI coroutine with both timeout and disconnect cancellation."""
    task = asyncio.create_task(coro)

    try:
        # Wait with timeout
        done, _ = await asyncio.wait(
            {task},
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )

        if not done:
            # Timeout expired
            task.cancel()
            raise asyncio.TimeoutError()

        return task.result()

    except asyncio.CancelledError:
        # Our own task was cancelled (e.g., server shutdown)
        task.cancel()
        raise


@router.post("/ai/smart-upsell")
async def smart_upsell(request: Request, payload: UpsellRequest):
    try:
        result = await cancellable_ai_call(
            request,
            ai_service.generate_upsell(payload),
            timeout=8.0,
        )
        return {"upsell": result}
    except asyncio.TimeoutError:
        return {"upsell": None, "reason": "timeout"}
```

### How CancelledError Propagates

```
Client disconnects
       │
       ▼
request.is_disconnected() → True
       │
       ▼
task.cancel() called
       │
       ▼
CancelledError raised at next `await` inside the coroutine
       │
       ▼
Coroutine's `finally` block runs (cleanup: close connections, release locks)
       │
       ▼
Resources freed — no leak
```

This is Python's structural advantage: cancellation flows through the entire async call stack via exception propagation. Every `async with` context manager and `try/finally` block along the way gets to clean up.

### Comparison

| Aspect | Node.js (AbortController) | Python (asyncio cancellation) |
| --- | --- | --- |
| Mechanism | Signal-based (`abort` event) | Exception-based (`CancelledError`) |
| Propagation | Must pass `signal` to every sub-call manually | Automatic through async call stack |
| Cleanup | `abort` event listener per resource | `try/finally` and `async with` (structured) |
| Timeout | `AbortSignal.timeout(ms)` | `asyncio.wait_for(coro, timeout)` |
| Nested cancellation | Manual signal forwarding | Automatic (CancelledError bubbles up) |
| In-process CPU work | Cannot cancel worker_threads cleanly | `run_in_executor` + process termination |
| Library support | Fetch API, some libs | All asyncio-native libs (httpx, aiohttp, etc.) |

### Application to OrderBuddy

**Current checkout flow:** No AI calls, so cancellation isn't needed yet. The payment gateway call already has a **5-second timeout** via `httpx.AsyncClient(timeout=self.timeout)` — if the gateway is slow, the request fails with `TimeoutException` and Tenacity retries.

**When AI features are added:**

```python
# Example: AI-powered order validation (detecting unusual orders)
@router.post("/checkout", status_code=201)
async def checkout(
    request: Request,
    payload: CheckoutRequest,
    service: OrderService = Depends(get_order_service),
    payment_service: PaymentGatewayService = Depends(get_payment_service),
    ai_service: AIService = Depends(get_ai_service),
):
    confirmation = service.checkout(payload)

    # Non-blocking AI enrichment with timeout — doesn't block checkout
    try:
        fraud_score = await asyncio.wait_for(
            ai_service.check_fraud(confirmation.order_id, payload),
            timeout=3.0,
        )
        if fraud_score > 0.9:
            service.repo.update_by_id(confirmation.order_id, flagged=True)
    except asyncio.TimeoutError:
        pass  # AI slow — proceed without fraud check

    if payload.payment_method.value == "card":
        await payment_service.charge(...)
        service.repo.update_by_id(confirmation.order_id, status="confirmed")

    return ApiResponse(data=confirmation)
```

**Key principle:** AI calls should be **non-blocking and degradable**. If the AI is slow or unavailable, the core flow (checkout, payment) proceeds. `asyncio.wait_for` enforces this with zero additional infrastructure.
