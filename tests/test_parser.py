from pathlib import Path

import pytest

from wechat_article_reader import PageStatus, WeChatReaderError, normalize_url, parse_article, read_article
from wechat_article_reader.fetcher import detect_status, extract_url

FIX = Path(__file__).parent / "fixtures"
URL = "https://mp.weixin.qq.com/s/test"


@pytest.fixture
def article():
    return parse_article((FIX / "article.html").read_text(encoding="utf-8"), URL)


def test_metadata(article):
    assert article.title == "测试文章标题"
    assert article.account == "测试公众号"  # not the `nickname:` object key in page JS
    assert article.author == "张三"
    assert article.publish_time.startswith("2023-11-15T06:13:20")
    assert article.description == "这是一篇测试文章"
    assert article.source_url == "https://example.com/source"
    assert article.account_id == "gh_123456"
    assert article.show_type == "article"


def test_body(article):
    md = article.markdown
    assert "![](https://mmbiz.qpic.cn/mmbiz_png/abc/640?wx_fmt=png)" in md  # data-src, not placeholder
    assert "data:image" not in md
    assert "**加粗**" in md and "****" not in md
    assert "## 小标题\n" in md
    assert "第二段 内容" in md and "\u200b" not in md
    assert "- 要点一" in md
    assert "```python\ndef hello():\n    return 1\n```" in md
    assert "[公众号名片：另一个号]" in md
    assert "[音频：一段音频]" in md
    assert "[视频]" in md
    assert "bad = 1" not in md
    assert article.images == ["https://mmbiz.qpic.cn/mmbiz_png/abc/640?wx_fmt=png"]


def test_picture_carousel_ignores_nested_and_nearby_urls():
    raw = r"""<script>
      window.cgiDataNew = {
        item_show_type: '8',
        create_time: '2026-10-30 17:00',
        content_noencode: '贴图文案\x0a\x0a<a href="https://example.com/topic">#工作台</a>',
        picture_page_info_list: [
          {cdn_url: 'https://mmbiz.qpic.cn/photo-a/0', width: '1200' * 1,
           watermark_info: {cdn_url: 'https://mmbiz.qpic.cn/watermark/0'}},
          {cdn_url: "https://mmbiz.qpic.cn/photo-b/0", alt: 'caption ] }'}
        ],
        recommendation: {cdn_url: 'https://mmbiz.qpic.cn/related/0'}
      }
    </script>"""
    article = parse_article(raw, URL)
    assert article.images == [
        "https://mmbiz.qpic.cn/photo-a/0",
        "https://mmbiz.qpic.cn/photo-b/0",
    ]
    assert "贴图文案" in article.markdown
    assert "[#工作台](https://example.com/topic)" in article.markdown
    assert article.publish_time == "2026-10-30T17:00:00+08:00"
    assert "![第 2 张]" in article.markdown
    assert "watermark" not in article.markdown and "related" not in article.markdown


def test_markdown_header(article):
    out = article.to_markdown()
    assert out.startswith("# 测试文章标题\n")
    assert "公众号：测试公众号 ｜ 作者：张三 ｜ 发布时间：2023-11-15 06:13" in out
    assert f"> 原文：{URL}" in out


@pytest.mark.parametrize(
    "html,status",
    [
        ("<p>当前环境异常，完成验证后即可继续访问。</p>", PageStatus.VERIFY_REQUIRED),
        ("<script>location.href='/mp/secitptpage/verify.html'</script>", PageStatus.VERIFY_REQUIRED),
        ("<div>该内容已被发布者删除</div>", PageStatus.DELETED),
        ("<div>此内容因违规无法查看</div>", PageStatus.BLOCKED),
        ("<div>链接已过期</div>", PageStatus.EXPIRED),
        ('<div class="weui-msg__title warn">参数错误</div>', PageStatus.INVALID),
        ("<html><body></body></html>", PageStatus.UNAVAILABLE),
        ('<div id="js_content"><p>hi</p></div>', PageStatus.OK),
    ],
)
def test_detect_status(html, status):
    assert detect_status(html) == status


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://mp.weixin.qq.com/s/abcDEF_-123", "https://mp.weixin.qq.com/s/abcDEF_-123"),
        ("http://mp.weixin.qq.com/s/abc#rd", "https://mp.weixin.qq.com/s/abc"),
        ("mp.weixin.qq.com/s/abc", "https://mp.weixin.qq.com/s/abc"),
        ("看看这个 https://mp.weixin.qq.com/s/abc 不错", "https://mp.weixin.qq.com/s/abc"),
        (
            "https://mp.weixin.qq.com/s?__biz=MzA%3D&amp;mid=1&amp;idx=2&amp=&sn=x",
            "https://mp.weixin.qq.com/s?__biz=MzA=&mid=1&idx=2&sn=x",
        ),
    ],
)
def test_normalize_url(raw, expected):
    assert normalize_url(raw) == expected


def test_rejects_other_hosts():
    with pytest.raises(ValueError):
        normalize_url("https://example.com/s/abc")
    assert extract_url("no link here") is None


def test_topic_url_explains_to_open_a_post():
    with pytest.raises(ValueError, match="微信话题页"):
        normalize_url("https://mp.weixin.qq.com/mp/appmsgtopic?topic=WorkBuddy")


@pytest.mark.parametrize("prefix", [
    "window.picture_page_info_list = ",
    "var picture_page_info_list = ",
    '"picture_page_info_list": ',
])
def test_picture_list_forms(prefix):
    page = """<script>var item_show_type='8';
        PREFIX[{cdn_url:'https://mmbiz.qpic.cn/a/0',
                 watermark_info:{cdn_url:'https://mmbiz.qpic.cn/watermark'}},
                {"cdn_url":"https://mmbiz.qpic.cn/b/0"}]
        </script>""".replace("PREFIX", prefix)
    post = parse_article(page, URL)
    assert post.images == ["https://mmbiz.qpic.cn/a/0", "https://mmbiz.qpic.cn/b/0"]


def test_rendered_post():
    page = """<div id="page_top_area"><div id="img_list">
        <img class="swiper_item_img" data-src="https://mmbiz.qpic.cn/pic/0">
        </div></div><p id="js_image_desc">图集示例</p>"""
    post = parse_article(page, URL)
    assert post.images == ["https://mmbiz.qpic.cn/pic/0"]
    assert post.show_type == "image"
    assert "图集示例" in post.markdown


def test_no_images_in_json_or_inline_markdown():
    article = parse_article('<div id="js_content">片头<img src="https://mmbiz.qpic.cn/a/0">片尾</div>', URL)
    article.strip_images()
    assert article.to_dict()["images"] == []
    assert "pic.cn" not in article.markdown
    assert "片头" in article.markdown and "片尾" in article.markdown


@pytest.mark.live
def test_live_read():
    try:
        art = read_article("https://mp.weixin.qq.com/s/j8q018Lck1TWHO3NxQDiJQ", browser="never")
    except WeChatReaderError as e:
        pytest.skip(f"WeChat refused this network: {e.status}")
    assert art.title and art.account and len(art.markdown) > 1000
