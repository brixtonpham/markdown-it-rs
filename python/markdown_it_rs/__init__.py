"""Fast, O(n), XSS/ReDoS-hardened Rust drop-in replacement for markdown-it-py."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ._core import (
    preset_defaults,
    render_html,
    render_inline_html,
    render_many_html,
    validate_link_url,
)

__version__ = "0.1.0"
__all__ = ["MarkdownIt", "render", "render_many", "validate_link", "__version__"]

_KNOWN_RULES = frozenset({"table", "strikethrough", "tasklists"})


class MarkdownIt:
    """Drop-in compatible subset of ``markdown_it.MarkdownIt`` backed by Rust."""

    def __init__(
        self,
        config: str | Mapping[str, Any] = "commonmark",
        options_update: Mapping[str, Any] | None = None,
    ) -> None:
        if isinstance(config, str):
            html, breaks, typographer, tables, strikethrough, tasklists, zero_mode = (
                preset_defaults(config)
            )
            self._preset = config
        elif isinstance(config, Mapping):
            html, breaks, typographer, tables, strikethrough, tasklists, zero_mode = (
                preset_defaults("commonmark")
            )
            self._preset = "custom"
            opts_in = config.get("options", config)
            if isinstance(opts_in, Mapping):
                html = bool(opts_in.get("html", html))
                breaks = bool(opts_in.get("breaks", breaks))
                typographer = bool(opts_in.get("typographer", typographer))
        else:
            raise TypeError(f"config must be a preset name or mapping, got {type(config).__name__}")

        self.options: dict[str, Any] = {
            "html": html,
            "breaks": breaks,
            "typographer": typographer,
            "linkify": False,
            "xhtmlOut": True,
        }
        if options_update:
            self.options.update(options_update)

        self._tables = tables
        self._strikethrough = strikethrough
        self._tasklists = tasklists
        self._zero_mode = zero_mode

    def enable(self, names: str | Iterable[str], ignoreInvalid: bool = False) -> MarkdownIt:
        """Enable one or more rules (e.g. ``'table'``, ``'strikethrough'``)."""
        rule_list = [names] if isinstance(names, str) else list(names)
        for name in rule_list:
            if name == "table":
                self._tables = True
            elif name == "strikethrough":
                self._strikethrough = True
            elif name == "tasklists":
                self._tasklists = True
            elif not ignoreInvalid and name not in _KNOWN_RULES:
                raise ValueError(f"unsupported rule name: {name!r}")
        return self

    def disable(self, names: str | Iterable[str], ignoreInvalid: bool = False) -> MarkdownIt:
        """Disable one or more rules (e.g. ``'table'``, ``'strikethrough'``)."""
        rule_list = [names] if isinstance(names, str) else list(names)
        for name in rule_list:
            if name == "table":
                self._tables = False
            elif name == "strikethrough":
                self._strikethrough = False
            elif name == "tasklists":
                self._tasklists = False
            elif not ignoreInvalid and name not in _KNOWN_RULES:
                raise ValueError(f"unsupported rule name: {name!r}")
        return self

    def validateLink(self, url: str) -> bool:
        """Validate a link URL against XSS schemes."""
        return validate_link_url(url)

    def _flags(self) -> tuple[bool, bool, bool, bool, bool, bool, bool]:
        return (
            bool(self.options.get("html", True)),
            bool(self.options.get("breaks", False)),
            bool(self.options.get("typographer", False)),
            self._tables,
            self._strikethrough,
            self._tasklists,
            self._zero_mode,
        )

    def render(self, src: str, env: Mapping[str, Any] | None = None) -> str:
        """Render Markdown document ``src`` to HTML."""
        _ = env
        return render_html(src, *self._flags())

    def renderInline(self, src: str, env: Mapping[str, Any] | None = None) -> str:
        """Render inline Markdown without a wrapping ``<p>`` tag."""
        _ = env
        return render_inline_html(src, *self._flags())

    def render_many(self, docs: Sequence[str]) -> list[str]:
        """Render a sequence of Markdown documents in parallel across CPU cores (GIL released)."""
        return render_many_html(list(docs), *self._flags())


def render(src: str, preset: str = "commonmark", **options: Any) -> str:
    """Convenience one-shot render helper."""
    return MarkdownIt(preset, options_update=options or None).render(src)


def render_many(docs: Sequence[str], preset: str = "commonmark", **options: Any) -> list[str]:
    """Convenience parallel batch render helper (GIL released via Rayon)."""
    return MarkdownIt(preset, options_update=options or None).render_many(docs)


def validate_link(url: str) -> bool:
    """Validate a URL against XSS schemes."""
    return validate_link_url(url)
