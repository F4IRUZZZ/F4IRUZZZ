
import os
import json
import math
from pathlib import Path
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont, ImageFilter

USERNAME = os.environ["GITHUB_USERNAME"]
TOKEN = os.environ["GITHUB_TOKEN"]

WIDTH = 640
HEIGHT = 220
FRAME_COUNT = 24

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_contributions():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now - timedelta(days=365)

    body = json.dumps({
        "query": QUERY,
        "variables": {
            "login": USERNAME,
            "from": start.isoformat(),
            "to": now.isoformat()
        }
    }).encode("utf-8")

    request = Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json"
        }
    )

    with urlopen(request, timeout=30) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(f"GitHub API error: {result['errors']}")

    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError("GitHub user was not found.")

    weeks = user["contributionsCollection"][
        "contributionCalendar"
    ]["weeks"]

    days = {}
    for week in weeks:
        for day in week["contributionDays"]:
            days[day["date"]] = int(day["contributionCount"])

    return days


def calculate_streaks(days):
    daily = {
        datetime.strptime(date, "%Y-%m-%d").date(): count
        for date, count in days.items()
    }

    today = datetime.now(timezone.utc).date()

    # A streak remains active through yesterday.
    end_date = (
        today if daily.get(today, 0) > 0
        else today - timedelta(days=1)
    )

    current = 0
    cursor = end_date

    while daily.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)

    longest = 0
    running = 0

    for date in sorted(daily):
        if daily[date] > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    return current, longest


def get_font(size, bold=False):
    name = (
        "DejaVuSans-Bold.ttf"
        if bold else "DejaVuSans.ttf"
    )

    path = Path("/usr/share/fonts/truetype/dejavu") / name

    if path.exists():
        return ImageFont.truetype(str(path), size)

    return ImageFont.load_default()


def create_streak_gif(current, longest):
    output = Path("assets/streak.gif")
    output.parent.mkdir(parents=True, exist_ok=True)

    title_font = get_font(21, True)
    label_font = get_font(15, True)
    number_font = get_font(58, True)
    footer_font = get_font(12)

    frames = []

    for i in range(FRAME_COUNT):
        pulse = (
            0.5 + 0.5 * math.sin(
                2 * math.pi * i / FRAME_COUNT
            )
        )

        image = Image.new(
            "RGBA",
            (WIDTH, HEIGHT),
            (7, 12, 24, 255)
        )

        # Pulsating blue glow
        glow_layer = Image.new(
            "RGBA",
            (WIDTH, HEIGHT),
            (0, 0, 0, 0)
        )

        glow_draw = ImageDraw.Draw(glow_layer)

        glow_draw.rounded_rectangle(
            (10, 10, 630, 210),
            radius=28,
            outline=(
                65, 145, 255,
                int(65 + pulse * 150)
            ),
            width=10
        )

        glow = glow_layer.filter(
            ImageFilter.GaussianBlur(17)
        )

        image = Image.alpha_composite(image, glow)

        draw = ImageDraw.Draw(image)

        # Main card
        draw.rounded_rectangle(
            (17, 17, 623, 203),
            radius=22,
            fill=(12, 19, 34, 255),
            outline=(40, 85, 145, 255),
            width=2
        )

        # Header
        draw.text(
            (40, 32),
            "GITHUB STREAK",
            font=title_font,
            fill=(110, 180, 255)
        )

        draw.line(
            (40, 68, 600, 68),
            fill=(40, 65, 100),
            width=2
        )

        # Current streak
        draw.text(
            (45, 83),
            "CURRENT STREAK",
            font=label_font,
            fill=(150, 175, 210)
        )

        draw.text(
            (45, 108),
            str(current),
            font=number_font,
            fill=(235, 245, 255)
        )

        draw.text(
            (175, 145),
            "DAYS",
            font=label_font,
            fill=(100, 170, 255)
        )

        # Divider
        draw.line(
            (315, 88, 315, 170),
            fill=(45, 65, 100),
            width=2
        )

        # Longest streak
        draw.text(
            (355, 83),
            "LONGEST STREAK",
            font=label_font,
            fill=(150, 175, 210)
        )

        draw.text(
            (355, 108),
            str(longest),
            font=number_font,
            fill=(100, 185, 255)
        )

        draw.text(
            (485, 145),
            "DAYS",
            font=label_font,
            fill=(100, 170, 255)
        )

        # Footer
        draw.text(
            (40, 180),
            "LAST 365 DAYS  |  UPDATED DAILY",
            font=footer_font,
            fill=(105, 130, 165)
        )

        frames.append(
            image.convert("RGB").convert(
                "P", palette=Image.Palette.ADAPTIVE
            )
        )

    frames[0].save(
        output,
        save_all=True,
        append_images=frames[1:],
        duration=90,
        loop=0,
        optimize=True,
        disposal=2
    )

    print(f"Generated: {output}")


if __name__ == "__main__":
    contributions = fetch_contributions()
    current, longest = calculate_streaks(contributions)

    create_streak_gif(current, longest)

    print(f"Current streak: {current} days")
    print(f"Longest streak: {longest} days")
