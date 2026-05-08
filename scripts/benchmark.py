"""Automated benchmarking script: NestJS vs Python OrderBuddy APIs.

Reads live IDs from MongoDB, builds payloads for both APIs, runs hey
for three load scenarios, and prints a side-by-side comparison table.

Usage:
    python -m scripts.benchmark [--seed]

Options:
    --seed    Re-seed the database before benchmarking

Prerequisites:
    hey CLI: brew install hey
    Both servers running:
        NestJS  → http://localhost:8002
        Python  → http://localhost:8000
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import pymongo

from app.config import get_settings

# ── Server config ────────────────────────────────────────────────────────────
NEST_BASE = "http://localhost:8002"
PY_BASE = "http://localhost:8000"

NEST_ENDPOINT = f"{NEST_BASE}/order-app/cart/preview-order"
PY_ENDPOINT = f"{PY_BASE}/api/v1/orders/checkout"

# ── Benchmark scenarios ───────────────────────────────────────────────────────
SCENARIOS = [
    {"name": "Cold Start", "requests": 5, "concurrency": 1},
    {"name": "Steady State", "requests": 100, "concurrency": 10},
    {"name": "Heavy Load", "requests": 1000, "concurrency": 50},
]


# ── Result data class ─────────────────────────────────────────────────────────
@dataclass
class HeyResult:
    scenario: str
    api: str
    total_requests: int = 0
    success_requests: int = 0
    rps: float = 0.0
    avg_ms: float = 0.0
    p50_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    slowest_ms: float = 0.0
    fastest_ms: float = 0.0
    error_rate: float = 0.0
    raw: str = ""


# ── Payload builders ──────────────────────────────────────────────────────────
def build_nest_payload(location_id: str, origin_id: str, menu_id: str) -> dict:
    """NestJS preview-order payload."""
    return {
        "restaurantId": "rest_1",
        "locationId": location_id,
        "locationSlug": "demo-downtown",
        "origin": {"id": origin_id, "name": "Table 1"},
        "customer": {"name": "Gaurav", "phone": ""},
        "items": [
            {
                "id": "cart_item_1",
                "menuItemId": "item_classic_burger",
                "name": "Classic Burger",
                "price": 1449,
                "notes": "",
                "variants": [{"id": "var_single", "name": "Single Patty", "priceCents": 1299}],
                "modifiers": [
                    {
                        "id": "mod_toppings",
                        "name": "Toppings",
                        "options": [
                            {"id": "opt_cheese", "name": "Cheddar Cheese", "priceCents": 150}
                        ],
                    }
                ],
                "stationTags": ["kitchen", "grill"],
            }
        ],
        "getSms": False,
    }


def build_python_payload(origin_id: str, menu_id: str) -> dict:
    """Python checkout payload."""
    return {
        "originId": origin_id,
        "menuId": menu_id,
        "items": [{"menuItemId": "item_classic_burger", "quantity": 1}],
        "paymentMethod": "wallet",
        "customerInfo": {"name": "Alice", "phone": "1234567890"},
        "variation_id": "var_single",
        "modifiers": [{"id": "mod_toppings", "options": [{"id": "opt_cheese"}]}],
    }


# ── MongoDB ID lookup ─────────────────────────────────────────────────────────
def get_live_ids() -> dict:
    """Fetch locationId, originId, menuId from live MongoDB."""
    settings = get_settings()
    client = pymongo.MongoClient(settings.MONGO_URI)
    db = client[settings.MONGO_DB_NAME]

    location = db.locations.find_one({"restaurantId": "rest_1"})
    if not location:
        client.close()
        raise RuntimeError(
            "No location found. Run: python -m scripts.seed  (or use --seed flag)"
        )

    loc_id = location["_id"]

    origin = db.origins.find_one({"locationId": loc_id})
    if not origin:
        client.close()
        raise RuntimeError("No origin found. Re-run seed.")

    menu = db.menus.find_one({"locationId": loc_id})
    if not menu:
        client.close()
        raise RuntimeError("No menu found. Re-run seed.")

    client.close()
    return {
        "locationId": str(loc_id),
        "originId": str(origin["_id"]),
        "menuId": str(menu["_id"]),
    }


# ── hey runner ────────────────────────────────────────────────────────────────
def run_hey(url: str, payload: dict, requests: int, concurrency: int) -> str:
    """Run hey and return raw stdout."""
    body = json.dumps(payload)

    # Write payload to a temp file so shell quoting isn't an issue
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False
    ) as f:
        f.write(body)
        tmp_path = f.name

    try:
        cmd = [
            "hey",
            "-n", str(requests),
            "-c", str(concurrency),
            "-m", "POST",
            "-H", "Content-Type: application/json",
            "-D", tmp_path,
            url,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return result.stdout + result.stderr
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# ── hey output parser ─────────────────────────────────────────────────────────
def parse_hey(raw: str, scenario: str, api: str) -> HeyResult:
    r = HeyResult(scenario=scenario, api=api, raw=raw)

    def _float(pattern: str) -> float:
        m = re.search(pattern, raw)
        return float(m.group(1)) if m else 0.0

    def _int(pattern: str) -> int:
        m = re.search(pattern, raw)
        return int(m.group(1)) if m else 0

    r.rps = _float(r"Requests/sec:\s+([\d.]+)")
    r.avg_ms = _float(r"Average:\s+([\d.]+) secs") * 1000
    r.slowest_ms = _float(r"Slowest:\s+([\d.]+) secs") * 1000
    r.fastest_ms = _float(r"Fastest:\s+([\d.]+) secs") * 1000

    # Latency percentiles (hey outputs "%%" on some platforms)
    r.p50_ms = _float(r"50%+\s+in ([\d.]+) secs") * 1000
    r.p95_ms = _float(r"95%+\s+in ([\d.]+) secs") * 1000
    r.p99_ms = _float(r"99%+\s+in ([\d.]+) secs") * 1000

    # Status code distribution — sum all 2xx as success
    success = 0
    for m in re.finditer(r"\[(\d{3})\]\s+(\d+) responses", raw):
        code, count = int(m.group(1)), int(m.group(2))
        if 200 <= code < 300:
            success += count
        r.total_requests += count

    if r.total_requests == 0:
        # Fallback: try "Total:" line
        m = re.search(r"Total:\s+([\d.]+) secs", raw)
        if m:
            r.total_requests = _int(r"(\d+) requests in")

    r.success_requests = success
    r.error_rate = (
        (r.total_requests - success) / r.total_requests * 100
        if r.total_requests > 0
        else 100.0
    )

    return r


# ── Health check ──────────────────────────────────────────────────────────────
def check_server(url: str, name: str) -> bool:
    """Check server by TCP connect to host:port (avoids relying on root path status)."""
    import socket
    from urllib.parse import urlparse
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=3):
            return True
    except Exception:
        return False


# ── Table printer ─────────────────────────────────────────────────────────────
def print_comparison(nest_results: list[HeyResult], py_results: list[HeyResult]):
    sep = "─"

    print()
    print("=" * 90)
    print("  BENCHMARK RESULTS: NestJS  vs  Python / FastAPI")
    print("=" * 90)

    metrics = [
        ("Requests/sec", "rps", "{:.1f}"),
        ("Avg latency (ms)", "avg_ms", "{:.1f}"),
        ("p50 latency (ms)", "p50_ms", "{:.1f}"),
        ("p95 latency (ms)", "p95_ms", "{:.1f}"),
        ("p99 latency (ms)", "p99_ms", "{:.1f}"),
        ("Slowest (ms)", "slowest_ms", "{:.1f}"),
        ("Error rate (%)", "error_rate", "{:.1f}"),
    ]

    header = f"{'Metric':<22} {'NestJS':>12} {'Python':>12}   {'Winner':>10}"
    row_sep = sep * len(header)

    for nest, py in zip(nest_results, py_results):
        print()
        print(f"  Scenario: {nest.scenario}  ({nest.total_requests} req, concurrency auto)")
        print(f"  {row_sep}")
        print(f"  {header}")
        print(f"  {row_sep}")

        for label, attr, fmt in metrics:
            nv = getattr(nest, attr)
            pv = getattr(py, attr)

            # For latency/error, lower is better; for RPS, higher is better
            lower_better = attr != "rps"
            if lower_better:
                winner = "NestJS" if nv < pv else ("Python" if pv < nv else "tie")
            else:
                winner = "NestJS" if nv > pv else ("Python" if pv > nv else "tie")

            nf = fmt.format(nv)
            pf = fmt.format(pv)
            print(f"  {label:<22} {nf:>12} {pf:>12}   {winner:>10}")

        print(f"  {row_sep}")

    print()
    print("=" * 90)

    # Overall summary
    nest_wins = 0
    py_wins = 0
    for nest, py in zip(nest_results, py_results):
        for _, attr, _ in metrics:
            nv = getattr(nest, attr)
            pv = getattr(py, attr)
            lower_better = attr != "rps"
            if lower_better:
                if nv < pv:
                    nest_wins += 1
                elif pv < nv:
                    py_wins += 1
            else:
                if nv > pv:
                    nest_wins += 1
                elif pv > nv:
                    py_wins += 1

    overall = "NestJS" if nest_wins > py_wins else ("Python" if py_wins > nest_wins else "Tie")
    print(f"  Overall: NestJS {nest_wins} wins  |  Python {py_wins} wins  →  {overall} leads")
    print("=" * 90)
    print()


# ── Save raw results ──────────────────────────────────────────────────────────
def save_results(results: list[HeyResult], path: Path):
    lines = []
    for r in results:
        lines.append(f"=== {r.api} | {r.scenario} ===\n")
        lines.append(r.raw)
        lines.append("\n")
    path.write_text("".join(lines))
    print(f"  Raw results saved → {path}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    # 1. Check hey is installed
    if not shutil.which("hey"):
        print("ERROR: 'hey' not found. Install with: brew install hey")
        sys.exit(1)

    # 2. Seed if requested or if no data found
    if "--seed" in sys.argv:
        print("Seeding database (--seed flag)...")
        from scripts.seed import seed
        ids_from_seed = seed()
        print()
    else:
        ids_from_seed = None

    # 3. Get live IDs — auto-seed if DB has no data
    print("Reading live MongoDB IDs...")
    try:
        ids = get_live_ids()
    except RuntimeError:
        print("  No seed data found — auto-seeding now...")
        from scripts.seed import seed
        ids_from_seed = seed()
        print()
        ids = get_live_ids()

    loc_id = ids["locationId"]
    origin_id = ids["originId"]
    menu_id = ids["menuId"]

    print(f"  locationId = {loc_id}")
    print(f"  originId   = {origin_id}")
    print(f"  menuId     = {menu_id}")
    print()

    # 4. Build payloads
    nest_payload = build_nest_payload(loc_id, origin_id, menu_id)
    py_payload = build_python_payload(origin_id, menu_id)

    # 5. Health checks
    print("Checking servers...")
    nest_ok = check_server(NEST_BASE, "NestJS")
    py_ok = check_server(PY_BASE, "Python")

    print(f"  NestJS ({NEST_BASE}): {'OK' if nest_ok else 'NOT RESPONDING'}")
    print(f"  Python ({PY_BASE}):   {'OK' if py_ok else 'NOT RESPONDING'}")
    print()

    if not nest_ok:
        print("WARNING: NestJS server not responding. NestJS results will be empty.")
    if not py_ok:
        print("WARNING: Python server not responding. Python results will be empty.")

    if not nest_ok and not py_ok:
        print("ERROR: Both servers down. Start them and retry.")
        sys.exit(1)

    # 6. Run benchmarks
    nest_results: list[HeyResult] = []
    py_results: list[HeyResult] = []

    for scenario in SCENARIOS:
        name = scenario["name"]
        n = scenario["requests"]
        c = scenario["concurrency"]

        print(f"Running: {name}  ({n} requests, {c} concurrent) ...")

        if nest_ok:
            print(f"  → NestJS  {NEST_ENDPOINT}")
            raw = run_hey(NEST_ENDPOINT, nest_payload, n, c)
            nest_results.append(parse_hey(raw, name, "NestJS"))
        else:
            nest_results.append(HeyResult(scenario=name, api="NestJS"))

        if py_ok:
            print(f"  → Python  {PY_ENDPOINT}")
            raw = run_hey(PY_ENDPOINT, py_payload, n, c)
            py_results.append(parse_hey(raw, name, "Python"))
        else:
            py_results.append(HeyResult(scenario=name, api="Python"))

        print()

    # 7. Print comparison
    print_comparison(nest_results, py_results)

    # 8. Save raw output
    out_dir = Path(__file__).parent.parent / "bencmarking_prep"
    out_dir.mkdir(exist_ok=True)
    save_results(nest_results, out_dir / "bench_nestjs.txt")
    save_results(py_results, out_dir / "bench_python.txt")
    print()


if __name__ == "__main__":
    main()
