import io
import textwrap
from pathlib import Path

from jinja2 import Template
from PIL import Image, ImageDraw, ImageFont

from app.media.element_outline import (
    ElementOutline,
    outline_element,
    plain_inline_math,
    plain_math,
    plain_slide_math,
    split_inline_math,
)
from app.media.slide_spec import (
    SlideDeckSpec,
    SlideSpec,
    ThemeTokens,
    resolve_theme,
    visible_elements,
)

HTML_DECK_TEMPLATE = Template(
    """{% macro math_text(text) %}{% for seg in split_inline_math(text) %}{% if seg.math %}<span class="inline-math" data-latex="{{ seg.text }}">{{ seg.text }}</span>{% else %}{{ seg.text }}{% endif %}{% endfor %}{% endmacro -%}
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ deck.deck_title }}</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous" />
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
  <style>
    :root {
      --bg: {{ theme.background_color }};
      --surface: {{ theme.surface_color }};
      --primary: {{ theme.primary_color }};
      --accent: {{ theme.accent_color }};
      --text: {{ theme.text_color }};
      --muted: {{ theme.muted_text_color }};
      --border: {{ theme.border_color }};
      --code-bg: {{ theme.code_background }};
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: {{ theme.font_family | safe }};
      background: #020617;
      color: var(--text);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      min-height: 100vh;
      padding: 24px;
    }
    .stage {
      width: min(1160px, 100%);
      aspect-ratio: 16 / 9;
      background: var(--bg);
      color: var(--text);
      border-radius: 18px;
      border: 1px solid var(--border);
      box-shadow: 0 25px 60px rgba(0,0,0,0.5);
      overflow: hidden;
      position: relative;
    }
    .accent-bar {
      position: absolute;
      top: 0; left: 0; right: 0;
      height: 7px;
      background: linear-gradient(90deg, var(--primary), var(--accent));
    }
    .slide {
      display: none;
      width: 100%;
      height: 100%;
      padding: 46px 60px 36px;
      flex-direction: column;
      justify-content: space-between;
    }
    .slide.active { display: flex; }
    .slide.layout-title .slide-header {
      text-align: center;
      margin-top: 84px;
    }
    .slide.layout-title .slide-header h1 { font-size: 2.85rem; }
    .meta-kicker {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      font-size: 0.78rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: var(--accent);
      margin-bottom: 8px;
    }
    .bloom-pill {
      padding: 2px 10px;
      border-radius: 999px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 0.72rem;
    }
    .slide-header h1 { font-size: 2.2rem; color: var(--primary); line-height: 1.2; margin-bottom: 6px; }
    .slide-header p { font-size: 1.08rem; color: var(--muted); }
    .slide-body {
      flex: 1;
      display: flex;
      gap: 28px;
      align-items: center;
      margin: 20px 0;
      min-height: 0;
    }
    .col { flex: 1; min-width: 0; max-height: 100%; overflow-y: auto; }
    .element-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 4px solid var(--primary);
      border-radius: 12px;
      padding: 14px 18px;
      margin-bottom: 14px;
    }
    .element-title {
      font-size: 1.05rem;
      font-weight: 700;
      color: var(--primary);
      margin-bottom: 8px;
    }
    .element-line {
      font-size: 1.02rem;
      line-height: 1.45;
      margin-bottom: 6px;
    }
    .element-label {
      font-weight: 600;
      color: var(--accent);
    }
    .inline-math {
      font-family: {{ theme.mono_font_family | safe }};
    }
    .quiz-answer {
      margin-top: 8px;
      padding-top: 8px;
      border-top: 1px solid var(--border);
    }
    .quiz-answer summary {
      cursor: pointer;
      color: var(--primary);
      font-weight: 600;
      margin-bottom: 6px;
    }
    .card {
      background: var(--surface);
      padding: 22px 24px;
      border-radius: 14px;
      border: 1px solid var(--border);
    }
    .formula-box {
      background: var(--surface);
      border-left: 5px solid var(--primary);
      padding: 16px 22px;
      border-radius: 12px;
      font-size: 1.35rem;
      margin-bottom: 16px;
      overflow-x: auto;
    }
    .code-card {
      background: var(--code-bg);
      color: #e2e8f0;
      border-radius: 12px;
      border: 1px solid var(--border);
      margin-bottom: 16px;
      overflow: hidden;
    }
    .code-lang {
      padding: 6px 14px;
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #94a3b8;
      border-bottom: 1px solid rgba(148,163,184,0.18);
    }
    .code-card pre {
      padding: 16px;
      font-family: {{ theme.mono_font_family | safe }};
      font-size: 0.95rem;
      line-height: 1.48;
      white-space: pre-wrap;
    }
    ul { list-style: none; display: flex; flex-direction: column; gap: 12px; font-size: 1.15rem; line-height: 1.48; }
    li::before { content: "▸ "; color: var(--primary); font-weight: bold; }
    .visual { flex: 0.9; display: flex; justify-content: center; align-items: center; }
    .visual img { max-width: 100%; max-height: 340px; border-radius: 14px; border: 2px solid var(--primary); }
    .callout {
      background: var(--surface);
      border-left: 4px solid var(--primary);
      padding: 12px 18px;
      border-radius: 10px;
      font-size: 0.98rem;
      margin-bottom: 12px;
    }
    .slide-footer {
      display: flex;
      justify-content: space-between;
      border-top: 1px solid var(--border);
      padding-top: 10px;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .controls {
      margin-top: 16px;
      display: flex;
      gap: 12px;
      align-items: center;
      color: #e2e8f0;
    }
    button {
      background: #1e293b;
      color: #f8fafc;
      border: 1px solid rgba(148,163,184,0.3);
      padding: 8px 16px;
      border-radius: 8px;
      cursor: pointer;
    }
    button:hover { border-color: #38bdf8; }
    .notes {
      margin-top: 14px;
      width: min(1160px, 100%);
      background: #0f172a;
      border: 1px solid rgba(148,163,184,0.2);
      border-radius: 10px;
      padding: 14px 18px;
      color: #cbd5e1;
      font-size: 0.92rem;
      line-height: 1.5;
    }
  </style>
</head>
<body>
  <div class="stage">
    <div class="accent-bar"></div>
    {% for s in deck.slides %}
    <section
      class="slide layout-{{ s.layout }} {% if loop.first %}active{% endif %}"
      data-notes="{{ (s.speaker_notes or s.narration_script) }}"
      data-script="{{ s.narration_script }}"
      data-audio="{{ s.audio_url or '' }}"
    >
      <div class="slide-header">
        <div class="meta-kicker">
          <span>{{ deck.pedagogical_framework }}</span>
          {% if s.bloom_level %}<span class="bloom-pill">Bloom · {{ s.bloom_level }}</span>{% endif %}
        </div>
        <h1>{{ math_text(s.title) }}</h1>
        {% if s.subtitle %}<p>{{ math_text(s.subtitle) }}</p>{% endif %}
      </div>

      {% if s.layout != "title" %}
      <div class="slide-body">
        {% if s.layout == "two_column" %}
          <div class="col card"><ul>{% for item in s.left_column %}<li>{{ math_text(item) }}</li>{% endfor %}</ul></div>
          <div class="col card"><ul>{% for item in s.right_column %}<li>{{ math_text(item) }}</li>{% endfor %}</ul></div>
        {% else %}
          <div class="col">
            {% if s.formula_latex %}
              <div class="formula-box" data-latex="{{ s.formula_latex }}">
                <code>{{ s.formula_latex }}</code>
              </div>
            {% endif %}
            {% if s.code_block %}
              <div class="code-card">
                {% if s.code_language %}<div class="code-lang">{{ s.code_language }}</div>{% endif %}
                <pre><code>{{ s.code_block }}</code></pre>
              </div>
            {% endif %}
            {% for el in visible_outlines(s) %}
              {% if el.title or el.lines or el.answer %}
              <div class="element-card">
                {% if el.title %}<div class="element-title">{{ el.title }}</div>{% endif %}
                {% for line in el.lines %}
                  {% if line.kind == "formula" %}
                    <div class="element-line">
                      {% if line.label %}<span class="element-label">{{ line.label }}: </span>{% endif %}
                      <div class="formula-box" data-latex="{{ line.text }}"><code>{{ line.text }}</code></div>
                    </div>
                  {% elif line.kind == "code" %}
                    <div class="code-card">
                      {% if line.label %}<div class="code-lang">{{ line.label }}</div>{% endif %}
                      <pre><code>{{ line.text }}</code></pre>
                    </div>
                  {% else %}
                    <div class="element-line">
                      {% if line.label %}<span class="element-label">{{ line.label }}: </span>{% endif %}
                      {% if line.inline_math %}
                        {{ math_text(line.text) }}
                      {% else %}
                        {{ line.text }}
                      {% endif %}
                    </div>
                  {% endif %}
                {% endfor %}
                {% if el.answer %}
                  <details class="quiz-answer">
                    <summary>Hiện đáp án</summary>
                    {% for line in el.answer %}
                      <div class="element-line">
                        {% if line.inline_math %}
                          {{ math_text(line.text) }}
                        {% else %}
                          {{ line.text }}
                        {% endif %}
                      </div>
                    {% endfor %}
                  </details>
                {% endif %}
              </div>
              {% endif %}
            {% endfor %}
            {% if s.bullets %}
              <ul>{% for b in s.bullets %}<li>{{ math_text(b) }}</li>{% endfor %}</ul>
            {% endif %}
          </div>
          {% if s.image_url %}
            <div class="visual"><img src="{{ s.image_url }}" alt="{{ s.title }}" /></div>
          {% endif %}
        {% endif %}
      </div>
      {% endif %}

      <div>
        {% if s.callout %}<div class="callout">{{ math_text(s.callout) }}</div>{% endif %}
        <div class="slide-footer">
          <span>
            {{ deck.deck_title }}
            {% if show_citations and s.source_citations %} · Nguồn: {{ s.source_citations | join(", ") }}{% endif %}
          </span>
          <span>Slide {{ s.slide_number }} / {{ deck.slides | length }}</span>
        </div>
      </div>
    </section>
    {% endfor %}
  </div>
  <div class="controls">
    <button onclick="prev()">← Trước</button>
    <span id="counter">1 / {{ deck.slides | length }}</span>
    <button onclick="next()">Sau →</button>
  </div>
  <div class="notes">
    <div><strong>Ghi chú cho người dạy:</strong> <span id="notes-text"></span></div>
    <div style="margin-top:8px; color:#94a3b8;"><strong>Lời đọc giọng AI:</strong> <span id="script-text"></span></div>
    <audio id="slide-audio" controls style="margin-top:10px; width:100%; display:none;"></audio>
  </div>
  <script>
    const slides = Array.from(document.querySelectorAll(".slide"));
    let idx = 0;
    function renderMath() {
      if (!window.katex) return;
      document.querySelectorAll(".formula-box[data-latex]").forEach((el) => {
        try {
          window.katex.render(el.dataset.latex, el, { displayMode: true, throwOnError: false });
        } catch (_) {}
      });
      document.querySelectorAll(".inline-math[data-latex]").forEach((el) => {
        try {
          window.katex.render(el.dataset.latex, el, { displayMode: false, throwOnError: false });
        } catch (_) {}
      });
    }
    window.addEventListener("load", renderMath);
    function render() {
      slides.forEach((el, i) => el.classList.toggle("active", i === idx));
      document.getElementById("counter").textContent = (idx + 1) + " / " + slides.length;
      const cur = slides[idx];
      document.getElementById("notes-text").textContent = cur?.dataset.notes || "";
      document.getElementById("script-text").textContent = cur?.dataset.script || "";
      const audioEl = document.getElementById("slide-audio");
      const audioSrc = cur?.dataset.audio || "";
      if (audioSrc) {
        audioEl.src = audioSrc;
        audioEl.style.display = "block";
      } else {
        audioEl.pause();
        audioEl.removeAttribute("src");
        audioEl.style.display = "none";
      }
    }
    function prev() { idx = Math.max(0, idx - 1); render(); }
    function next() { idx = Math.min(slides.length - 1, idx + 1); render(); }
    document.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight" || e.key === " ") next();
      if (e.key === "ArrowLeft") prev();
    });
    render();
  </script>
</body>
</html>
""",
    # Chữ trên slide do giáo viên và AI viết: phải hiện thành chữ, không chạy thành mã.
    autoescape=True,
)


def _hex_to_rgb(color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    c = color.lstrip("#")
    if len(c) == 6:
        try:
            return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        except ValueError:
            pass
    return fallback


def _load_font(
    size: int, bold: bool = False, mono: bool = False
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    elif bold:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


class SlideRenderer:
    WIDTH = 1280
    HEIGHT = 720

    def render_html_deck(self, deck: SlideDeckSpec, *, show_citations: bool = True) -> bytes:
        resolved_theme = resolve_theme(deck.theme.name, fallback=deck.theme)
        html = HTML_DECK_TEMPLATE.render(
            deck=deck,
            theme=resolved_theme,
            show_citations=show_citations,
            visible_outlines=lambda s: [outline_element(el) for el in visible_elements(s)],
            split_inline_math=split_inline_math,
        )
        return html.encode("utf-8")

    def render_slide_png(
        self,
        *,
        slide: SlideSpec,
        theme: ThemeTokens,
        deck_title: str,
        total_slides: int,
        generated_image_bytes: bytes | None = None,
        show_citations: bool = True,
    ) -> bytes:
        slide = plain_slide_math(slide)
        resolved = resolve_theme(theme.name, fallback=theme)
        bg = _hex_to_rgb(resolved.background_color, (15, 23, 42))
        surface = _hex_to_rgb(resolved.surface_color, (30, 41, 59))
        primary = _hex_to_rgb(resolved.primary_color, (56, 189, 248))
        accent = _hex_to_rgb(resolved.accent_color, (129, 140, 248))
        text_color = _hex_to_rgb(resolved.text_color, (248, 250, 252))
        muted = _hex_to_rgb(resolved.muted_text_color, (148, 163, 184))
        code_bg = _hex_to_rgb(resolved.code_background, (2, 6, 23))

        canvas = Image.new("RGB", (self.WIDTH, self.HEIGHT), color=bg)
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([(0, 0), (self.WIDTH, 8)], fill=primary)

        title_font = _load_font(44 if slide.layout == "title" else 36, bold=True)
        subtitle_font = _load_font(22, bold=False)
        body_font = _load_font(23, bold=False)
        mono_font = _load_font(19, mono=True)
        footer_font = _load_font(17, bold=False)

        margin_x = 72
        y = 52 if slide.layout != "title" else 170

        for line in textwrap.wrap(slide.title, width=42)[:2]:
            draw.text((margin_x, y), line, fill=primary, font=title_font)
            y += 52

        if slide.subtitle:
            y += 4
            for line in textwrap.wrap(slide.subtitle, width=72)[:2]:
                draw.text((margin_x, y), line, fill=muted, font=subtitle_font)
                y += 30

        y += 22

        if slide.layout == "two_column":
            col_w = (self.WIDTH - margin_x * 2 - 36) // 2
            left_box = (margin_x, y, margin_x + col_w, 570)
            right_box = (margin_x + col_w + 36, y, self.WIDTH - margin_x, 570)
            draw.rounded_rectangle(left_box, radius=16, fill=surface)
            draw.rounded_rectangle(right_box, radius=16, fill=surface)

            self._draw_bullets(
                draw, slide.left_column, margin_x + 24, y + 24, 32, body_font, text_color, primary
            )
            self._draw_bullets(
                draw,
                slide.right_column,
                margin_x + col_w + 60,
                y + 24,
                32,
                body_font,
                text_color,
                primary,
            )
        elif slide.layout != "title":
            has_img = generated_image_bytes is not None
            content_max_x = self.WIDTH - margin_x - (540 if has_img else 0)
            wrap_w = 36 if has_img else 70

            if slide.formula_latex:
                box_h = 68
                draw.rounded_rectangle(
                    [(margin_x, y), (content_max_x, y + box_h)],
                    radius=12,
                    fill=surface,
                    outline=primary,
                    width=2,
                )
                short_eq = textwrap.shorten(slide.formula_latex, width=wrap_w + 10, placeholder="...")
                draw.text((margin_x + 20, y + 22), short_eq, fill=accent, font=mono_font)
                y += box_h + 16

            if slide.code_block:
                code_lines = slide.code_block.splitlines()[:6]
                box_h = 28 + len(code_lines) * 24
                draw.rounded_rectangle(
                    [(margin_x, y), (content_max_x, y + box_h)],
                    radius=12,
                    fill=code_bg,
                    outline=muted,
                    width=1,
                )
                cy = y + 14
                for cline in code_lines:
                    draw.text(
                        (margin_x + 18, cy),
                        cline[: wrap_w + 14],
                        fill=(226, 232, 240),
                        font=mono_font,
                    )
                    cy += 24
                y += box_h + 16

            outlines = [outline_element(el) for el in visible_elements(slide)]
            if outlines:
                max_y = 572 if slide.callout else 652
                y = self._draw_elements(
                    draw,
                    outlines,
                    margin_x,
                    y,
                    content_max_x,
                    max_y,
                    wrap_w,
                    surface=surface,
                    primary=primary,
                    accent=accent,
                    text_color=text_color,
                )

            if slide.bullets and y < 540:
                self._draw_bullets(
                    draw, slide.bullets, margin_x, y + 4, wrap_w, body_font, text_color, primary
                )

            if generated_image_bytes is not None:
                try:
                    gen_img = Image.open(io.BytesIO(generated_image_bytes))
                    has_alpha = gen_img.has_transparency_data
                    gen_img = gen_img.convert("RGBA" if has_alpha else "RGB")
                    gen_img.thumbnail((500, 380))
                    img_x = self.WIDTH - margin_x - gen_img.width
                    img_y = 175
                    draw.rounded_rectangle(
                        [
                            (img_x - 4, img_y - 4),
                            (img_x + gen_img.width + 4, img_y + gen_img.height + 4),
                        ],
                        radius=12,
                        outline=primary,
                        width=3,
                    )
                    mask = gen_img.getchannel("A") if has_alpha else None
                    canvas.paste(gen_img, (img_x, img_y), mask)
                except Exception:
                    pass

        if slide.callout:
            callout_y = 584
            draw.rounded_rectangle(
                [(margin_x, callout_y), (self.WIDTH - margin_x, callout_y + 60)],
                radius=10,
                fill=surface,
                outline=primary,
                width=2,
            )
            short_callout = textwrap.shorten(slide.callout, width=96, placeholder="...")
            draw.text(
                (margin_x + 20, callout_y + 17), short_callout, fill=text_color, font=subtitle_font
            )

        draw.line([(margin_x, 668), (self.WIDTH - margin_x, 668)], fill=muted, width=1)
        footer_left = deck_title[:48]
        if show_citations and slide.source_citations:
            footer_left = f"{footer_left} | Nguồn: {', '.join(slide.source_citations)[:48]}"
        draw.text((margin_x, 678), footer_left, fill=muted, font=footer_font)
        counter = f"Slide {slide.slide_number} / {total_slides}"
        draw.text((self.WIDTH - margin_x - 140, 678), counter, fill=muted, font=footer_font)

        out = io.BytesIO()
        canvas.save(out, format="PNG")
        return out.getvalue()

    @staticmethod
    def _draw_elements(
        draw: ImageDraw.ImageDraw,
        outlines: list[ElementOutline],
        x: int,
        y: int,
        max_x: int,
        max_y: int,
        wrap_width: int,
        *,
        surface: tuple[int, int, int],
        primary: tuple[int, int, int],
        accent: tuple[int, int, int],
        text_color: tuple[int, int, int],
    ) -> int:
        """Vẽ các khối chuyên môn dạng chữ trong khung surface, không đè callout và chân trang."""
        title_font = _load_font(20, bold=True)
        body_font = _load_font(19, bold=False)
        mono_font = _load_font(17, mono=True)
        line_w = max(16, wrap_width - 2)

        for outline in outlines:
            if y + 44 > max_y:
                break
            rows: list[tuple[str, bool, tuple[int, int, int]]] = []
            # Ảnh PNG hiện cả đáp án vì video dự phòng không có bước lộ đáp án.
            for line in (*outline.lines, *outline.answer):
                if line.kind == "code":
                    if line.label:
                        rows.append((f"{line.label}:", False, accent))
                    for cline in line.text.splitlines()[:4]:
                        rows.append((cline[: line_w + 8], True, text_color))
                else:
                    content = (
                        plain_math(line.text)
                        if line.kind == "formula"
                        else plain_inline_math(line.text, enabled=line.inline_math)
                    )
                    full = f"{line.label}: {content}" if line.label else content
                    color = accent if line.kind == "formula" else text_color
                    for wrapped in textwrap.wrap(full, width=line_w)[:3]:
                        rows.append((wrapped, False, color))

            title_h = 26 if outline.title else 0
            avail_h = max_y - y - 20 - title_h
            max_lines = max(0, avail_h // 24)
            if not outline.title and max_lines == 0:
                break
            shown = rows[:max_lines]
            if not outline.title and not shown:
                continue
            box_h = 20 + title_h + len(shown) * 24
            draw.rounded_rectangle(
                [(x, y), (max_x, y + box_h)],
                radius=12,
                fill=surface,
                outline=primary,
                width=1,
            )
            cy = y + 10
            if outline.title:
                short_title = textwrap.shorten(outline.title, width=line_w, placeholder="...")
                draw.text((x + 16, cy), short_title, fill=primary, font=title_font)
                cy += title_h
            for text, is_mono, color in shown:
                draw.text(
                    (x + 16, cy),
                    text,
                    fill=color,
                    font=mono_font if is_mono else body_font,
                )
                cy += 24
            y += box_h + 12
        return y

    @staticmethod
    def _draw_bullets(
        draw: ImageDraw.ImageDraw,
        items: list[str],
        x: int,
        y: int,
        wrap_width: int,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        text_color: tuple[int, int, int],
        accent_color: tuple[int, int, int],
    ) -> None:
        cursor_y = y
        for item in items[:5]:
            if cursor_y > 545:
                break
            lines = textwrap.wrap(item, width=wrap_width)[:3]
            for idx, line in enumerate(lines):
                if idx == 0:
                    draw.text((x, cursor_y), "•", fill=accent_color, font=font)
                draw.text((x + 22, cursor_y), line, fill=text_color, font=font)
                cursor_y += 32
            cursor_y += 12
