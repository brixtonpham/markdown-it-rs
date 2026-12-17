"""Honest benchmark comparing markdown-it-rs against upstream markdown-it-py."""

from __future__ import annotations

import statistics
import time

from markdown_it import MarkdownIt as PyMarkdownIt
from markdown_it_rs import MarkdownIt as RsMarkdownIt

SAMPLE_SECTION = """\
## Release Notes

This release improves **throughput**, fixes *edge-case* escaping, and adds `O(n)` parsing.

- Item one with [documentation](https://example.com/docs)
- Item two with ~~deprecated~~ replacement
- Item three with `inline_code()`

| Metric | Before | After |
|--------|-------:|------:|
| P50 ms |   12.4 |   0.4 |
| P99 ms |   48.2 |   1.1 |

```python
def render_doc(src: str) -> str:
    return MarkdownIt("gfm-like").render(src)
```

> Blockquote with **nested** emphasis and a [safe link](https://example.org).
"""


def bench(fn, iterations: int = 50, warmup: int = 5) -> float:
    for _ in range(warmup):
        fn()
    times = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(times)


def main() -> None:
    rs_md = RsMarkdownIt("gfm-like", {"linkify": False})
    py_md = PyMarkdownIt("gfm-like", {"linkify": False})

    small = SAMPLE_SECTION
    medium = "\n\n".join([SAMPLE_SECTION] * 10)
    large = "\n\n".join([SAMPLE_SECTION] * 50)
    batch = [medium] * 100

    print(f"{'Workload':<28} {'markdown-it-py (ms)':>20} {'markdown-it-rs (ms)':>20} {'Speedup':>10}")
    print("-" * 82)
    for label, doc, iters in [
        ("Small doc (~0.6 KB)", small, 200),
        ("Medium doc (~6 KB)", medium, 60),
        ("Large doc (~30 KB)", large, 20),
    ]:
        t_py = bench(lambda d=doc: py_md.render(d), iterations=iters)
        t_rs = bench(lambda d=doc: rs_md.render(d), iterations=iters)
        print(f"{label:<28} {t_py:>20.3f} {t_rs:>20.3f} {t_py / t_rs:>9.1f}x")

    t_py_batch = bench(lambda: [py_md.render(d) for d in batch], iterations=10, warmup=2)
    t_rs_batch = bench(lambda: rs_md.render_many(batch), iterations=10, warmup=2)
    print(
        f"{'Batch 100x6KB (Rayon)':<28} {t_py_batch:>20.3f} {t_rs_batch:>20.3f} {t_py_batch / t_rs_batch:>9.1f}x"
    )


if __name__ == "__main__":
    main()
