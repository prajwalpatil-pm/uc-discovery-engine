"""Standard row format shared by every source."""
import datetime
import re

COLUMNS = ["id", "source", "date", "text", "rating", "url", "kind", "query_or_sub", "doc_type"]
# Whole-word brand match. Never match "UC" alone or bare "urban" (r/ebikes etc).
BRAND = re.compile(r"\burban\s?(company|clap)\b|\burbancompany\b", re.I)


def iso(utc):
    return datetime.datetime.fromtimestamp(int(utc), datetime.timezone.utc).strftime("%Y-%m-%d")


def row(id, source, text, doc_type, date="", rating="", url="", kind="brand", query_or_sub=""):
    return dict(id=id, source=source, date=date, text=" ".join(str(text).split()),
                rating=rating, url=url, kind=kind, query_or_sub=query_or_sub, doc_type=doc_type)
