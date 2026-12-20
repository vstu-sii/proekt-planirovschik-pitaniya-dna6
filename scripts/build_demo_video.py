"""Build an offline backup video from an already saved, validated demo plan."""

import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "docs/demo/backup-plan.json"
OUTPUT_PATH = ROOT / "docs/demo/backup-demo.mp4"
SIZE = (1280, 720)
GREEN = "#226b49"
INK = "#1c2a22"
MUTED = "#53665a"
CREAM = "#f6f4ec"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    weight = "Bold" if bold else "Regular"
    candidates = [
        f"/usr/share/fonts/truetype/noto/NotoSansDisplay-{weight}.ttf",
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    raise RuntimeError("A font with Cyrillic support is required")


def wrapped(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, width: int):
    lines: list[str] = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and draw.textlength(candidate, font=face) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


def slide(title: str, subtitle: str, rows: list[str], footer: str) -> Image.Image:
    image = Image.new("RGB", SIZE, CREAM)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((56, 44, 1224, 676), radius=30, fill="white")
    draw.rounded_rectangle((56, 44, 1224, 62), radius=9, fill=GREEN)
    draw.text((96, 95), "ЕДА · ПРОСТО", font=font(24, True), fill=GREEN)
    draw.text((96, 146), title, font=font(46, True), fill=INK)
    draw.text((98, 212), subtitle, font=font(25), fill=MUTED)
    y = 287
    for row in rows:
        for line in wrapped(draw, row, font(31), 1030):
            draw.text((112, y), line, font=font(31), fill=INK)
            y += 46
        y += 15
    draw.line((96, 608, 1184, 608), fill="#d5ded6", width=2)
    draw.text((98, 626), footer, font=font(19), fill=MUTED)
    return image


def main() -> None:
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    if not plan.get("validation", {}).get("constraints_valid"):
        raise RuntimeError("Backup plan must pass server-side validation")
    meals = [meal for day in plan["days"] for meal in day["meals"]]
    type_names = {"breakfast": "Завтрак", "lunch": "Обед", "dinner": "Ужин", "snack": "Перекус"}
    shopping = plan["shopping_list"]
    slides = [
        slide(
            "Планировщик питания",
            "Резервная запись для Demo Day · 22 декабря 2026",
            ["Публичное приложение: meal-planner-dna6-web.onrender.com",
             "Сохранённый и проверенный пример из production API."],
            "Этот ролик воспроизводится без Wi-Fi и не выдаётся за live-генерацию.",
        ),
        slide(
            "Запрос пользователя",
            "Профиль и ограничения",
            ["Рост 178 см · вес 78 кг · поддержание веса",
             "Бюджет 3 500 ₽ · 1 день · до 30 минут на блюдо",
             "Исключён арахис"],
            "В обычном сценарии параметры вводятся на публичном сайте.",
        ),
        slide(
            "Сохранённый план",
            f"{len(meals)} блюда · {round(plan['totals']['cost'])} ₽ · проверен сервером",
            [f"{type_names.get(meal['meal_type'], meal['meal_type'])}: {meal['name']}"
             for meal in meals[:4]],
            "Результат заранее сохранён. Нового вызова модели во время ролика нет.",
        ),
        slide(
            "Список покупок",
            f"{len(shopping)} продуктов · общая стоимость {round(plan['totals']['cost'])} ₽",
            [f"{item['name']} — {round(item['amount_g'])} г · {round(item['estimated_cost'])} ₽"
             for item in shopping[:5]],
            "Список рассчитан backend из сохранённого плана.",
        ),
        slide(
            "Если сеть или AI недоступны",
            "План Б для команды",
            ["Показываем понятное сообщение об ошибке и кнопку повтора.",
             "Затем открываем этот локальный ролик с сохранённым примером.",
             "После восстановления связи возвращаемся к публичному сайту."],
            "Резервный пример всегда обозначен как заранее сохранённый.",
        ),
    ]
    with tempfile.TemporaryDirectory(prefix="meal-demo-video-") as temporary:
        directory = Path(temporary)
        concat_lines = []
        for index, image in enumerate(slides):
            path = directory / f"slide-{index}.png"
            image.save(path)
            concat_lines.extend([f"file '{path}'", "duration 4"])
        concat_lines.append(f"file '{directory / f'slide-{len(slides) - 1}.png'}'")
        manifest = directory / "frames.txt"
        manifest.write_text("\n".join(concat_lines) + "\n")
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
             "-i", str(manifest), "-vf", "fps=25,format=yuv420p", "-c:v", "libx264",
             "-movflags", "+faststart", str(OUTPUT_PATH)],
            check=True,
        )
    print(f"Offline video ready: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
