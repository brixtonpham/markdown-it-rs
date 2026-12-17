import time
import pytest

from markdown_it_rs import MarkdownIt, render, render_many, validate_link


def test_commonmark_basics():
    md = MarkdownIt("commonmark")
    assert md.render("# Heading\n\nHello *world* and **bold**.") == (
        "<h1>Heading</h1>\n<p>Hello <em>world</em> and <strong>bold</strong>.</p>\n"
    )
    assert md.render("```python\nx = 1\n```\n") == (
        '<pre><code class="language-python">x = 1\n</code></pre>\n'
    )
    assert md.render("> quoted\n") == "<blockquote>\n<p>quoted</p>\n</blockquote>\n"
    assert md.render("- a\n- b\n") == "<ul>\n<li>a</li>\n<li>b</li>\n</ul>\n"


def test_gfm_tables_strikethrough_and_enable_disable_chaining():
    md = MarkdownIt("commonmark").enable(["table", "strikethrough"])
    out = md.render("~~gone~~\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
    assert "<del>gone</del>" in out
    assert "<table>" in out
    assert "<th>A</th>" in out

    md.disable("strikethrough")
    assert "<del>" not in md.render("~~gone~~")

    with pytest.raises(ValueError, match="unsupported rule"):
        md.enable("nonexistent")
    assert md.enable("nonexistent", ignoreInvalid=True) is md


def test_default_preset_escapes_html_and_commonmark_allows_html():
    raw = '<div class="x">hi</div>'
    assert '<div class="x">hi</div>' in MarkdownIt("commonmark").render(raw)
    escaped = MarkdownIt("default").render(raw)
    assert "<div" not in escaped
    assert "&lt;div" in escaped


def test_xss_url_blocking():
    md = MarkdownIt("default")
    for payload in [
        "[click](javascript:alert(1))",
        "[click](java\tscript:alert(1))",
        "[click](  JaVaScRiPt:alert(1))",
        "[click](vbscript:msgbox(1))",
        "[click](data:text/html,<script>alert(1)</script>)",
        "[click](file:///etc/passwd)",
    ]:
        rendered = md.render(payload)
        assert "href=" not in rendered, f"unsafe href leaked for {payload!r}: {rendered!r}"
        assert "click" in rendered

    assert validate_link("https://example.com/docs")
    assert validate_link("data:image/png;base64,iVBORw0KGgo=")
    assert not validate_link("data:text/html;base64,PHNjcmlwdD4=")
    assert md.validateLink("mailto:dev@example.com")


def test_render_inline_and_breaks_and_typographer():
    md = MarkdownIt("commonmark", {"breaks": True, "typographer": True})
    assert md.renderInline("a *b* `c`") == "a <em>b</em> <code>c</code>"
    assert "<br" in md.render("line1\nline2")
    assert "\u2014" in md.render("hello --- world")


def test_zero_preset_and_unknown_preset():
    md = MarkdownIt("zero")
    assert md.render("# Not a heading\n\n<b>escaped</b>") == (
        "<p># Not a heading</p>\n<p>&lt;b&gt;escaped&lt;/b&gt;</p>\n"
    )
    assert md.renderInline("*literal*") == "*literal*"
    with pytest.raises(ValueError, match="unknown preset"):
        MarkdownIt("does-not-exist")


def test_redos_and_deep_nesting_linear_time():
    md = MarkdownIt("default")
    adversarial = [
        "[a](" * 15_000,
        "*" * 50_000,
        "> " * 1_500 + "leaf",
        "|" * 10_000 + "\n" + "-|" * 5_000,
    ]
    start = time.perf_counter()
    for doc in adversarial:
        out = md.render(doc)
        assert isinstance(out, str)
    elapsed = time.perf_counter() - start
    assert elapsed < 1.0, f"adversarial inputs took too long: {elapsed:.3f}s"


def test_render_many_rayon_matches_sequential():
    docs = [f"# Doc {i}\n\nParagraph with ~~strike~~ and **bold** {i}." for i in range(64)]
    md = MarkdownIt("gfm-like")
    batch = md.render_many(docs)
    seq = [md.render(d) for d in docs]
    assert batch == seq
    assert render_many(docs[:3], preset="gfm-like") == seq[:3]
    assert render("# Hi") == "<h1>Hi</h1>\n"


def test_parity_with_upstream_markdown_it_py():
    upstream = pytest.importorskip("markdown_it")
    cases = [
        "# Title\n\nParagraph with *em* and **strong**.",
        "- one\n- two\n- three\n",
        "> block quote\n",
        "`inline` and [link](https://example.com)",
        "~~strike~~",
    ]
    rs_md = MarkdownIt("gfm-like", {"linkify": False})
    py_md = upstream.MarkdownIt("gfm-like", {"linkify": False})
    for src in cases:
        rs_out = rs_md.render(src).strip()
        py_out = py_md.render(src).strip()
        # pulldown-cmark uses <del> while markdown-it-py uses <s> for strikethrough
        if "~~" in src:
            assert "<del>strike</del>" in rs_out
            assert "<s>strike</s>" in py_out
        else:
            assert rs_out == py_out, f"mismatch on {src!r}: {rs_out!r} != {py_out!r}"
