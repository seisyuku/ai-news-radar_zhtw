from scripts.aibase_source import aibase_article_key


def test_article_key_matches_old_and_current_language_routes_only():
    urls = ["https://www.aibase.com/news/16460", "https://news.aibase.com/tw/news/16460",
            "https://news.aibase.com/news/16460?utm_source=test"]
    assert [aibase_article_key(url) for url in urls] == ["16460"] * 3
    assert aibase_article_key("https://example.com/news/16460") is None
