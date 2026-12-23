"""Test vẽ hình khoa học: mẫu TikZ, Tectonic và đổi sang PNG (spec/04 mục 6)."""

import asyncio
import io
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from app.core.config import settings
from app.media.figures import FigureError, render_figure, renderer
from app.media.figures.drawing import graph_context, table_context
from app.media.figures.renderer import Tex, compile_tex, template_environment
from app.media.figures.samples import SAMPLES
from app.media.figures.spec import FunctionGraph, Molecule, VariationTable

# CI đặt REQUIRE_TECTONIC để các test vẽ không bị bỏ qua mà không ai biết.
needs_tectonic = pytest.mark.skipif(
    not shutil.which(settings.TECTONIC_BIN) and not os.environ.get("REQUIRE_TECTONIC"),
    reason="Máy chưa cài Tectonic",
)

FOREVER = r"\documentclass{article}\begin{document}\def\x{\x}\x\end{document}"


def graph(expression, x_min=-5, x_max=5):
    return FunctionGraph(kind="function_graph", expression=expression, x_min=x_min, x_max=x_max)


def table(expression):
    return VariationTable(kind="variation_table", expression=expression)


def labels_of(context):
    return [label["text"] for label in context["labels"]]


# --- Mẫu không cần Tectonic -----------------------------------------------------------------------


def test_template_escapes_text_even_when_it_forgets_to():
    template = template_environment().from_string("<< label >>|<< label|upper >>|<< safe >>")

    drawn = template.render(label=r"\input{x}", safe=Tex(r"\frac{1}{2}"))

    assert drawn == r"\textbackslash{}input\{x\}|\textbackslash{}INPUT\{X\}|\frac{1}{2}"


def test_template_writes_tiny_numbers_as_tex_can_read():
    assert template_environment().from_string("<< a >>").render(a=1e-7) == "0.0000"


@pytest.mark.parametrize(
    ("expression", "line", "values"),
    [
        ("x^3 - 3x + 1", ", +, 0, -, 0, +, ", r"-/ +/ -/ +/"),
        ("1/x", ", -, d, -, ", r"+/ -D+/ -/"),
        ("sqrt(x)", "d, +, ", r"-/ +/"),
        ("ln(x)", "d, +, ", r"D-/ +/"),
        ("sqrt(x^2-1)", ", -, d, h, d, +, ", r"+/ -H/ -/ +/"),
        ("ln(x^2-1)", ", -, d, h, d, +, ", r"+/ -DH/ D-/ +/"),
        ("x^3", ", +, 0, +, ", r"-/ R/ +/"),
    ],
)
def test_table_codes(expression, line, values):
    context = table_context(table(expression))

    assert context["line"] == line
    codes = [entry.split("/")[0] + "/" for entry in context["values"].split(", ")]
    assert " ".join(codes) == values
    assert bool(context["through"]) == ("R/" in values)


def test_table_limit_of_exponential_at_minus_infinity():
    # SymPy tự tính limit(2**x, x, -oo) ra +∞.
    assert table_context(table("2^x"))["values"] == r"-/{$0$}, +/{$+\infty$}"
    assert table_context(table("(1/2)^x"))["values"] == r"+/{$+\infty$}, -/{$0$}"


def test_graph_asymptote_of_exponential():
    assert "$1$" in labels_of(graph_context(graph("2^x + 1")))


@pytest.mark.parametrize(
    ("figure", "message"),
    [
        (graph("sin(100x)"), "quá dày"),
        (graph("tan(x)", -50, 50), "quá dày"),
        (graph("10^12 + x/10^6"), "quá ít"),
    ],
    ids=["oscillation", "asymptotes", "float_noise"],
)
def test_refuses_graph_that_cannot_be_read(figure, message):
    with pytest.raises(FigureError, match=message):
        graph_context(figure)


def test_graph_of_tiny_values_keeps_them_distinct():
    labels = labels_of(graph_context(graph("x^2/10^6")))

    assert "$0{,}00002$" in labels and len(labels) == len(set(labels))


def test_graph_labels_of_large_values_are_not_rounded_together():
    labels = labels_of(graph_context(graph("10^12 + x", -1000, 1000)))

    assert "$999999999500$" in labels and len(labels) == len(set(labels))


def test_graph_breaks_axis_when_zero_is_far_away():
    away = graph_context(graph("x + 100", 50, 60))

    assert len(away["gaps"]) == 2 and "$O$" not in labels_of(away)
    assert "$50$" in labels_of(away)
    assert graph_context(graph("x"))["gaps"] == []


def test_graph_marks_hole_and_uses_pi_for_trigonometry():
    assert len(graph_context(graph("(x^2-1)/(x-1)"))["holes"]) == 1
    assert graph_context(graph("sqrt(x)"))["holes"] == []
    assert r"$\frac{\pi}{2}$" in labels_of(graph_context(graph("sin(x)")))


# --- Tiến trình vẽ --------------------------------------------------------------------------------


async def test_unknown_template_is_refused(monkeypatch):
    monkeypatch.setattr(renderer, "_BUILDERS", {})
    molecule = Molecule(kind="molecule", name="aspirin")

    with pytest.raises(FigureError, match="Chưa vẽ được"):
        await render_figure(molecule)


async def test_missing_binary_gives_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "TECTONIC_BIN", "khong-co-tectonic")

    with pytest.raises(FigureError, match="chưa cài"):
        await compile_tex("x")


async def test_drawing_process_gets_no_application_environment(monkeypatch, tmp_path):
    seen = tmp_path / "seen"
    fake = tmp_path / "tectonic"
    fake.write_text(f'#!/bin/sh\n/usr/bin/env > {seen}\necho "$@" >> {seen}\nexit 1\n')
    fake.chmod(0o755)
    monkeypatch.setattr(settings, "TECTONIC_BIN", str(fake))
    monkeypatch.setenv("SECRET_KEY", "bi-mat")

    with pytest.raises(FigureError, match="Không vẽ được"):
        await compile_tex("x")

    text = seen.read_text()
    assert "bi-mat" not in text and "HOME=" not in text
    assert f"TECTONIC_CACHE_DIR={os.path.abspath(settings.TECTONIC_CACHE_DIR)}" in text
    assert "--untrusted --only-cached figure.tex" in text


def fake_tectonic_that_hangs(monkeypatch, tmp_path):
    """Trả file ghi PID của tiến trình cháu, để kiểm tra cả nhóm đều bị giết."""
    pid_file = tmp_path / "pid"
    fake = tmp_path / "tectonic"
    fake.write_text(f"#!/bin/sh\n/bin/sleep 60 &\necho $! > {pid_file}\nwait\n")
    fake.chmod(0o755)
    monkeypatch.setattr(settings, "TECTONIC_BIN", str(fake))
    return pid_file


def alive(pid_file):
    try:
        stat = Path(f"/proc/{pid_file.read_text().strip()}/stat").read_text()
    except OSError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] != "Z"


async def test_timeout_kills_the_whole_process_group(monkeypatch, tmp_path):
    pid_file = fake_tectonic_that_hangs(monkeypatch, tmp_path)
    monkeypatch.setattr(renderer, "RENDER_TIMEOUT_SECONDS", 1)
    started = time.monotonic()

    with pytest.raises(FigureError, match="quá lâu"):
        await compile_tex("x")

    # Chỉ giết tiến trình cha thì phải đợi tiến trình cháu tự thoát (60 giây).
    assert time.monotonic() - started < 10

    await asyncio.sleep(0.1)
    assert not alive(pid_file)


async def test_cancel_kills_the_whole_process_group(monkeypatch, tmp_path):
    pid_file = fake_tectonic_that_hangs(monkeypatch, tmp_path)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    task = asyncio.create_task(compile_tex("x"))
    while not (pid_file.exists() and pid_file.read_text()):
        await asyncio.sleep(0.02)

    started = time.monotonic()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert time.monotonic() - started < 10

    await asyncio.sleep(0.1)
    assert not alive(pid_file)
    assert not list(tmp_path.glob("figure-*"))


async def test_limits_figures_drawn_at_once(monkeypatch):
    running = []
    peak = []

    async def slow_compile(source, *, only_cached):
        running.append(source)
        peak.append(len(running))
        await asyncio.sleep(0.05)
        running.remove(source)
        return b""

    monkeypatch.setattr(renderer, "build_tex", lambda figure: figure.expression)
    monkeypatch.setattr(renderer, "compile_tex", slow_compile)
    monkeypatch.setattr(renderer, "pdf_to_png", lambda pdf: pdf)

    await asyncio.gather(*(render_figure(graph(f"x + {i}")) for i in range(6)))

    assert max(peak) == renderer.MAX_CONCURRENT_RENDERS


async def test_cancelled_figure_keeps_its_place_until_sympy_stops(monkeypatch):
    release = threading.Event()
    started = []

    def slow_build(figure):
        started.append(figure.expression)
        release.wait(5)
        raise FigureError("xong")

    monkeypatch.setattr(renderer, "build_tex", slow_build)
    monkeypatch.setattr(renderer, "MAX_CONCURRENT_RENDERS", 1)
    first = asyncio.create_task(render_figure(graph("x")))
    second = asyncio.create_task(render_figure(graph("x^2")))
    await asyncio.sleep(0.1)
    first.cancel()
    await asyncio.sleep(0.1)
    assert started == ["x"]

    release.set()
    with pytest.raises(asyncio.CancelledError):
        await first
    with pytest.raises(FigureError):
        await second
    assert started == ["x", "x^2"]


# --- Vẽ thật --------------------------------------------------------------------------------------


@needs_tectonic
async def test_draws_every_sample(monkeypatch):
    monkeypatch.setattr(renderer, "MAX_CONCURRENT_RENDERS", os.cpu_count() or 2)

    drawn = await asyncio.gather(*(render_figure(figure) for figure in SAMPLES.values()))

    for name, png in zip(SAMPLES, drawn, strict=True):
        image = Image.open(io.BytesIO(png))
        assert image.format == "PNG" and image.mode == "RGB", name
        assert 1598 <= max(image.size) <= 1600, name
        assert image.getpixel((0, 0)) == (255, 255, 255), name
        assert min(image.convert("L").getextrema()) < 100, name  # không phải ảnh trắng


def document(label):
    source = (
        '<% extends "_base.tex" %><% block body %>'
        r"\begin{tikzpicture}\node{<< label >>};\end{tikzpicture}<% endblock %>"
    )
    return template_environment().from_string(source).render(label=label)


async def text_of(source):
    with pymupdf.open(stream=await compile_tex(source), filetype="pdf") as pdf:
        return pdf[0].get_text()


@needs_tectonic
async def test_label_cannot_read_server_files(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("MATKHAU")
    label = rf"\input{{{secret}}}"

    assert "MATKHAU" not in await text_of(document(label))
    # Đối chứng: không thoát ký tự thì --untrusted vẫn đọc được file.
    assert "MATKHAU" in await text_of(document(Tex(label)))


@needs_tectonic
async def test_vietnamese_label_keeps_every_mark():
    label = "Tiếng Việt đủ dấu: ằ ẵ ự ộ Ứng dụng"

    # PyMuPDF đoán khoảng trắng theo vị trí chữ, nên chỉ so các chữ.
    assert "".join(label.split()) in "".join((await text_of(document(label))).split())


@needs_tectonic
async def test_missing_cache_gives_figure_error(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "TECTONIC_CACHE_DIR", str(tmp_path))

    with pytest.raises(FigureError, match="Không vẽ được") as raised:
        await compile_tex(document("x"))

    assert str(tmp_path) not in str(raised.value)


@needs_tectonic
async def test_endless_template_is_stopped(monkeypatch):
    monkeypatch.setattr(renderer, "RENDER_TIMEOUT_SECONDS", 3)
    started = time.monotonic()

    with pytest.raises(FigureError, match="quá lâu"):
        await compile_tex(FOREVER)

    assert time.monotonic() - started < 6
