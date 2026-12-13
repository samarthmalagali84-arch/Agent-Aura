from __future__ import annotations

import time
import unittest
from datetime import datetime, timedelta, timezone
from email.message import Message
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from actions import web_search
from actions import background_monitor


_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <item>
      <title>Karnataka water project update - The Hindu</title>
      <link>https://news.google.com/rss/articles/karnataka-water-project</link>
      <pubDate>Wed, 21 Oct 2026 08:30:00 GMT</pubDate>
      <source url="https://www.thehindu.com">The Hindu</source>
    </item>
  </channel>
</rss>
"""


class NewsFetchingTests(unittest.TestCase):
    def setUp(self) -> None:
        with web_search._NEWS_CACHE_LOCK:
            web_search._NEWS_CACHE.clear()
        web_search._RSS_RETRY_AFTER = 0.0

    def test_rss_results_preserve_source_link_and_publication_time(self) -> None:
        with patch.object(web_search, "urlopen", return_value=BytesIO(_RSS)) as open_url:
            result = web_search._news("Karnataka India", region="in-en")

        request = open_url.call_args.args[0]
        query = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(query["hl"], ["en-IN"])
        self.assertEqual(query["gl"], ["IN"])
        self.assertIn("LIVE NEWS", result)
        self.assertIn("Karnataka water project update", result)
        self.assertIn("Source: The Hindu", result)
        self.assertIn("Published: 2026-10-21 08:30 UTC", result)
        self.assertIn("Link: https://news.google.com/rss/articles/karnataka-water-project", result)

    def test_recent_success_is_reused_without_another_network_request(self) -> None:
        with patch.object(web_search, "urlopen", return_value=BytesIO(_RSS)):
            web_search._news("Karnataka India", region="in-en")

        with patch.object(web_search, "urlopen", side_effect=AssertionError("unexpected network call")):
            result = web_search._news("Karnataka India", region="in-en")
        self.assertTrue(result.startswith("CACHED NEWS"))
        self.assertIn("live feeds were not requested", result)

    def test_ddg_news_is_the_non_ai_fallback(self) -> None:
        article = {
            "title": "India policy announcement",
            "source": "Example News",
            "published": "2026-10-21T09:00:00Z",
            "url": "https://example.test/article",
        }
        with (
            patch.object(web_search, "_google_news_rss", return_value=[]),
            patch.object(web_search, "_ddg_news", return_value=[article]),
            patch.object(web_search, "_gemini_search") as gemini,
        ):
            result = web_search._news("India policy")

        self.assertTrue(result.startswith("LIVE NEWS"))
        self.assertIn("Source: Example News", result)
        self.assertIn("Published: 2026-10-21T09:00:00Z", result)
        self.assertIn("Link: https://example.test/article", result)
        gemini.assert_not_called()

    def test_stale_cache_is_labeled_and_unavailable_news_is_explicit(self) -> None:
        query = "Karnataka local"
        key = f"wt-wt:{query.lower()}"
        article = {
            "title": "Older report",
            "source": "Example News",
            "url": "https://example.test/older",
            "published": "2026-10-19T09:00:00Z",
        }
        old = datetime.now(timezone.utc) - timedelta(minutes=30)
        web_search._NEWS_CACHE[key] = (
            time.monotonic() - web_search._NEWS_CACHE_TTL - 60,
            old,
            [article],
        )
        with (
            patch.object(web_search, "_google_news_rss", return_value=[]),
            patch.object(web_search, "_ddg_news", return_value=[]),
            patch.object(web_search, "_regional_news_rss", return_value=[]),
        ):
            result = web_search._news(query)
        self.assertTrue(result.startswith("STALE NEWS"))
        self.assertIn("Do not treat them as breaking news", result)
        self.assertIn("Published: 2026-10-19T09:00:00Z", result)

        with (
            patch.object(web_search, "_google_news_rss", return_value=[]),
            patch.object(web_search, "_ddg_news", return_value=[]),
            patch.object(web_search, "_regional_news_rss", return_value=[]),
        ):
            unavailable = web_search._news("No matching local story")
        self.assertTrue(unavailable.startswith("News unavailable:"))

    def test_transient_rss_failure_retries_once(self) -> None:
        with (
            patch.object(web_search, "urlopen",
                         side_effect=[URLError("temporary"), BytesIO(_RSS)]) as open_url,
            patch.object(web_search.time, "sleep"),
        ):
            articles = web_search._google_news_rss("Karnataka India")
        self.assertEqual(open_url.call_count, 2)
        self.assertEqual(len(articles), 1)

    def test_rate_limited_rss_source_is_cooled_down(self) -> None:
        limited = HTTPError(
            "https://news.google.com/rss", 429, "rate limited",
            Message(), BytesIO(),
        )
        with patch.object(web_search, "urlopen", side_effect=limited) as open_url:
            self.assertEqual(web_search._google_news_rss("Karnataka"), [])
            self.assertGreater(web_search._RSS_RETRY_AFTER, time.monotonic())
        open_url.assert_called_once()

        with patch.object(web_search, "urlopen", side_effect=AssertionError("cooldown ignored")):
            self.assertEqual(web_search._google_news_rss("Karnataka"), [])

    def test_topic_monitor_uses_shared_feed_and_preserves_article_metadata(self) -> None:
        monitors = {
            "karnataka": {
                "topic": "Karnataka",
                "last_check": "",
                "last_hash": "",
            }
        }
        article = {
            "title": "Karnataka assembly update",
            "source": "The Hindu",
            "published": "Wed, 21 Oct 2026 08:30:00 GMT",
            "url": "https://example.test/karnataka",
        }
        with (
            patch.object(background_monitor, "_load", return_value=monitors),
            patch.object(background_monitor, "_save") as save,
            patch.object(web_search, "_fetch_news_articles",
                         return_value=([article], "LIVE", datetime.now(timezone.utc), "")) as fetch,
        ):
            alerts = background_monitor.check_all()

        fetch.assert_called_once_with("Karnataka", max_results=5)
        save.assert_called_once()
        self.assertEqual(len(alerts), 1)
        self.assertIn("Source: The Hindu", alerts[0])
        self.assertIn("Published: 2026-10-21 08:30 UTC", alerts[0])
        self.assertIn("Link: https://example.test/karnataka", alerts[0])

    def test_topic_monitor_backs_off_after_failed_fetch(self) -> None:
        monitors = {
            "karnataka": {
                "topic": "Karnataka",
                "last_check": "",
                "last_hash": "",
            }
        }
        with (
            patch.object(background_monitor, "_load", return_value=monitors),
            patch.object(background_monitor, "_save") as save,
            patch.object(web_search, "_fetch_news_articles",
                         return_value=([], "UNAVAILABLE", datetime.now(timezone.utc), "")) as fetch,
        ):
            self.assertEqual(background_monitor.check_all(), [])
            self.assertIn("retry_after", monitors["karnataka"])
            self.assertEqual(background_monitor.check_all(), [])

        fetch.assert_called_once()
        save.assert_called_once()


if __name__ == "__main__":
    unittest.main()
