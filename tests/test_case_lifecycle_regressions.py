"""Case ownership must survive cancellation, timeout and worker shutdown."""

import threading
from concurrent.futures import ThreadPoolExecutor, wait as wait_futures

import pytest

from sonicclue.app import jobs as jobs_module
from sonicclue.acquisition.session import CaptureSession
from sonicclue.app.jobs import JobRunner
from sonicclue.app.service import CaptureSpec
from sonicclue.domain.errors import CancelledError, DeviceError, StateError, StorageError
from sonicclue.domain.model import ChannelConfig, StimulusRecord


def test_switch_drains_jobs_before_they_can_write_into_the_next_case(app):
    original = app.create_case("original")
    replacement = app.create_case("replacement", open_it=False)
    started = threading.Event()
    release = threading.Event()

    def job(cancel):
        started.set()
        while not cancel() and not release.wait(0.005):
            pass
        return app.annotate("case", "belongs to original").case_id

    future, _ = app.jobs.submit(job)
    assert started.wait(2)
    try:
        app.open_case(replacement)
    finally:
        release.set()
    assert future.result(2) == original
    assert app._s().list("annotation") == []
    app.open_case(original)
    assert [note.text for note in app._s().list("annotation")] == ["belongs to original"]


@pytest.mark.parametrize("operation", ["close", "open", "create", "delete"])
def test_job_timeout_preserves_the_case_and_its_lock(app, monkeypatch, operation):
    original = app.create_case("original")
    replacement = app.create_case("replacement", open_it=False)
    original_store = app.store
    started = threading.Event()
    release = threading.Event()

    def job(cancel):
        started.set()
        assert release.wait(5)

    future, _ = app.jobs.submit(job)
    assert started.wait(2)
    monkeypatch.setattr(jobs_module, "wait_futures", lambda futures, timeout: wait_futures(futures, timeout=0.01),
                        raising=False)
    operations = {"close": app.close_case, "open": lambda: app.open_case(replacement),
                  "create": lambda: app.create_case("must not be created"), "delete": lambda: app.delete_case(original)}
    try:
        with pytest.raises(StateError, match="background jobs"):
            operations[operation]()
        assert app.store is original_store
        assert app.case().id == original
        assert (original_store.path / "case.lock").exists()
        assert len(app.list_cases()) == 2
    finally:
        release.set()
        future.result(2)


def test_case_close_keeps_job_submission_paused_until_the_store_is_closed(app, monkeypatch):
    app.create_case("original")
    close_store = app.store.close
    submissions = []

    def close():
        try:
            future, _ = app.jobs.submit(lambda cancel: None)
            submissions.append(future)
        except StateError:
            submissions.append("refused")
        close_store()

    monkeypatch.setattr(app.store, "close", close)
    app.close_case()
    assert submissions == ["refused"]
    future, _ = app.jobs.submit(lambda cancel: "available again")
    assert future.result(2) == "available again"


def test_cancel_all_skips_queued_job_bodies_and_keeps_the_pool_usable():
    runner = JobRunner(1)
    started = threading.Event()
    queued_body = threading.Event()

    def running(cancel):
        started.set()
        while not cancel():
            queued_body.wait(0.005)
        return "cancelled"

    try:
        first, _ = runner.submit(running)
        assert started.wait(2)
        queued, _ = runner.submit(lambda cancel: queued_body.set())
        runner.cancel_all()
        assert first.result(2) == "cancelled"
        with pytest.raises(CancelledError):
            queued.result(2)
        assert not queued_body.is_set()
        later, _ = runner.submit(lambda cancel: 42)
        assert later.result(2) == 42
    finally:
        runner.shutdown()


def test_worker_cannot_close_its_own_case_and_wait_for_itself(app):
    original = app.create_case("original")
    future, _ = app.jobs.submit(lambda cancel: app.close_case())
    with pytest.raises(StateError, match="job thread"):
        future.result(2)
    assert app.case().id == original


def test_worker_completion_callback_cannot_change_the_open_case(app):
    original = app.create_case("original")
    started = threading.Event()
    release = threading.Event()
    completed = threading.Event()
    errors = []

    def job(cancel):
        started.set()
        assert release.wait(5)

    def completed_on_worker(future):
        try:
            app.close_case()
        except StateError as exc:
            errors.append(exc)
        finally:
            completed.set()

    future, _ = app.jobs.submit(job)
    assert started.wait(2)
    future.add_done_callback(completed_on_worker)
    release.set()
    assert completed.wait(2)
    assert len(errors) == 1
    assert "job thread" in str(errors[0])
    assert app.case().id == original


def _finished_session(app):
    handle = app.start_capture(CaptureSpec(channels=[ChannelConfig(index=0, label="mic", agc="off")],
                                          duration_s=0.1, backend="simulated", samplerate=8000))
    handle.session.wait(5)
    return handle


@pytest.mark.parametrize("operation", ["close", "open", "create", "delete"])
def test_unfinalized_capture_blocks_case_changes_without_losing_data(app, operation):
    original = app.create_case("original")
    replacement = app.create_case("replacement", open_it=False)
    original_store = app.store
    handle = _finished_session(app)
    operations = {"close": app.close_case, "open": lambda: app.open_case(replacement),
                  "create": lambda: app.create_case("must not be created"), "delete": lambda: app.delete_case(original)}
    try:
        with pytest.raises(StateError, match="capture"):
            operations[operation]()
        assert app.store is original_store
        assert len(app.list_cases()) == 2
        manifest = handle.finalize(5)
        assert manifest.frames == 800
        assert app.capture(manifest.id) == manifest
        assert app.verify_case() == []
    finally:
        if app.store is original_store:
            handle.finalize(5)


def test_shutdown_finalizes_captures_before_closing_their_store(app):
    case_id = app.create_case("original")
    handle = _finished_session(app)
    app.shutdown()
    assert handle.manifest is not None
    assert handle.manifest.frames == 800
    with app.workspace.open_case(case_id) as store:
        assert store.get("capture", handle.id) == handle.manifest
        assert store.recovered == []
        assert store.verify() == []


@pytest.mark.parametrize("committed", [False, True])
def test_capture_finalization_can_retry_a_failed_manifest_save(app, monkeypatch, committed):
    app.create_case("original")
    handle = _finished_session(app)
    save = app.store.save_capture
    attempts = []

    def fail_once(manifest):
        attempts.append(manifest.id)
        if len(attempts) == 1:
            if committed:
                save(manifest)
            raise StorageError("injected manifest save failure")
        return save(manifest)

    monkeypatch.setattr(app.store, "save_capture", fail_once)
    with pytest.raises(StorageError, match="injected"):
        handle.finalize(5)
    manifest = handle.finalize(5)
    assert len(attempts) == (1 if committed else 2)
    assert app.capture(manifest.id) == manifest
    assert len(app.captures()) == 1
    assert handle.finalize(5) is manifest


def test_concurrent_finalization_waits_for_manifest_persistence(app, monkeypatch):
    app.create_case("original")
    handle = _finished_session(app)
    save = app.store.save_capture
    saving = threading.Event()
    release = threading.Event()
    second_started = threading.Event()

    def blocked_save(manifest):
        saving.set()
        assert release.wait(5)
        return save(manifest)

    def second_call():
        second_started.set()
        return handle.finalize(5)

    monkeypatch.setattr(app.store, "save_capture", blocked_save)
    with ThreadPoolExecutor(2) as callers:
        first = callers.submit(handle.finalize, 5)
        assert saving.wait(2)
        second = callers.submit(second_call)
        assert second_started.wait(2)
        try:
            with pytest.raises(TimeoutError):
                second.result(0.05)
        finally:
            release.set()
        assert first.result(2) is second.result(2)
    assert len(app.captures()) == 1


def test_running_capture_keeps_its_case_open_until_cancelled_and_finalized(app):
    app.create_case("original")
    app.sim.speed = 1
    handle = app.start_capture(CaptureSpec(channels=[ChannelConfig(index=0, label="mic", agc="off")],
                                          duration_s=5, backend="simulated", samplerate=8000))
    try:
        assert handle.state.value == "running"
        with pytest.raises(StateError, match="capture"):
            app.close_case()
    finally:
        handle.cancel()
        handle.finalize(5)
    assert app.captures() == []
    app.close_case()
    assert app.store is None


def test_shutdown_keeps_case_open_if_capture_finalization_times_out(app, monkeypatch):
    app.create_case("original")
    handle = _finished_session(app)
    original_store = app.store

    def timeout(timeout=None):
        raise StateError("capture did not finish within timeout")

    monkeypatch.setattr(handle.session, "wait", timeout)
    with pytest.raises(StateError, match="timeout"):
        app.shutdown()
    assert app.store is original_store
    assert (original_store.path / "case.lock").exists()


def test_deleting_a_closed_case_does_not_cancel_current_case_jobs(app):
    original = app.create_case("original")
    unrelated = app.create_case("unrelated", open_it=False)
    started = threading.Event()
    release = threading.Event()

    def job(cancel):
        started.set()
        while not cancel() and not release.wait(0.005):
            pass

    future, token = app.jobs.submit(job)
    assert started.wait(2)
    try:
        app.delete_case(unrelated)
        assert not token()
        assert app.case().id == original
    finally:
        release.set()
        future.result(2)


def test_cancelled_capture_can_retry_a_failed_audit_after_files_are_removed(app, monkeypatch):
    app.create_case("original")
    app.sim.speed = 1
    handle = app.start_capture(CaptureSpec(channels=[ChannelConfig(index=0, label="mic", agc="off")],
                                          duration_s=5, backend="simulated", samplerate=8000))
    handle.cancel()
    audit = app.store.audit
    attempts = []

    def fail_once(action, *args):
        if action == "capture.cancel":
            attempts.append(action)
            if len(attempts) == 1:
                raise StorageError("injected audit failure")
        return audit(action, *args)

    monkeypatch.setattr(app.store, "audit", fail_once)
    try:
        with pytest.raises(StorageError, match="injected"):
            handle.finalize(5)
        assert not app.store.capture_dir(handle.id).exists()
        assert handle.finalize(5) is None
        assert len(attempts) == 2
        app.close_case()
    finally:
        # Permit fixture cleanup even when the original bug prevents a retry.
        if not handle._finalized:
            app.store.capture_dir(handle.id).mkdir(exist_ok=True)


@pytest.mark.parametrize("failure", ["stream", "stimulus", "multi"])
def test_failed_start_retains_capture_files_until_shutdown_is_confirmed(app, monkeypatch, failure):
    app.create_case("original")
    app.sim.speed = 1
    spec = CaptureSpec(channels=[ChannelConfig(index=0, label="mic", agc="off")],
                       duration_s=5, backend="simulated", samplerate=8000)
    start = CaptureSession.start

    def failed_start(session):
        start(session)
        raise DeviceError("injected start failure")

    def timeout(session, timeout=None):
        raise StateError("capture did not finish within timeout")

    def failed_output(*args):
        raise StateError("injected output failure")

    monkeypatch.setattr(CaptureSession, "wait", timeout)
    if failure == "stimulus":
        spec.stimulus = StimulusRecord(kind="sine", level_dbfs=-20, params={"frequency_hz": 100})
        monkeypatch.setattr(app.output, "play", failed_output)
    else:
        monkeypatch.setattr(CaptureSession, "start", failed_start)
    try:
        with pytest.raises((DeviceError, StateError), match="injected"):
            if failure == "multi":
                app.start_multi_capture([spec, spec])
            else:
                app.start_capture(spec)
        assert len(list((app.store.path / "captures").iterdir())) == (2 if failure == "multi" else 1)
        with pytest.raises(StateError, match="capture"):
            app.close_case()
    finally:
        monkeypatch.undo()
        app.shutdown()


def test_refused_case_switch_preserves_a_queued_capture_finalizer(app):
    app.create_case("original")
    replacement = app.create_case("replacement", open_it=False)
    handle = _finished_session(app)
    app.jobs.shutdown()
    app.jobs = JobRunner(1)
    started = threading.Event()
    release = threading.Event()

    def busy(cancel):
        started.set()
        while not cancel() and not release.wait(0.005):
            pass

    running, token = app.jobs.submit(busy)
    assert started.wait(2)
    saving, _ = app.jobs.submit(lambda cancel: handle.finalize(5))
    try:
        with pytest.raises(StateError, match="capture"):
            app.open_case(replacement)
        assert not token()
    finally:
        release.set()
        running.result(2)
        try:
            saving.result(2)
        except CancelledError:
            handle.finalize(5)
    assert saving.result(2) == handle.manifest
    app.open_case(replacement)
