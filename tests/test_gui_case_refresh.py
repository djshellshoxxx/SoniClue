"""Rendered evidence belongs to the open investigation, including empty states."""

from concurrent.futures import Future
import time

import numpy as np
import pytest
import soundfile as sf

pytest.importorskip("PySide6")
pytestmark = pytest.mark.gui

from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from sonicclue.domain.model import CaptureContext, ChannelConfig, Placement  # noqa: E402
from sonicclue.gui import common  # noqa: E402
from sonicclue.gui.common import GuiContext  # noqa: E402
from sonicclue.gui.screens_case import DashboardScreen  # noqa: E402
from sonicclue.gui.screens_measure import AnalysisScreen, CompareScreen  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def settle(qapp, ctx):
    end = time.monotonic() + 10
    while ctx.busy and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()
    assert ctx.busy == 0


@pytest.fixture()
def gui(qapp, app, monkeypatch):
    app.save_settings(backend="simulated")
    app.create_case("Original investigation")
    ctx = GuiContext(app)
    errors, widgets = [], []
    monkeypatch.setattr(common, "error_box", lambda *args: errors.append(args))

    def screen(cls):
        widget = cls(ctx)
        widgets.append(widget)
        widget.resize(1100, 700)
        widget.setVisible(True)
        settle(qapp, ctx)
        return widget

    yield ctx, screen
    for widget in widgets:
        widget.close()
        widget.deleteLater()
    qapp.sendPostedEvents(None, QEvent.DeferredDelete)
    assert not errors


def add_capture(app, tmp_path, label, amplitude=0.1):
    """Small real import/analysis fixtures keep the widget tests hardware-free."""
    fs = 8000
    t = np.arange(fs * 2) / fs
    x = amplitude * np.sin(2 * np.pi * 400 * t)
    path = tmp_path / f"{label}.wav"
    sf.write(path, x, fs, subtype="FLOAT")
    channels = [ChannelConfig(index=0, label="mic", agc="off", input_gain_db=0,
                              placement=Placement(position_id="P1"))]
    return app.import_audio(path, channels=channels, context=CaptureContext(condition_label=label))


def analyzed_capture(app, tmp_path, label, amplitude=0.1):
    capture = add_capture(app, tmp_path, label, amplitude)
    analysis = app.analyze(capture.id)
    return capture, analysis, app.arrays(analysis)


def analysis_evidence(screen):
    """All visible analysis representations and the target of Listen/Re-analyse."""
    return {
        "current": screen.cur,
        "plots": [len(w.getPlotItem().items) for w in (screen.psd, screen.wave, screen.coh, screen.env)],
        "spectrogram": screen.specimg.image,
        "spectrogram_channels": screen.spec_ch.count(),
        "tables": [w.rowCount() for w in (screen.peaks, screen.bands, screen.flags)],
    }


def assert_analysis_empty(state):
    assert state["current"] is None
    assert state["plots"] == [0, 0, 0, 0]
    assert state["spectrogram"] is None
    assert state["spectrogram_channels"] == 0
    assert state["tables"] == [0, 0, 0]


@pytest.mark.parametrize("transition", ["close", "empty"])
def test_analysis_clears_every_representation_when_case_becomes_empty(gui, qapp, tmp_path, transition):
    ctx, make_screen = gui
    app = ctx.app
    analyzed_capture(app, tmp_path, "original")
    screen = make_screen(AnalysisScreen)
    assert screen.cur is not None
    assert screen.specimg.image is not None
    assert all(w.rowCount() for w in (screen.peaks, screen.bands, screen.flags))

    if transition == "close":
        app.close_case()
    else:
        app.create_case("Empty replacement")
    ctx.caseChanged.emit()
    settle(qapp, ctx)

    assert screen.caps.count() == 0
    assert "No captures yet" in screen.summary.toPlainText()
    assert_analysis_empty(analysis_evidence(screen))


def test_nonempty_case_clears_old_analysis_before_loading_replacement(gui, qapp, tmp_path, monkeypatch):
    ctx, make_screen = gui
    app = ctx.app
    original = app.case().id
    analyzed_capture(app, tmp_path, "original")
    replacement = app.create_case("Replacement investigation")
    replacement_data = analyzed_capture(app, tmp_path, "replacement", amplitude=0.05)
    app.open_case(original)
    screen = make_screen(AnalysisScreen)
    assert "original:" in screen.summary.toPlainText()

    pending = Future()
    monkeypatch.setattr(app.jobs, "submit", lambda *args, **kwargs: (pending, None))
    app.open_case(replacement)
    ctx.caseChanged.emit()
    loading = analysis_evidence(screen)
    assert screen.caps.count() == 1
    assert screen.summary.toPlainText() == "loading ..."
    # Finish the controlled load even if a baseline assertion below fails.
    pending.set_result(replacement_data)
    settle(qapp, ctx)

    assert_analysis_empty(loading)
    assert screen.cur[0].id == replacement_data[0].id
    assert "replacement:" in screen.summary.toPlainText()
    assert screen.peaks.rowCount() > 0
    assert screen.specimg.image is not None
    assert screen.specimg in screen.specplot.getPlotItem().items


@pytest.mark.parametrize("transition", ["close", "empty", "nonempty"])
def test_comparison_survives_data_refresh_but_clears_on_case_change(gui, qapp, tmp_path, transition):
    ctx, make_screen = gui
    app = ctx.app
    before = analyzed_capture(app, tmp_path, "before")
    after = analyzed_capture(app, tmp_path, "after", amplitude=0.05)
    result = app.compare([before[0].id], [after[0].id], "mic")
    screen = make_screen(CompareScreen)
    screen.show(result)  # This also emits dataChanged in the actual UI.
    screen.al_out.setPlainText("Original investigation clock mapping")
    ctx.dataChanged.emit()
    settle(qapp, ctx)
    assert screen.result.toPlainText()
    assert screen.chart.getPlotItem().items
    assert screen.tones.rowCount() > 0
    assert screen.prev.rowCount() == 1

    if transition == "close":
        app.close_case()
    else:
        app.create_case("Replacement investigation")
        if transition == "nonempty":
            add_capture(app, tmp_path, "replacement")
    ctx.caseChanged.emit()
    settle(qapp, ctx)

    assert screen.result.toPlainText() == ""
    assert not screen.chart.getPlotItem().items
    assert screen.tones.rowCount() == 0
    assert screen.prev.rowCount() == 0
    assert screen.al_out.toPlainText() == ""
    expected = 1 if transition == "nonempty" else 0
    assert screen.a.count() == screen.b.count() == expected
    assert screen.chn.count() == screen.al_ref_ch.count() == screen.al_oth_ch.count() == expected


def test_dashboard_capture_count_updates_with_current_case_data(gui, qapp, tmp_path):
    ctx, make_screen = gui
    screen = make_screen(DashboardScreen)
    assert screen.tbl.item(0, 2).text() == "0"
    add_capture(ctx.app, tmp_path, "new-capture")
    ctx.dataChanged.emit()
    settle(qapp, ctx)

    assert "Captures: 1" in screen.summary.toPlainText()
    assert screen.tbl.item(0, 2).text() == "1"
