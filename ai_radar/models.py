from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class NewsItem:
    title: str
    url: str
    source: str
    snippet: str = ""
    published: datetime | None = None
    published_label: str = ""
    query: str = ""
    body: str = ""

