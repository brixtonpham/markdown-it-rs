# markdown-it-rs

Fast, `O(n)`, XSS/ReDoS-hardened Rust drop-in replacement for Python's [`markdown-it-py`](https://github.com/executablebooks/markdown-it-py) with GIL-released Rayon parallel batch rendering.

## Install

```bash
pip install markdown-it-rs
```

## Quick start

```python
from markdown_it_rs import MarkdownIt

md = MarkdownIt("gfm-like")
html = md.render("# Hello *world*\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")

# Inline rendering (no wrapping <p>)
inline = md.renderInline("**bold** and `code`")

# Parallel batch rendering across CPU cores (GIL released via Rayon)
docs = ["# Doc 1", "# Doc 2", "# Doc 3"]
rendered = md.render_many(docs)
```

## Presets & options

- `"commonmark"` (default): CommonMark strict, `html=True`
- `"default"`: `html=False` (escapes raw HTML), GFM tables & strikethrough enabled
- `"gfm-like"`: `html=True`, GFM tables, strikethrough, and task lists enabled
- `"js-default"`: `html=False`, GFM tables & strikethrough enabled
- `"zero"`: minimal escaped paragraph/text mode

Chainable rule toggles:

```python
md = MarkdownIt("commonmark").enable(["table", "strikethrough"]).disable("strikethrough")
```

## Security & complexity guarantees

- `#![forbid(unsafe_code)]` in the Rust core.
- Linear-time `O(n)` parsing backed by `pulldown-cmark` — immune to quadratic backtracking / ReDoS.
- Blocks `javascript:`, `vbscript:`, `file:`, and non-image `data:` URLs even when obfuscated with ASCII control characters or whitespace (e.g. `java\tscript:alert(1)`).
- Escapes raw HTML when `html=False`.

## Benchmarks

Measured locally on Apple Silicon (CPython 3.12, `python scripts/bench_markdown_it.py`) against `markdown-it-py 4.4.0` (`gfm-like` preset, `linkify=False`):

| Workload | `markdown-it-py` (ms) | `markdown-it-rs` (ms) | Speedup |
|---|---:|---:|---:|
| Small doc (~0.6 KB) | 0.271 | 0.004 | **66.3×** |
| Medium doc (~6 KB) | 2.604 | 0.033 | **77.8×** |
| Large doc (~30 KB) | 13.027 | 0.153 | **85.3×** |
| Batch 100×6 KB (Rayon) | 255.145 | 0.820 | **311.0×** |

## License

MIT
