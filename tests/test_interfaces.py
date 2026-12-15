import httpx
import pytest

from wechat_article_reader import Article, cli, mcp_server, read_article, WeChatReaderError, FetchResult, PageStatus


def test_batch_limit(monkeypatch):
    monkeypatch.setattr(mcp_server, "_render", lambda *args: pytest.fail("Unexpected request"))
    assert "20" in mcp_server.read_wechat_articles(["https://mp.weixin.qq.com/s/test"] * 21)


def test_image_download_partial(monkeypatch, tmp_path, capsys):
    urls = ["https://mmbiz.qpic.cn/test/0", "https://mmbiz.qpic.cn/missing/0"]
    post = Article("https://mp.weixin.qq.com/s/test", markdown="\n".join(f"![]({u})" for u in urls), images=urls)
    monkeypatch.setattr(cli, "read_article", lambda *args, **kwargs: post)

    def mock_get(client, url):
        request = httpx.Request("GET", url)
        if url == urls[0]:
            return httpx.Response(200, request=request, content=b"GIF89a", headers={"Content-Type": "image/gif"})
        return httpx.Response(200, request=request, text="<html>unavailable</html>")

    monkeypatch.setattr(httpx.Client, "get", mock_get)
    output = tmp_path / "post.md"
    result = cli._read([post.url, "--images", str(tmp_path / "images"), "-o", str(output)])
    assert result == 6
    assert "1/2" in capsys.readouterr().err
    md = output.read_text(encoding="utf-8")
    assert "](images/001_" in md and urls[1] in md
    assert len(list((tmp_path / "images").iterdir())) == 1


def test_title_only_is_incomplete(monkeypatch):
    url = "https://mp.weixin.qq.com/s/test"
    page = FetchResult(url, url, '<meta property="og:title" content="Only title">', PageStatus.OK)
    monkeypatch.setattr("wechat_article_reader.fetch", lambda *args, **kwargs: page)
    with pytest.raises(WeChatReaderError):
        read_article(url)
