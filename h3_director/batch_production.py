"""Batch planning, asset deduplication, and state management for multi-JSON production."""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
from typing import Any

from .schema import (
    get_shot_dependencies,
    load_script,
    make_unique_id,
    parse_frame_ref,
    resolve_asset_path,
)
from .worker_pool import PoolJob


@dataclasses.dataclass
class BatchScriptItem:
    """One JSON script queued in the multi-JSON batch production pipeline."""

    path: pathlib.Path
    data: dict[str, Any]
    project_id: str
    project_title: str
    aspect_ratio: str
    total_assets: int
    total_shots: int
    done_shots: int
    pending_shot_indices: list[int]
    missing_asset_ids: list[str]
    missing_prompt_asset_ids: list[str]
    status: str = "pending"  # pending | assets | rendering | merging | done | error | stopped
    status_detail: str = ""
    rendered_ok: int = 0
    rendered_failed: int = 0
    merged_output: pathlib.Path | None = None


@dataclasses.dataclass
class BatchAssetTask:
    """A deduplicated missing reference image task across all queued scripts."""

    task_id: str
    ref_id: str
    dest_path: pathlib.Path
    file_spec: str
    gen_prompt: str
    edit_refs: list[str]
    aspect_ratio: str
    project_id: str
    script_names: list[str]
    source_assets_map: dict[str, dict[str, Any]]
    depends_on: list[str] = dataclasses.field(default_factory=list)
    can_generate: bool = True
    status: str = "pending"  # pending | running | done | error | missing_prompt | skipped
    worker_id: str = ""
    error: str = ""


@dataclasses.dataclass
class BatchProductionPlan:
    """Aggregated plan covering all selected scripts and deduplicated missing assets."""

    scripts: list[BatchScriptItem]
    asset_tasks: list[BatchAssetTask]
    duplicate_project_ids: dict[str, list[str]]
    total_pending_shots: int
    total_done_shots: int
    total_shots: int
    generatable_assets_count: int
    unprompted_missing_assets_count: int


def load_project_state(
    outputs_dir: pathlib.Path, project_id: str
) -> dict[str, dict[str, Any]]:
    """Load `outputs/<project_id>/state.json` safely, returning `{}` if absent or invalid."""
    state_path = outputs_dir / project_id / "state.json"
    if not state_path.is_file():
        return {}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
    except Exception:
        pass
    return {}


def save_project_state(
    outputs_dir: pathlib.Path, project_id: str, state: dict[str, dict[str, Any]]
) -> None:
    """Persist `outputs/<project_id>/state.json` as formatted UTF-8 JSON."""
    state_path = outputs_dir / project_id / "state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def compute_pending_shot_indices(
    data: dict[str, Any],
    render_state: dict[str, dict[str, Any]],
    overwrite_done: bool = False,
) -> tuple[list[int], int]:
    """Return `(pending_indices, done_count)` matching single-script Run All resume rules."""
    pending: list[int] = []
    done_count = 0
    shots = data.get("shots") or []
    for idx, shot in enumerate(shots):
        sid = str(shot.get("id", ""))
        st = render_state.get(sid) or {}
        out_file = str(st.get("output_file") or "")
        is_done = (
            st.get("status") == "done"
            and bool(out_file)
            and pathlib.Path(out_file).is_file()
        )
        if is_done:
            done_count += 1
        if overwrite_done or not is_done:
            pending.append(idx)
    return pending, done_count


def resolve_asset_dest_path(
    ref_id: str,
    info: dict[str, Any],
    assets_dir: pathlib.Path,
    project_id: str | None = None,
) -> pathlib.Path:
    """Resolve existing asset path or compute destination path for generating a missing asset."""
    raw_file = str(info.get("file") or "").strip()
    if raw_file:
        existing = resolve_asset_path(raw_file, assets_dir, project_id)
        if existing.is_file():
            return existing
        cand = pathlib.Path(raw_file)
        if cand.is_absolute():
            return cand
        return assets_dir / cand
    return assets_dir / f"{ref_id}.png"


def _extract_edit_ref_candidate(spec: str) -> str:
    raw = str(spec or "").strip()
    if " (" in raw:
        return raw.split(" (", 1)[0].strip()
    return raw


def collect_needed_asset_ids(
    data: dict[str, Any], shot_indices: list[int]
) -> list[str]:
    """Collect ordered unique asset IDs needed by `shot_indices`, including transitive `edit_refs`."""
    assets = data.get("assets") or {}
    shots = data.get("shots") or []

    # Build lowercase filename -> asset_id lookup for edit_refs written as filenames
    filename_to_id: dict[str, str] = {}
    for aid, info in assets.items():
        fname = str(info.get("file") or "").strip()
        if fname:
            filename_to_id.setdefault(pathlib.Path(fname).name.lower(), aid)

    ordered: list[str] = []
    seen: set[str] = set()
    queue: list[str] = []

    def _enqueue(aid: str) -> None:
        if aid in assets and aid not in seen:
            seen.add(aid)
            queue.append(aid)

    for s_idx in shot_indices:
        if not (0 <= s_idx < len(shots)):
            continue
        shot = shots[s_idx]
        for ref_id in shot.get("refs") or []:
            if ref_id == "@PREV_LAST_FRAME" or parse_frame_ref(ref_id) is not None:
                continue
            _enqueue(str(ref_id))

    while queue:
        cur_id = queue.pop(0)
        ordered.append(cur_id)
        info = assets.get(cur_id) or {}
        for er in info.get("edit_refs") or []:
            cand = _extract_edit_ref_candidate(er)
            if cand in assets:
                _enqueue(cand)
            else:
                by_name = filename_to_id.get(pathlib.Path(cand).name.lower())
                if by_name:
                    _enqueue(by_name)

    return ordered


def _norm_path_key(path: pathlib.Path) -> str:
    try:
        resolved = path.resolve()
    except Exception:
        resolved = path
    return os.path.normcase(str(resolved))


def _break_asset_dependency_cycles(tasks: list[BatchAssetTask]) -> None:
    """Remove back-edges in `BatchAssetTask.depends_on` so batch scheduling never deadlocks."""
    task_by_id = {t.task_id: t for t in tasks}
    color: dict[str, int] = {}

    def _dfs(tid: str) -> None:
        color[tid] = 1
        task = task_by_id[tid]
        clean_deps: list[str] = []
        for dep_id in task.depends_on:
            if dep_id == tid or dep_id not in task_by_id:
                continue
            c = color.get(dep_id, 0)
            if c == 1:
                continue
            clean_deps.append(dep_id)
            if c == 0:
                _dfs(dep_id)
        task.depends_on = clean_deps
        color[tid] = 2

    for t in tasks:
        if color.get(t.task_id, 0) == 0:
            _dfs(t.task_id)


def build_batch_plan(
    script_paths: list[pathlib.Path],
    assets_dir: pathlib.Path,
    outputs_dir: pathlib.Path,
    overwrite_done: bool = False,
    include_missing_assets: bool = True,
) -> tuple[BatchProductionPlan, list[tuple[pathlib.Path, str]]]:
    """Load multiple scripts, inspect state, and build a deduplicated production plan."""
    scripts: list[BatchScriptItem] = []
    load_errors: list[tuple[pathlib.Path, str]] = []
    pid_to_files: dict[str, list[str]] = {}

    task_by_dest: dict[str, BatchAssetTask] = {}
    ordered_tasks: list[BatchAssetTask] = []
    used_task_ids: set[str] = set()

    for path in script_paths:
        p = pathlib.Path(path)
        try:
            data = load_script(p)
        except Exception as exc:
            load_errors.append((p, str(exc)))
            continue

        project = data.get("project") or {}
        project_id = str(project.get("id") or "h3_project").strip() or "h3_project"
        project_title = str(project.get("title") or project_id).strip()
        aspect_ratio = str(project.get("aspect_ratio") or "9:16").strip() or "9:16"
        pid_to_files.setdefault(project_id, []).append(p.name)

        state = load_project_state(outputs_dir, project_id)
        pending_indices, done_count = compute_pending_shot_indices(
            data, state, overwrite_done=overwrite_done
        )

        assets = data.get("assets") or {}
        shots = data.get("shots") or []
        needed_ids = collect_needed_asset_ids(data, pending_indices)

        missing_ids: list[str] = []
        missing_prompt_ids: list[str] = []

        for ref_id in needed_ids:
            info = assets.get(ref_id)
            if not info or isinstance(info.get("from_video"), dict):
                continue

            dest_path = resolve_asset_dest_path(ref_id, info, assets_dir, project_id)
            if dest_path.is_file():
                continue

            missing_ids.append(ref_id)
            gp = str(info.get("gen_prompt") or "").strip()
            if not gp:
                missing_prompt_ids.append(ref_id)

            if not include_missing_assets:
                continue

            dest_key = _norm_path_key(dest_path)
            edit_refs = [str(x).strip() for x in (info.get("edit_refs") or []) if str(x).strip()]
            existing = task_by_dest.get(dest_key)

            if existing is not None:
                if p.name not in existing.script_names:
                    existing.script_names.append(p.name)
                for aid, ainfo in assets.items():
                    existing.source_assets_map.setdefault(aid, dict(ainfo))

                should_upgrade = (not existing.gen_prompt and bool(gp)) or (
                    bool(gp) and bool(edit_refs) and not existing.edit_refs
                )
                if should_upgrade:
                    existing.gen_prompt = gp
                    existing.edit_refs = edit_refs
                    existing.can_generate = True
                    existing.status = "pending"
                    existing.aspect_ratio = aspect_ratio
                    existing.project_id = project_id
            else:
                task_id = make_unique_id(ref_id, used_task_ids)
                used_task_ids.add(task_id)
                can_gen = bool(gp)
                task = BatchAssetTask(
                    task_id=task_id,
                    ref_id=ref_id,
                    dest_path=dest_path,
                    file_spec=str(info.get("file") or dest_path.name),
                    gen_prompt=gp,
                    edit_refs=edit_refs,
                    aspect_ratio=aspect_ratio,
                    project_id=project_id,
                    script_names=[p.name],
                    source_assets_map={aid: dict(ainfo) for aid, ainfo in assets.items()},
                    can_generate=can_gen,
                    status="pending" if can_gen else "missing_prompt",
                )
                task_by_dest[dest_key] = task
                ordered_tasks.append(task)

        scripts.append(
            BatchScriptItem(
                path=p,
                data=data,
                project_id=project_id,
                project_title=project_title,
                aspect_ratio=aspect_ratio,
                total_assets=len(assets),
                total_shots=len(shots),
                done_shots=done_count,
                pending_shot_indices=pending_indices,
                missing_asset_ids=missing_ids,
                missing_prompt_asset_ids=missing_prompt_ids,
                status="done" if not pending_indices else "pending",
                status_detail="Đã xong từ trước" if not pending_indices else "",
            )
        )

    if ordered_tasks:
        ref_id_to_task: dict[str, str] = {}
        dest_key_to_task: dict[str, str] = {}
        filename_to_task: dict[str, str] = {}
        for t in ordered_tasks:
            ref_id_to_task.setdefault(t.ref_id, t.task_id)
            dest_key_to_task[_norm_path_key(t.dest_path)] = t.task_id
            filename_to_task.setdefault(t.dest_path.name.lower(), t.task_id)

        for t in ordered_tasks:
            deps: list[str] = []
            for er in t.edit_refs:
                cand = _extract_edit_ref_candidate(er)
                dep_tid = ref_id_to_task.get(cand)
                if dep_tid is None:
                    cand_path = pathlib.Path(cand)
                    if not cand_path.is_absolute():
                        cand_path = assets_dir / cand_path
                    dep_tid = dest_key_to_task.get(_norm_path_key(cand_path))
                if dep_tid is None:
                    dep_tid = filename_to_task.get(pathlib.Path(cand).name.lower())
                if dep_tid and dep_tid != t.task_id and dep_tid not in deps:
                    deps.append(dep_tid)
            t.depends_on = deps

        _break_asset_dependency_cycles(ordered_tasks)

    duplicate_project_ids = {
        pid: files for pid, files in pid_to_files.items() if len(files) > 1
    }

    total_shots = sum(s.total_shots for s in scripts)
    total_done = sum(s.done_shots for s in scripts)
    total_pending = sum(len(s.pending_shot_indices) for s in scripts)
    gen_count = sum(1 for t in ordered_tasks if t.can_generate)
    unprompted_count = sum(1 for t in ordered_tasks if not t.can_generate)

    plan = BatchProductionPlan(
        scripts=scripts,
        asset_tasks=ordered_tasks,
        duplicate_project_ids=duplicate_project_ids,
        total_pending_shots=total_pending,
        total_done_shots=total_done,
        total_shots=total_shots,
        generatable_assets_count=gen_count,
        unprompted_missing_assets_count=unprompted_count,
    )
    return plan, load_errors


def build_asset_pool_jobs(asset_tasks: list[BatchAssetTask]) -> list[PoolJob]:
    """Convert runnable `BatchAssetTask` entries into dependency-aware `PoolJob` items."""
    runnable = [t for t in asset_tasks if t.can_generate]
    runnable_ids = {t.task_id for t in runnable}
    jobs: list[PoolJob] = []
    for t in runnable:
        deps = {d for d in t.depends_on if d in runnable_ids and d != t.task_id}
        jobs.append(
            PoolJob(
                job_id=t.task_id,
                payload=t,
                depends_on=deps if deps else None,
            )
        )
    return jobs


def build_shot_pool_jobs(
    data: dict[str, Any], shot_indices: list[int]
) -> list[PoolJob]:
    """Convert selected shot indices of a script into dependency-aware `PoolJob` items."""
    shots_list = data.get("shots") or []
    assets_map = data.get("assets") or {}
    batch_shot_ids = {shots_list[i]["id"] for i in shot_indices}
    jobs: list[PoolJob] = []
    for s_idx in shot_indices:
        sh = shots_list[s_idx]
        deps = get_shot_dependencies(sh, s_idx, shots_list, assets_map) & batch_shot_ids
        deps.discard(sh["id"])
        jobs.append(
            PoolJob(
                job_id=sh["id"],
                payload=s_idx,
                depends_on=deps if deps else None,
            )
        )
    return jobs
