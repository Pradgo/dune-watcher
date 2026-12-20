import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

URL_TEMPLATE = os.environ["URL_TEMPLATE"]
API_KEY = os.environ["API_KEY"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]
THEATRE_URL = "https://www.cineplex.com/fr/theatre/cinema-banque-scotia-montreal"
DAYS_AHEAD = 40
STATE_FILE = Path("seen_dates.json")


def fetch_showtime_counts():
    counts = {}
    session = requests.Session()
    session.headers.update({"Ocp-Apim-Subscription-Key": API_KEY, "Accept": "application/json"})
    for offset in range(DAYS_AHEAD):
        day = (date.today() + timedelta(days=offset)).strftime("%m/%d/%Y")
        response = session.get(URL_TEMPLATE.format(date=day), timeout=15)
        if response.status_code == 204 or not response.content:
            continue
        response.raise_for_status()
        for theatre in response.json():
            for entry in theatre.get("dates", []):
                showtimes = sum(
                    len(experience.get("sessions", []))
                    for movie in entry.get("movies", [])
                    for experience in movie.get("experiences", [])
                )
                if showtimes:
                    counts[entry["startDate"][:10]] = showtimes
    return counts


def notify(new_dates, counts):
    days = sorted(new_dates)
    label = lambda d: datetime.fromisoformat(d).strftime("%d/%m")
    span = label(days[0]) if len(days) == 1 else f"{label(days[0])} → {label(days[-1])}"
    total = sum(counts[d] for d in days)
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=f"{len(days)} new date(s): {span} ({total} showtimes)".encode(),
        headers={"Title": "Dune: new showtimes", "Priority": "urgent", "Click": THEATRE_URL},
        timeout=10,
    )


def main():
    counts = fetch_showtime_counts()
    seen = set(json.loads(STATE_FILE.read_text())) if STATE_FILE.exists() else None
    if seen is not None:
        new_dates = set(counts) - seen
        if new_dates:
            notify(new_dates, counts)
    STATE_FILE.write_text(json.dumps(sorted((seen or set()) | set(counts)), indent=2))


if __name__ == "__main__":
    main()
