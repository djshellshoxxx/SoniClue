"""Queued GUI completions must retain their investigation or explicit global scope."""

from concurrent.futures import CancelledError, Future
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")
pytestmark = pytest.mark.gui

from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow, QMessageBox  # noqa: E402

from sonicclue.domain.errors import StateError, StorageError  # noqa: E402
from sonicclue.gui import common, main, screens_case, screens_setup  # noqa: E402
from sonicclue.gui.common import GuiContext  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def context(qapp, app, monkeypatch):
    app.save_settings(backend="simulated")
    ctx = GuiContext(app)
    dialogs = []
    monkeypatch.setattr(common, "error_box", lambda *args: dialogs.append(args))
    ctx.test_dialogs = dialogs
    return ctx


@pytest.fixture()
def pending(context, monkeypatch):
    """Control worker completion while retaining the real queued Qt bridge."""
    future = Future()
    monkeypatch.setattr(context.app.jobs, "submit", lambda *args, **kwargs: (future, None))
    return future


def deliver(qapp, context):
    qapp.processEvents()
    assert context.busy == 0


@pytest.mark.parametrize("transition", ["close", "switch", "reopen"])
@pytest.mark.parametrize("failed", [False, True])
def test_previous_case_results_and_errors_are_not_delivered(context, pending, qapp, transition, failed):
    app = context.app
    original = app.create_case("original")
    replacement = app.create_case("replacement", open_it=False)
    callbacks = []
    context.run(lambda cancel: None, callbacks.append, callbacks.append, label="Original-case analysis")
    if failed:
        pending.set_exception(StorageError("obsolete failure"))
    else:
        pending.set_result("obsolete analysis")
    # The worker finished, but its callback has not reached the GUI thread yet.
    assert context.busy == 1
    if transition == "close":
        app.close_case()
    else:
        app.open_case(original if transition == "reopen" else replacement)
    context.caseChanged.emit()
    deliver(qapp, context)
    assert callbacks == []
    assert context.test_dialogs == []


@pytest.mark.parametrize("failed", [False, True])
def test_current_case_completions_keep_their_callbacks(context, pending, qapp, failed):
    context.app.create_case("current")
    results, errors = [], []
    context.run(lambda cancel: None, results.append, errors.append)
    outcome = StorageError("current failure") if failed else "current analysis"
    if failed:
        pending.set_exception(outcome)
    else:
        pending.set_result(outcome)
    deliver(qapp, context)
    assert results == ([] if failed else [outcome])
    assert errors == ([outcome] if failed else [])


@pytest.mark.parametrize("failed", [False, True])
def test_global_job_completes_after_the_case_changes(context, pending, qapp, failed):
    context.app.create_case("original")
    results, errors = [], []
    context.run(lambda cancel: None, results.append, errors.append, case_bound=False)
    context.app.create_case("replacement")
    outcome = StorageError("global failure") if failed else "global result"
    if failed:
        pending.set_exception(outcome)
    else:
        pending.set_result(outcome)
    deliver(qapp, context)
    assert results == ([] if failed else [outcome])
    assert errors == ([outcome] if failed else [])


def test_submission_failure_delivers_error_and_clears_busy(context, qapp, monkeypatch):
    errors = []

    def refuse(*args, **kwargs):
        raise StateError("background jobs are paused")

    monkeypatch.setattr(context.app.jobs, "submit", refuse)
    context.run(lambda cancel: None, on_error=errors.append)
    deliver(qapp, context)
    assert len(errors) == 1
    assert isinstance(errors[0], StateError)


def test_cancelled_future_delivers_error_and_clears_busy(context, pending, qapp):
    errors = []
    context.run(lambda cancel: None, on_error=errors.append)
    assert pending.cancel()
    deliver(qapp, context)
    assert len(errors) == 1
    assert isinstance(errors[0], CancelledError)


@pytest.mark.parametrize("operation", ["demo", "import_archive", "selftest", "loopback"])
def test_global_screen_actions_keep_completion_after_switch(context, pending, qapp, monkeypatch, tmp_path, operation):
    app = context.app
    app.create_case("original")
    replacement = app.create_case("replacement", open_it=False)
    demo_case = app.create_case("demo result", open_it=False)
    notices, refreshes = [], []
    monkeypatch.setattr(screens_case, "confirm", lambda *args: True)
    monkeypatch.setattr(screens_setup, "confirm", lambda *args: True)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: notices.append(args))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(tmp_path / "case.scarchive"), ""))
    screen = SimpleNamespace(ctx=context, refresh=lambda: refreshes.append("cases"),
                             refresh_q=lambda: refreshes.append("qualification"),
                             q_backend=SimpleNamespace(currentData=lambda: "simulated"),
                             out_dev=SimpleNamespace(value=lambda: 0), in_dev=SimpleNamespace(value=lambda: 0))
    cls = screens_case.DashboardScreen if operation in ("demo", "import_archive") else screens_setup.SettingsScreen
    getattr(cls, operation)(screen)
    app.open_case(replacement)
    outcomes = {"demo": demo_case, "import_archive": "case-imported", "selftest": [],
                "loopback": {"device": "simulated device", "status": "UNQUALIFIED"}}
    pending.set_result(outcomes[operation])
    deliver(qapp, context)
    if operation == "demo":
        assert app.case().id == demo_case
    elif operation == "import_archive":
        assert refreshes == ["cases"]
    else:
        assert len(notices) == 1
        if operation == "loopback":
            assert refreshes == ["qualification"]


class _CloseWindow(QMainWindow):
    """Exercise the actual Qt close-event boundary without unrelated screens."""

    closeEvent = main.MainWindow.closeEvent


@pytest.fixture()
def close_window(context, qapp):
    window = _CloseWindow()
    live = SimpleNamespace(handle=None)
    window.stack = SimpleNamespace(widget=lambda index: live)
    window.keys = {"live": 0}
    window.ctx = context
    window.show()
    qapp.processEvents()
    yield window, live
    # The application fixture owns real shutdown, including after test failure.
    live.handle = None
    window.ctx = SimpleNamespace(app=SimpleNamespace(shutdown=lambda: None))
    window.close()


@pytest.mark.parametrize("failure", ["finalize", "shutdown"])
def test_failed_shutdown_keeps_window_open_and_can_retry(context, close_window, qapp, monkeypatch, failure):
    context.app.create_case("recoverable")
    store = context.app.store
    window, live = close_window
    calls, errors = [], []
    fail = True

    def finalize(timeout):
        calls.append("finalize")
        if fail and failure == "finalize":
            raise StorageError("capture manifest could not be saved")

    def shutdown():
        calls.append("shutdown")
        if fail and failure == "shutdown":
            raise StateError("capture did not finish within timeout")

    if failure == "finalize":
        live.handle = SimpleNamespace(state=SimpleNamespace(value="running"),
                                      stop=lambda: calls.append("stop"), finalize=finalize)
    monkeypatch.setattr(context.app, "shutdown", shutdown)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    monkeypatch.setattr(main, "error_box", lambda *args: errors.append(args), raising=False)

    assert window.close() is False
    qapp.processEvents()
    assert window.isVisible()
    assert context.app.store is store
    assert (store.path / "case.lock").exists()
    assert len(errors) == 1
    assert "capture" in errors[0][2]
    if failure == "finalize":
        assert "shutdown" not in calls

    fail = False
    assert window.close() is True
    assert not window.isVisible()
    assert len(errors) == 1
    assert calls[-1] == "shutdown"


def test_refusing_to_stop_recording_keeps_window_open(context, close_window, monkeypatch):
    window, live = close_window
    calls = []
    live.handle = SimpleNamespace(state=SimpleNamespace(value="running"),
                                  stop=lambda: calls.append("stop"), finalize=lambda timeout: calls.append("finalize"))
    monkeypatch.setattr(context.app, "shutdown", lambda: calls.append("shutdown"))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    assert window.close() is False
    assert window.isVisible()
    assert calls == []
