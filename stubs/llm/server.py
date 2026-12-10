"""Small deterministic provider for local and CI checks."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ALIASES = {"яйца": "яйцо"}
RECIPES = {
    "breakfast": [
        ("Овсянка с яблоком", 10, [("Овсяные хлопья", 70), ("Яблоко", 150), ("Молоко", 150)]),
        ("Рисовая каша с яблоком", 20, [("Рис", 70), ("Яблоко", 150)]),
        ("Яйцо с помидором", 10, [("Яйцо", 100), ("Помидор", 150)]),
        ("Мюсли с яблоком", 10, [("Овсяные хлопья", 70), ("Яблоко", 150)]),
    ],
    "lunch": [
        ("Гречка с курицей", 25, [("Гречка", 90), ("Куриная грудка", 160), ("Морковь", 80)]),
        ("Рис с фасолью", 25, [("Рис", 90), ("Фасоль консервированная", 180), ("Морковь", 80)]),
        ("Гречка с фасолью", 25, [("Гречка", 90), ("Фасоль консервированная", 180), ("Помидор", 150)]),
        ("Салат с фасолью", 10, [("Фасоль консервированная", 180), ("Помидор", 150)]),
    ],
    "dinner": [
        ("Тёплый салат с фасолью", 20, [("Фасоль консервированная", 180), ("Помидор", 150), ("Яйцо", 60)]),
        ("Курица с рисом", 25, [("Куриная грудка", 160), ("Рис", 90), ("Морковь", 80)]),
        ("Гречка с помидором", 20, [("Гречка", 90), ("Помидор", 150)]),
        ("Яйцо с фасолью", 10, [("Яйцо", 100), ("Фасоль консервированная", 180)]),
        ("Салат из овощей", 10, [("Помидор", 150), ("Морковь", 100)]),
    ],
}


def normalized(name: str) -> str:
    lowered = name.strip().lower()
    return ALIASES.get(lowered, lowered)


def demo_days(request: dict) -> list[dict]:
    count = int(request.get("days", 1))
    max_time = int(request.get("max_cook_time_min", 240))
    excluded = {normalized(item) for item in request.get("excluded_products", [])}
    excluded.update(
        normalized(item[4:])
        for item in request.get("restrictions", [])
        if item.lower().startswith("без ")
    )
    preferred = {normalized(item) for item in request.get("preferred_products", [])}
    meals = []
    for meal_type, recipes in RECIPES.items():
        candidates = [
            recipe
            for recipe in recipes
            if recipe[1] <= max_time
            if not any(
                blocked in normalized(name)
                for name, _ in recipe[2]
                for blocked in excluded
                if blocked
            )
        ]
        if not candidates:
            raise ValueError(f"No safe {meal_type} recipe in mock catalogue")
        name, cook_time, ingredients = max(
            candidates,
            key=lambda recipe: sum(
                normalized(ingredient_name) in preferred
                for ingredient_name, _ in recipe[2]
            ),
        )
        meals.append(
            {
                "name": name,
                "meal_type": meal_type,
                "cook_time_min": cook_time,
                "ingredients": [
                    {"name": ingredient_name, "amount_g": amount}
                    for ingredient_name, amount in ingredients
                ],
            }
        )
    return [{"day": day, "meals": meals} for day in range(1, count + 1)]


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "provider": "llm-mock"})
        else:
            self.send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/v1/generate":
            self.send_json(404, {"error": "not_found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length) or b"{}")
        try:
            days = demo_days(request)
        except ValueError:
            self.send_json(422, {"error": "No safe mock recipe for these exclusions"})
            return
        self.send_json(200, {"days": days, "retry_count": 0})

    def log_message(self, format: str, *args: object) -> None:
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
