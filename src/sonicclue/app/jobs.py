"""Background jobs with cancellation (docs/specs/03-system-architecture.md section 6).

A small ThreadPoolExecutor (2 workers). numpy/scipy release the GIL in heavy
kernels, so analysis threads do not freeze the GUI. Each job receives a
CancelToken and checks it at defined cancellation points (between channels
and between pipeline stages). The GUI receives completion through the
callbacks it registers; it marshals them onto the Qt thread itself.
Shutdown: ``shutdown()`` cancels pending jobs and waits for running jobs to
reach a cancellation point.
"""

from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor, wait as wait_futures
from contextlib import contextmanager
from typing import Callable, Iterator

from ..domain.errors import CancelledError, StateError


class CancelToken:
    def __init__(self):
        self._evt = threading.Event()

    def cancel(self) -> None:
        self._evt.set()

    def __call__(self) -> bool:
        return self._evt.is_set()


class JobRunner:
    def __init__(self, workers: int = 2):
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="sc-job")
        self._tokens: dict[Future, CancelToken] = {}
        self._lock = threading.Lock()
        self._local = threading.local()
        self._quiescing = False
        self._shutdown = False

    def submit(self, fn: Callable, *args, **kwargs) -> tuple[Future, CancelToken]:
        tok = CancelToken()
        with self._lock:
            if self._quiescing or self._shutdown:
                raise StateError("background jobs are paused or shut down")
            fut = self._pool.submit(self._run, fn, args, kwargs, tok)
            self._tokens[fut] = tok
        fut.add_done_callback(self._forget)
        return fut, tok

    def _run(self, fn: Callable, args: tuple, kwargs: dict, token: CancelToken):
        # Keep this marker for the lifetime of the executor thread, including
        # Future callbacks that run after the function returns.
        self._local.worker = True
        # Starting a queued body and cancelling the batch share one lock. A
        # non-cooperative queued job must not start after the batch is cancelled.
        with self._lock:
            if token():
                raise CancelledError("job cancelled before starting")
        return fn(*args, cancel=token, **kwargs)

    def _forget(self, fut: Future) -> None:
        with self._lock:
            self._tokens.pop(fut, None)

    @contextmanager
    def quiesce(self, timeout: float | None = 30.0) -> Iterator[None]:
        """Cancel and drain jobs, refusing submissions until the context exits.

        Use this barrier around changes to resources jobs may access. On timeout
        raise SC_STATE before yielding so the caller retains those resources.
        Call from the controlling thread, never from this runner's own jobs.
        """
        if getattr(self._local, "worker", False):
            raise StateError("cannot wait for background jobs from a job thread")
        with self._lock:
            if self._quiescing:
                raise StateError("background jobs are already being drained")
            self._quiescing = True
            futures = list(self._tokens)
            for token in self._tokens.values():
                token.cancel()
        try:
            _, pending = wait_futures(futures, timeout=timeout)
            if pending:
                raise StateError("background jobs did not stop before the timeout")
            yield
        finally:
            with self._lock:
                self._quiescing = False

    def cancel_all(self, timeout: float | None = 30.0) -> None:
        """Cancel pending/running jobs and drain them; keep the pool reusable."""
        with self.quiesce(timeout):
            pass

    def shutdown(self, wait: bool = True) -> None:
        if getattr(self._local, "worker", False):
            raise StateError("cannot shut down the runner from a job thread")
        with self._lock:
            self._shutdown = True
            for t in list(self._tokens.values()):
                t.cancel()
        # Queued wrappers finish with our CancelledError, keeping completion
        # callbacks usable (Future.exception() raises on Future.cancel()).
        self._pool.shutdown(wait=wait)
