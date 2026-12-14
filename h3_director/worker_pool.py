"""Intelligent multi-profile GPU worker pool and dynamic parallel batch scheduler."""

from __future__ import annotations

import dataclasses
import threading
import time
from typing import Any, Callable

import requests

from .colab_manager import ColabProfileManager, ProfileRuntime


def _is_connection_error(exc: Exception) -> bool:
    """Return True if `exc` indicates a dropped connection or expired Colab proxy."""
    if isinstance(
        exc, (requests.ConnectionError, requests.Timeout, ConnectionError, TimeoutError)
    ):
        return True
    if isinstance(exc, requests.HTTPError):
        resp = exc.response
        if resp is not None and resp.status_code in (401, 403, 404, 502, 503, 504):
            return True
    return False


def gpu_priority_score(rt: ProfileRuntime) -> tuple[float, float]:
    """Score connected GPUs so faster, higher-VRAM workers are prioritized first."""
    name = (rt.gpu_name or "").upper()
    tier = 1.0
    if "PRO 6000" in name or "H100" in name or "G4" in name or "RTX 6000" in name:
        tier = 4.0
    elif "A100" in name:
        tier = 3.0
    elif "L4" in name or "4090" in name or "3090" in name:
        tier = 2.0
    return (tier, float(rt.vram_gb or 0.0))


@dataclasses.dataclass
class PoolJob:
    """A schedulable unit of work with optional dependencies on earlier job_ids."""

    job_id: str
    payload: Any
    depends_on: str | set[str] | list[str] | tuple[str, ...] | None = None

    def dependency_ids(self) -> set[str]:
        """Return normalized set of dependency job IDs."""
        if not self.depends_on:
            return set()
        if isinstance(self.depends_on, str):
            val = self.depends_on.strip()
            return {val} if val else set()
        return {str(d).strip() for d in self.depends_on if str(d).strip()}


class WorkerPool:
    """Thread-safe scheduler across all active ComfyUI connection profiles."""

    def __init__(self, manager: ColabProfileManager) -> None:
        self.manager = manager
        self._cond = threading.Condition()

    def notify_change(self) -> None:
        """Wake waiting dispatchers when a new GPU profile connects or becomes ready."""
        with self._cond:
            self._cond.notify_all()

    def summary_counts(self) -> dict[str, int]:
        """Return counts of ready, busy, connecting, offline/error profiles."""
        counts = {"ready": 0, "busy": 0, "connecting": 0, "offline": 0, "total": 0}
        for rt in self.manager.list_runtimes():
            counts["total"] += 1
            if rt.status == "ready":
                counts["ready"] += 1
            elif rt.status == "busy":
                counts["busy"] += 1
            elif rt.status in ("connecting", "stopping"):
                counts["connecting"] += 1
            else:
                counts["offline"] += 1
        return counts

    def _try_acquire_candidate(
        self,
        preferred_profile_id: str | None = None,
        task_label: str = "",
        skip_ids: set[str] | None = None,
    ) -> ProfileRuntime | None:
        """Find the highest-priority idle worker whose ComfyUI /queue is empty and lock it."""
        skips = skip_ids or set()
        with self._cond:
            candidates = [
                rt
                for rt in self.manager.list_runtimes()
                if rt.status == "ready"
                and rt.client is not None
                and rt.profile_id not in skips
            ]
        if not candidates:
            return None

        candidates.sort(
            key=lambda rt: (
                1 if (preferred_profile_id and rt.profile_id == preferred_profile_id) else 0,
                gpu_priority_score(rt),
            ),
            reverse=True,
        )

        for rt in candidates:
            cli = rt.client
            if cli is None:
                continue
            try:
                running, pending = cli.get_queue_counts(timeout=2.5)
                if running > 0 or pending > 0:
                    continue
            except Exception as exc:
                if (
                    isinstance(exc, requests.HTTPError)
                    and exc.response is not None
                    and exc.response.status_code == 404
                ):
                    marked_dead = False
                    with self._cond:
                        if rt.status == "ready" and rt.client is cli:
                            rt.status = "error"
                            rt.last_error = "Phiên Colab đã ngắt hoặc hết hạn (HTTP 404)."
                            rt.current_task = ""
                            self._cond.notify_all()
                            marked_dead = True
                    if marked_dead:
                        stop_ka = getattr(self.manager, "_stop_keepalive", None)
                        if callable(stop_ka):
                            stop_ka(rt)
                # If /queue fails completely, skip this worker for this attempt
                continue

            with self._cond:
                if rt.status == "ready" and rt.client is cli:
                    rt.status = "busy"
                    rt.current_task = task_label
                    return rt
        return None

    def acquire_idle_worker(
        self,
        preferred_profile_id: str | None = None,
        timeout: float = 0.0,
        cancel_event: threading.Event | None = None,
        task_label: str = "",
    ) -> ProfileRuntime:
        """Acquire an idle worker (verifying live /queue) or raise RuntimeError."""
        deadline = time.monotonic() + max(0.0, float(timeout))
        while True:
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Đã dừng theo yêu cầu người dùng.")

            rt = self._try_acquire_candidate(
                preferred_profile_id=preferred_profile_id, task_label=task_label
            )
            if rt is not None:
                return rt

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                counts = self.summary_counts()
                if counts["busy"] > 0:
                    raise RuntimeError(
                        "Tất cả các phiên GPU đã kết nối đều đang bận. Vui lòng chờ xong hoặc kết nối thêm profile khác."
                    )
                raise RuntimeError(
                    "Chưa có phiên ComfyUI nào đang kết nối/sẵn sàng. Hãy mở hoặc kết nối GPU ở Tab 1 trước."
                )

            with self._cond:
                self._cond.wait(timeout=min(0.5, remaining))

    def release_worker(
        self,
        profile_id: str,
        new_status: str = "ready",
        last_error: str = "",
    ) -> None:
        """Release a busy worker back to the pool and wake any waiting batch dispatchers."""
        rt = self.manager.get_runtime(profile_id)
        with self._cond:
            rt.current_task = ""
            if new_status != "ready":
                rt.status = new_status
                rt.last_error = last_error
            elif rt.client is not None:
                rt.status = "ready"
                rt.last_error = ""
            else:
                rt.status = "offline"
            final_status = rt.status
            self._cond.notify_all()
        if final_status in ("error", "offline"):
            stop_ka = getattr(self.manager, "_stop_keepalive", None)
            if callable(stop_ka):
                stop_ka(rt)

    def run_batch_parallel(
        self,
        jobs: list[PoolJob],
        run_fn: Callable[[PoolJob, ProfileRuntime], Any],
        cancel_event: threading.Event,
        on_job_start: Callable[[PoolJob, ProfileRuntime], None] | None = None,
        on_job_done: Callable[[PoolJob, ProfileRuntime, Any], None] | None = None,
        on_job_error: Callable[[PoolJob, ProfileRuntime | None, Exception], None] | None = None,
        on_job_requeue: Callable[[PoolJob, ProfileRuntime, Exception], None] | None = None,
        on_worker_change: Callable[[], None] | None = None,
        retry_on_connection_error: bool = True,
        stop_on_error: bool = False,
    ) -> dict[str, Any]:
        """Dispatch `jobs` concurrently across all idle GPU profiles with work-stealing."""
        pending: list[PoolJob] = list(jobs)
        completed_ids: set[str] = set()
        failed: dict[str, str] = {}
        skipped: list[str] = []
        in_flight_ids: set[str] = set()
        retried_ids: set[str] = set()
        active_threads: list[threading.Thread] = []

        def _spawn_job(job: PoolJob, rt: ProfileRuntime) -> None:
            def _runner() -> None:
                err_to_report: Exception | None = None
                requeued = False
                try:
                    if on_job_start:
                        on_job_start(job, rt)
                    result = run_fn(job, rt)
                    with self._cond:
                        in_flight_ids.discard(job.job_id)
                        completed_ids.add(job.job_id)
                    self.release_worker(rt.profile_id, new_status="ready")
                    if on_worker_change:
                        on_worker_change()
                    if on_job_done:
                        on_job_done(job, rt, result)
                except InterruptedError as exc:
                    with self._cond:
                        in_flight_ids.discard(job.job_id)
                        failed[job.job_id] = str(exc)
                    self.release_worker(rt.profile_id, new_status="ready")
                    if on_worker_change:
                        on_worker_change()
                except Exception as exc:
                    is_conn_err = _is_connection_error(exc)
                    if is_conn_err:
                        self.release_worker(rt.profile_id, new_status="error", last_error=str(exc))
                    else:
                        self.release_worker(rt.profile_id, new_status="ready")
                    if on_worker_change:
                        on_worker_change()

                    with self._cond:
                        in_flight_ids.discard(job.job_id)
                        if (
                            retry_on_connection_error
                            and is_conn_err
                            and job.job_id not in retried_ids
                            and not cancel_event.is_set()
                        ):
                            has_other = any(
                                r.profile_id != rt.profile_id and r.status in ("ready", "busy", "connecting")
                                for r in self.manager.list_runtimes()
                            )
                            if has_other:
                                retried_ids.add(job.job_id)
                                pending.insert(0, job)
                                requeued = True
                        if not requeued:
                            failed[job.job_id] = str(exc)
                            err_to_report = exc
                        self._cond.notify_all()

                    if requeued and on_job_requeue:
                        on_job_requeue(job, rt, exc)
                    if err_to_report is not None and on_job_error:
                        on_job_error(job, rt, err_to_report)

            th = threading.Thread(target=_runner, daemon=True)
            active_threads.append(th)
            th.start()

        while True:
            if cancel_event.is_set():
                with self._cond:
                    if not in_flight_ids:
                        for j in pending:
                            failed[j.job_id] = "Đã dừng bởi người dùng."
                        pending.clear()
                        break

            if stop_on_error:
                with self._cond:
                    if failed and not in_flight_ids:
                        skipped.extend(j.job_id for j in pending)
                        pending.clear()
                        break

            # Fail jobs whose dependency failed (unless stop_on_error already halted new dispatches)
            with self._cond:
                stop_due_to_error = bool(stop_on_error and failed)
                if not stop_due_to_error:
                    still_pending: list[PoolJob] = []
                    dep_failed: list[tuple[PoolJob, list[str]]] = []
                    for j in pending:
                        failed_deps = sorted(d for d in j.dependency_ids() if d in failed)
                        if failed_deps:
                            dep_failed.append((j, failed_deps))
                        else:
                            still_pending.append(j)
                    pending = still_pending
                    for df, fdeps in dep_failed:
                        failed[df.job_id] = f"Phụ thuộc ({', '.join(fdeps)}) thất bại."
                else:
                    dep_failed = []

            for df, _fdeps in dep_failed:
                if on_job_error:
                    on_job_error(df, None, RuntimeError(failed[df.job_id]))

            with self._cond:
                if not pending and not in_flight_ids:
                    break
                stop_dispatching = cancel_event.is_set() or (stop_on_error and bool(failed))
                runnable = (
                    [j for j in pending if j.dependency_ids().issubset(completed_ids)]
                    if not stop_dispatching
                    else []
                )

                if not in_flight_ids and pending and not runnable and not stop_dispatching:
                    stuck_jobs = list(pending)
                    pending.clear()
                    for sj in stuck_jobs:
                        missing_deps = sorted(sj.dependency_ids() - completed_ids)
                        failed[sj.job_id] = (
                            f"Phụ thuộc vòng lặp hoặc không thể thỏa mãn: {', '.join(missing_deps)}."
                        )
                else:
                    stuck_jobs = []

            if stuck_jobs:
                for sj in stuck_jobs:
                    if on_job_error:
                        on_job_error(sj, None, RuntimeError(failed[sj.job_id]))
                break

            dispatched_any = False
            prev_error_ids = {
                r.profile_id for r in self.manager.list_runtimes() if r.status == "error"
            }
            for job in runnable:
                if cancel_event.is_set() or (stop_on_error and bool(failed)):
                    break
                rt = self._try_acquire_candidate(task_label=job.job_id)
                if rt is None:
                    break
                with self._cond:
                    if job in pending:
                        pending.remove(job)
                        in_flight_ids.add(job.job_id)
                    else:
                        # Should never happen, release cleanly
                        rt.status = "ready"
                        rt.current_task = ""
                        continue
                dispatched_any = True
                if on_worker_change:
                    on_worker_change()
                _spawn_job(job, rt)

            cur_error_ids = {
                r.profile_id for r in self.manager.list_runtimes() if r.status == "error"
            }
            if cur_error_ids != prev_error_ids and on_worker_change:
                on_worker_change()

            if dispatched_any:
                continue

            with self._cond:
                if not pending and not in_flight_ids:
                    break
                if not in_flight_ids and not cancel_event.is_set():
                    counts = self.summary_counts()
                    # No ready/busy/connecting workers exist at all -> fail remaining runnable jobs
                    if counts["ready"] == 0 and counts["busy"] == 0 and counts["connecting"] == 0:
                        for j in pending:
                            msg = "Không còn phiên GPU nào hoạt động để xử lý tiếp."
                            failed[j.job_id] = msg
                            if on_job_error:
                                on_job_error(j, None, RuntimeError(msg))
                        pending.clear()
                        break
                self._cond.wait(timeout=0.5)

        for th in active_threads:
            th.join(timeout=5.0)

        return {"completed": sorted(completed_ids), "failed": failed, "skipped": skipped}
