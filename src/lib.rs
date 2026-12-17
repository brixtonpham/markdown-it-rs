#![forbid(unsafe_code)]

use pulldown_cmark::{CowStr, Event, Options, Parser, Tag, TagEnd};
use rayon::prelude::*;

/// Rendering configuration mirroring `markdown-it-py` options and rule toggles.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RenderConfig {
    pub html: bool,
    pub breaks: bool,
    pub typographer: bool,
    pub tables: bool,
    pub strikethrough: bool,
    pub tasklists: bool,
    pub zero_mode: bool,
}

impl Default for RenderConfig {
    fn default() -> Self {
        Self::from_preset("commonmark").expect("commonmark is a valid preset")
    }
}

impl RenderConfig {
    pub fn from_preset(preset: &str) -> Result<Self, String> {
        match preset {
            "commonmark" => Ok(Self {
                html: true,
                breaks: false,
                typographer: false,
                tables: false,
                strikethrough: false,
                tasklists: false,
                zero_mode: false,
            }),
            "default" => Ok(Self {
                html: false,
                breaks: false,
                typographer: false,
                tables: true,
                strikethrough: true,
                tasklists: false,
                zero_mode: false,
            }),
            "gfm-like" | "js-default" => Ok(Self {
                html: preset == "gfm-like",
                breaks: false,
                typographer: false,
                tables: true,
                strikethrough: true,
                tasklists: preset == "gfm-like",
                zero_mode: false,
            }),
            "zero" => Ok(Self {
                html: false,
                breaks: false,
                typographer: false,
                tables: false,
                strikethrough: false,
                tasklists: false,
                zero_mode: true,
            }),
            other => Err(format!(
                "unknown preset '{other}'; expected one of 'commonmark', 'default', 'gfm-like', 'js-default', 'zero'"
            )),
        }
    }

    fn parser_options(&self) -> Options {
        let mut opts = Options::empty();
        if self.tables {
            opts.insert(Options::ENABLE_TABLES);
        }
        if self.strikethrough {
            opts.insert(Options::ENABLE_STRIKETHROUGH);
        }
        if self.tasklists {
            opts.insert(Options::ENABLE_TASKLISTS);
        }
        if self.typographer {
            opts.insert(Options::ENABLE_SMART_PUNCTUATION);
        }
        opts
    }
}

/// Validates a URL using `markdown-it-py`'s safe-link policy.
///
/// Rejects `javascript:`, `vbscript:`, `file:`, and non-image `data:` URLs,
/// stripping ASCII control characters and whitespace before scheme inspection
/// so obfuscated payloads like `java\tscript:alert(1)` are blocked.
#[must_use]
pub fn validate_link(url: &str) -> bool {
    let normalized: String = url
        .chars()
        .filter(|c| !c.is_ascii_control() && !c.is_whitespace())
        .collect::<String>()
        .to_ascii_lowercase();

    if normalized.starts_with("javascript:")
        || normalized.starts_with("vbscript:")
        || normalized.starts_with("file:")
    {
        return false;
    }
    if let Some(rest) = normalized.strip_prefix("data:") {
        return rest.starts_with("image/png;base64,")
            || rest.starts_with("image/gif;base64,")
            || rest.starts_with("image/jpeg;base64,")
            || rest.starts_with("image/webp;base64,");
    }
    true
}

fn escape_html(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            _ => out.push(ch),
        }
    }
    out
}

fn render_zero(src: &str, inline: bool) -> String {
    if src.is_empty() {
        return String::new();
    }
    let normalized = src.replace("\r\n", "\n").replace('\r', "\n");
    if inline {
        return escape_html(&normalized);
    }
    let mut out = String::with_capacity(normalized.len() + 16);
    for para in normalized.split("\n\n") {
        let trimmed = para.trim();
        if trimmed.is_empty() {
            continue;
        }
        out.push_str("<p>");
        out.push_str(&escape_html(trimmed));
        out.push_str("</p>\n");
    }
    out
}

/// Renders Markdown to HTML according to `config`.
#[must_use]
pub fn render(src: &str, config: &RenderConfig) -> String {
    if config.zero_mode {
        return render_zero(src, false);
    }
    let parser = Parser::new_ext(src, config.parser_options());
    let events = transform_events(parser, config);
    let mut html_out = String::with_capacity(src.len().saturating_add(src.len() / 2));
    pulldown_cmark::html::push_html(&mut html_out, events.into_iter());
    html_out
}

/// Renders inline Markdown without a wrapping `<p>...</p>` block.
#[must_use]
pub fn render_inline(src: &str, config: &RenderConfig) -> String {
    if config.zero_mode {
        return render_zero(src, true);
    }
    let full = render(src, config);
    let trimmed = full.trim_end_matches('\n');
    if let Some(inner) = trimmed
        .strip_prefix("<p>")
        .and_then(|s| s.strip_suffix("</p>"))
    {
        if !inner.contains("</p>") {
            return inner.to_string();
        }
    }
    trimmed.to_string()
}

/// Renders a batch of Markdown documents in parallel using Rayon.
#[must_use]
pub fn render_many(docs: &[String], config: &RenderConfig) -> Vec<String> {
    if docs.len() < 4 {
        return docs.iter().map(|doc| render(doc, config)).collect();
    }
    docs.par_iter().map(|doc| render(doc, config)).collect()
}

fn transform_events<'a>(parser: Parser<'a>, config: &RenderConfig) -> Vec<Event<'a>> {
    let mut out = Vec::new();
    let mut blocked_link_depth: usize = 0;

    for event in parser {
        match event {
            Event::SoftBreak if config.breaks => out.push(Event::HardBreak),
            Event::Html(raw) | Event::InlineHtml(raw) if !config.html => {
                out.push(Event::Text(raw));
            }
            Event::Start(Tag::Link {
                link_type,
                dest_url,
                title,
                id,
            }) => {
                if validate_link(&dest_url) {
                    out.push(Event::Start(Tag::Link {
                        link_type,
                        dest_url,
                        title,
                        id,
                    }));
                } else {
                    blocked_link_depth += 1;
                }
            }
            Event::End(TagEnd::Link) if blocked_link_depth > 0 => {
                blocked_link_depth -= 1;
            }
            Event::Start(Tag::Image {
                link_type,
                dest_url,
                title,
                id,
            }) => {
                let safe_url = if validate_link(&dest_url) {
                    dest_url
                } else {
                    CowStr::Borrowed("")
                };
                out.push(Event::Start(Tag::Image {
                    link_type,
                    dest_url: safe_url,
                    title,
                    id,
                }));
            }
            other => out.push(other),
        }
    }
    out
}

#[cfg(feature = "python")]
mod py_bindings {
    use super::*;
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;

    #[pyfunction]
    #[pyo3(signature = (src, html=true, breaks=false, typographer=false, tables=false, strikethrough=false, tasklists=false, zero_mode=false))]
    #[allow(clippy::too_many_arguments)]
    fn render_html(
        src: &str,
        html: bool,
        breaks: bool,
        typographer: bool,
        tables: bool,
        strikethrough: bool,
        tasklists: bool,
        zero_mode: bool,
    ) -> String {
        let cfg = RenderConfig {
            html,
            breaks,
            typographer,
            tables,
            strikethrough,
            tasklists,
            zero_mode,
        };
        render(src, &cfg)
    }

    #[pyfunction]
    #[pyo3(signature = (src, html=true, breaks=false, typographer=false, tables=false, strikethrough=false, tasklists=false, zero_mode=false))]
    #[allow(clippy::too_many_arguments)]
    fn render_inline_html(
        src: &str,
        html: bool,
        breaks: bool,
        typographer: bool,
        tables: bool,
        strikethrough: bool,
        tasklists: bool,
        zero_mode: bool,
    ) -> String {
        let cfg = RenderConfig {
            html,
            breaks,
            typographer,
            tables,
            strikethrough,
            tasklists,
            zero_mode,
        };
        render_inline(src, &cfg)
    }

    #[pyfunction]
    #[pyo3(signature = (docs, html=true, breaks=false, typographer=false, tables=false, strikethrough=false, tasklists=false, zero_mode=false))]
    #[allow(clippy::too_many_arguments)]
    fn render_many_html(
        py: Python<'_>,
        docs: Vec<String>,
        html: bool,
        breaks: bool,
        typographer: bool,
        tables: bool,
        strikethrough: bool,
        tasklists: bool,
        zero_mode: bool,
    ) -> Vec<String> {
        let cfg = RenderConfig {
            html,
            breaks,
            typographer,
            tables,
            strikethrough,
            tasklists,
            zero_mode,
        };
        py.detach(move || render_many(&docs, &cfg))
    }

    #[pyfunction]
    fn validate_link_url(url: &str) -> bool {
        validate_link(url)
    }

    #[pyfunction]
    fn preset_defaults(preset: &str) -> PyResult<(bool, bool, bool, bool, bool, bool, bool)> {
        let cfg = RenderConfig::from_preset(preset).map_err(PyValueError::new_err)?;
        Ok((
            cfg.html,
            cfg.breaks,
            cfg.typographer,
            cfg.tables,
            cfg.strikethrough,
            cfg.tasklists,
            cfg.zero_mode,
        ))
    }

    #[pymodule]
    fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(render_html, m)?)?;
        m.add_function(wrap_pyfunction!(render_inline_html, m)?)?;
        m.add_function(wrap_pyfunction!(render_many_html, m)?)?;
        m.add_function(wrap_pyfunction!(validate_link_url, m)?)?;
        m.add_function(wrap_pyfunction!(preset_defaults, m)?)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn commonmark_and_gfm_rendering() {
        let cm = RenderConfig::from_preset("commonmark").unwrap();
        assert_eq!(
            render("# Hello *world*", &cm),
            "<h1>Hello <em>world</em></h1>\n"
        );

        let gfm = RenderConfig::from_preset("gfm-like").unwrap();
        let out = render("~~old~~\n\n| a | b |\n|---|---|\n| 1 | 2 |\n", &gfm);
        assert!(out.contains("<del>old</del>"));
        assert!(out.contains("<table>"));
    }

    #[test]
    fn escapes_raw_html_and_blocks_xss_urls() {
        let cfg = RenderConfig::from_preset("default").unwrap();
        let out = render(
            "<script>alert(1)</script>\n\n[click](java\tscript:alert(1))",
            &cfg,
        );
        assert!(!out.contains("<script>"));
        assert!(out.contains("&lt;script&gt;"));
        assert!(!out.contains("javascript:"));
        assert!(out.contains("click"));
    }

    #[test]
    fn allows_safe_data_images_and_blocks_data_html() {
        assert!(validate_link("data:image/png;base64,iVBORw0KGgo="));
        assert!(!validate_link("data:text/html,<script>alert(1)</script>"));
        assert!(!validate_link("vbscript:msgbox(1)"));
        assert!(!validate_link("file:///etc/passwd"));
    }

    #[test]
    fn render_inline_strips_single_paragraph_wrapper() {
        let cfg = RenderConfig::default();
        assert_eq!(
            render_inline("**bold** and `code`", &cfg),
            "<strong>bold</strong> and <code>code</code>"
        );
    }

    #[test]
    fn render_many_matches_sequential_render() {
        let cfg = RenderConfig::from_preset("gfm-like").unwrap();
        let docs: Vec<String> = (0..16).map(|i| format!("# Doc {i}\n\n~~x~~")).collect();
        let batch = render_many(&docs, &cfg);
        let seq: Vec<String> = docs.iter().map(|d| render(d, &cfg)).collect();
        assert_eq!(batch, seq);
    }
}
