"""Device startup cannot outlive shutdown's ownership and cleanup barriers."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from sonicclue.app.service import CaptureSpec
from sonicclue.domain.errors import StateError
from sonicclue.domain.model import ChannelConfig, StimulusRecord


def _spec():
    return CaptureSpec(channels=[ChannelConfig(index=0, label="mic", agc="off")],
                       duration_s=5, backend="simulated", samplerate=8000)


@pytest.mark.parametrize("stage", ["check", "open", "start"])
def test_shutdown_waits_for_in_progress_startup_before_capture_cleanup(app, monkeypatch, stage):
    app.create_case("startup race")
    app.sim.speed = 1
    entered = threading.Event()
    release = threading.Event()
    stopped = threading.Event()
    check = app.sim.check_input
    open_input = app.sim.open_input

    def blocked_check(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return check(*args, **kwargs)

    def blocked_open(*args, **kwargs):
        stream = open_input(*args, **kwargs)
        if stage == "open":
            entered.set()
            assert release.wait(5)
        else:
            start = stream.start

            def blocked_start():
                entered.set()
                assert release.wait(5)
                start()

            stream.start = blocked_start
        return stream

    if stage == "check":
        monkeypatch.setattr(app.sim, "check_input", blocked_check)
    else:
        monkeypatch.setattr(app.sim, "open_input", blocked_open)
    capture, _ = app.jobs.submit(lambda cancel: app.capture_blocking(_spec()))
    assert entered.wait(2)
    handle = next(iter(app._capture_handles.values()))
    stop = handle.session.stop

    def observed_stop():
        stop()
        stopped.set()

    monkeypatch.setattr(handle.session, "stop", observed_stop)
    with ThreadPoolExecutor(1) as controlling_thread:
        shutdown = controlling_thread.submit(app.shutdown)
        try:
            assert stopped.wait(2)
            with pytest.raises(StateError, match="timeout"):
                handle.session.wait(0.25)
            assert handle.store.capture_dir(handle.id).exists()
        finally:
            release.set()
            shutdown.result(5)
            # Safely stop any resurrected writer when exercising the old bug.
            handle.session.stop()
            if handle.session._writer is not None:
                handle.session._writer.join(2)
    assert capture.done()
    assert handle.state.value in ("cancelled", "completed", "failed")
    assert handle.session._writer is None or not handle.session._writer.is_alive()
    assert app.store is None


def test_shutdown_refuses_new_capture_admission_while_jobs_are_draining(app):
    app.create_case("shutdown admission")
    started = threading.Event()
    draining = threading.Event()
    release = threading.Event()

    def job(cancel):
        started.set()
        while not cancel() and not release.wait(0.005):
            pass
        draining.set()
        assert release.wait(5)

    future, _ = app.jobs.submit(job)
    assert started.wait(2)
    with ThreadPoolExecutor(1) as controlling_thread:
        shutdown = controlling_thread.submit(app.shutdown)
        try:
            assert draining.wait(2)
            with pytest.raises(StateError, match="shutting down"):
                app.start_capture(_spec())
        finally:
            release.set()
            future.result(2)
            shutdown.result(5)
    assert app.store is None


def test_shutdown_timeout_preserves_store_and_reusable_jobs(app):
    app.create_case("retry shutdown")
    store = app.store
    started = threading.Event()
    release = threading.Event()

    def job(cancel):
        started.set()
        assert release.wait(5)

    future, _ = app.jobs.submit(job)
    assert started.wait(2)
    try:
        with pytest.raises(StateError, match="background jobs"):
            app.shutdown(timeout=0.01)
        assert app.store is store
        assert (store.path / "case.lock").exists()
    finally:
        release.set()
        future.result(2)
    later, _ = app.jobs.submit(lambda cancel: 42)
    assert later.result(2) == 42
    handle = app.start_capture(_spec())
    handle.cancel()
    handle.finalize(5)
    app.shutdown()
    assert app.store is None


def test_shutdown_timeout_does_not_wait_on_an_output_driver_lock(app, monkeypatch):
    app.create_case("output startup race")
    store = app.store
    app.sim.speed = 1
    app.arm_output(0, backend="simulated", samplerate=8000, confirmed=True)
    entered = threading.Event()
    release = threading.Event()
    open_output = app.sim.open_output

    def blocked_output(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return open_output(*args, **kwargs)

    monkeypatch.setattr(app.sim, "open_output", blocked_output)
    spec = _spec()
    spec.stimulus = StimulusRecord(kind="sine", level_dbfs=-30, params={"freq": 100})
    capture, _ = app.jobs.submit(lambda cancel: app.capture_blocking(spec))
    assert entered.wait(2)
    with ThreadPoolExecutor(1) as controlling_thread:
        shutdown = controlling_thread.submit(app.shutdown, timeout=0.02)
        try:
            with pytest.raises(StateError, match="background jobs"):
                shutdown.result(0.5)
            assert app.store is store
            assert (store.path / "case.lock").exists()
            assert app.output.state.value == "disarmed"
        finally:
            release.set()
            try:
                shutdown.result(5)
            except StateError:
                pass
    with pytest.raises(StateError, match="shutdown"):
        capture.result(2)
    assert app.output.state.value == "disarmed"
    assert app.output._stream is None
    assert app.sim.last_output._stop.is_set()
    later, _ = app.jobs.submit(lambda cancel: 42)
    assert later.result(2) == 42
    app.shutdown()
