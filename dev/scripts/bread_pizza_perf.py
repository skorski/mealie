"""Time the Bread page data and the pizza recommendations on a running Mealie server.

PRD targets: Bread page data in under 500 ms on a 2,000-recipe library, and any pizza
recommendation in about 1 second. The script only reads data, except that it needs
the Baker and pizza data to be in the group already.

    python dev/scripts/bread_pizza_perf.py --url http://localhost:9000 \\
        --username changeme@example.com --password MyPassword --runs 5
"""

import argparse
import statistics
import sys
import time
from collections.abc import Callable

import httpx


def out(line: str = "") -> None:
    sys.stdout.write(line + "\n")


def timed(fn: Callable[[], httpx.Response], runs: int) -> tuple[list[float], httpx.Response]:
    fn().raise_for_status()  # warm up caches once, as a page reload would
    times: list[float] = []
    response = None
    for _ in range(runs):
        start = time.perf_counter()
        response = fn()
        times.append((time.perf_counter() - start) * 1000)
        response.raise_for_status()
    assert response is not None
    return times, response


def report(name: str, times: list[float], extra: str = "") -> float:
    median = statistics.median(times)
    out(f"| {name} | {median:,.0f} | {max(times):,.0f} | {extra} |")
    return median


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:9000")
    parser.add_argument("--username", default="changeme@example.com")
    parser.add_argument("--password", default="MyPassword")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()

    client = httpx.Client(base_url=args.url, timeout=60)
    token = client.post("/api/auth/token", data={"username": args.username, "password": args.password})
    token.raise_for_status()
    client.headers["Authorization"] = f"Bearer {token.json()['access_token']}"

    recipes = client.get("/api/recipes", params={"perPage": 1}).json()["total"]
    out(f"Library: {recipes:,} recipes. Times in ms, {args.runs} runs after one warm-up.\n")
    out("| Request | Median | Max | Notes |")
    out("| --- | ---: | ---: | --- |")

    failures: list[str] = []

    # the Bread page loads the ready breads and the review count
    times, res = timed(
        lambda: client.get("/api/baking/recipes", params={"kind": "bread", "status": "ready", "perPage": -1}),
        args.runs,
    )
    if report("Bread page: ready breads", times, f"{res.json()['total']} breads") >= 500:
        failures.append("Bread page breads")
    times, _ = timed(
        lambda: client.get("/api/baking/recipes", params={"kind": "dough", "status": "needs_review", "perPage": 1}),
        args.runs,
    )
    if report("Bread page: review count", times) >= 500:
        failures.append("Bread page review count")

    styles = {s["key"]: s["id"] for s in client.get("/api/pizza/styles").json()}
    components = {c["key"]: c["id"] for c in client.get("/api/pizza/components").json()}
    cases: list[tuple[str, dict]] = [("Nothing locked", {})]
    cases += [(f"Style {key}", {"styleId": sid}) for key, sid in styles.items()]
    cases.append(("Detroit and cooked tomato", {"styleId": styles["detroit"], "sauceId": components["cooked_tomato"]}))
    cheese_and_topping = {"cheeseId": components["lm_mozz"], "toppingIds": [components["pepperoni"]]}
    cases.append(("Cheese and one topping", cheese_and_topping))
    cases.append(("Vegetarian, nothing locked", {"excludeDietFlags": ["meat", "fish"]}))

    for name, locks in cases:
        body = {"includeWildcards": True, "limit": 5, **locks}
        times, res = timed(lambda body=body: client.post("/api/pizza/recommend", json=body), args.runs)
        data = res.json()
        note = f"{data['candidates']:,} pizzas checked" + (" (shortlist)" if data["shortlisted"] else "")
        if report(f"Recommend: {name}", times, note) > 1500:
            failures.append(f"Recommend {name}")

    out()
    if failures:
        out("Over target: " + ", ".join(failures))
        return 1
    out("All requests are within target.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
