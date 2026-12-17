def render_html(
    src: str,
    html: bool = True,
    breaks: bool = False,
    typographer: bool = False,
    tables: bool = False,
    strikethrough: bool = False,
    tasklists: bool = False,
    zero_mode: bool = False,
) -> str: ...

def render_inline_html(
    src: str,
    html: bool = True,
    breaks: bool = False,
    typographer: bool = False,
    tables: bool = False,
    strikethrough: bool = False,
    tasklists: bool = False,
    zero_mode: bool = False,
) -> str: ...

def render_many_html(
    docs: list[str],
    html: bool = True,
    breaks: bool = False,
    typographer: bool = False,
    tables: bool = False,
    strikethrough: bool = False,
    tasklists: bool = False,
    zero_mode: bool = False,
) -> list[str]: ...

def validate_link_url(url: str) -> bool: ...

def preset_defaults(preset: str) -> tuple[bool, bool, bool, bool, bool, bool, bool]: ...
