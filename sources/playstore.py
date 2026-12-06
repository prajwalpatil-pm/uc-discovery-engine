"""Play Store reviews via the google-play-scraper library (public pages only)."""
from common import row

APP_ID = "com.urbanclap.urbanclap"  # verify this is the customer app before a big run
COUNT = 500


def collect():
    from google_play_scraper import Sort, reviews  # pip install google-play-scraper
    got, _ = reviews(APP_ID, lang="en", country="in", sort=Sort.NEWEST, count=COUNT)
    return [row("gp:" + r["reviewId"], "playstore", r["content"] or "", "review",
                date=r["at"].strftime("%Y-%m-%d"), rating=r["score"],
                url="https://play.google.com/store/apps/details?id=" + APP_ID)
            for r in got]
