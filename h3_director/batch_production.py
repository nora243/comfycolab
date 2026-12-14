"""Batch planning, asset deduplication, and state management for multi-JSON production."""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
from typing import Any

from .schema import (
    extract_source_shot_id,
    get_shot_dependencies,
    load_script,
    make_unique_id,
    parse_frame_ref,
    randomize_script_durations,
    resolve_asset_path,
    set_project_asmr_last_frame,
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
    status: str = "pending"  # pending | running | done | error | missing_prompt | missing_local | waiting_local | skipped
    worker_id: str = ""
    error: str = ""
    source_mode: str = "auto"
    crop_to_aspect: bool = False
    edit_refs_required: bool = False


@dataclasses.dataclass
class BatchShotJob:
    """Payload for a single shot dispatched in the cross-script global GPU pool."""

    script_idx: int
    script_order: int
    script_item: BatchScriptItem
    shot_idx: int
    shot_id: str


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


def _break_dependency_cycles_dict(deps_map: dict[str, list[str]]) -> None:
    """Remove back-edges in `deps_map` in-place via 3-color DFS so scheduling never deadlocks."""
    color: dict[str, int] = {}

    def _dfs(tid: str) -> None:
        color[tid] = 1
        clean_deps: list[str] = []
        for dep_id in deps_map.get(tid) or []:
            if dep_id == tid or dep_id not in deps_map:
                continue
            c = color.get(dep_id, 0)
            if c == 1:
                continue
            clean_deps.append(dep_id)
            if c == 0:
                _dfs(dep_id)
        deps_map[tid] = clean_deps
        color[tid] = 2

    for tid in list(deps_map.keys()):
        if color.get(tid, 0) == 0:
            _dfs(tid)


def _break_asset_dependency_cycles(tasks: list[BatchAssetTask]) -> None:
    """Remove back-edges in `BatchAssetTask.depends_on` so batch scheduling never deadlocks."""
    deps_map = {t.task_id: list(t.depends_on) for t in tasks}
    _break_dependency_cycles_dict(deps_map)
    for t in tasks:
        t.depends_on = deps_map[t.task_id]


def build_asset_dependency_map(
    ref_ids: list[str],
    assets_map: dict[str, dict[str, Any]],
    assets_dir: pathlib.Path,
    project_id: str | None = None,
) -> dict[str, list[str]]:
    """Compute cycle-free `edit_refs` dependency graph among `ref_ids`."""
    target_set = set(ref_ids)
    dest_key_to_id: dict[str, str] = {}
    filename_to_id: dict[str, str] = {}
    for rid in ref_ids:
        info = assets_map.get(rid) or {}
        dest_p = resolve_asset_dest_path(rid, info, assets_dir, project_id)
        dest_key_to_id.setdefault(_norm_path_key(dest_p), rid)
        filename_to_id.setdefault(dest_p.name.lower(), rid)

    deps_map: dict[str, list[str]] = {}
    for rid in ref_ids:
        info = assets_map.get(rid) or {}
        deps: list[str] = []
        for er in info.get("edit_refs") or []:
            cand = _extract_edit_ref_candidate(er)
            dep_id = cand if cand in target_set else None
            if dep_id is None:
                cand_path = pathlib.Path(cand)
                if not cand_path.is_absolute():
                    cand_path = assets_dir / cand_path
                dep_id = dest_key_to_id.get(_norm_path_key(cand_path))
            if dep_id is None:
                dep_id = filename_to_id.get(pathlib.Path(cand).name.lower())
            if dep_id and dep_id != rid and dep_id not in deps:
                deps.append(dep_id)
        deps_map[rid] = deps

    _break_dependency_cycles_dict(deps_map)
    return deps_map


def build_batch_plan(
    script_paths: list[pathlib.Path],
    assets_dir: pathlib.Path,
    outputs_dir: pathlib.Path,
    overwrite_done: bool = False,
    include_missing_assets: bool = True,
    force_asmr_last_frame: bool | None = None,
    randomize_duration_range: tuple[float, float] | None = None,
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
            if force_asmr_last_frame is not None and data.get("template") in ("asmr_cut_half", "laser_cleaning"):
                set_project_asmr_last_frame(data, bool(force_asmr_last_frame))
            if randomize_duration_range is not None:
                lo, hi = randomize_duration_range
                randomize_script_durations(data, min_sec=lo, max_sec=hi)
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
            source_mode = str(info.get("source_mode") or "auto").strip().lower()
            if source_mode not in ("local", "auto"):
                source_mode = "auto"
            crop_to_aspect = bool(info.get("crop_to_aspect", False))
            edit_refs_required = bool(info.get("edit_refs_required", False))
            gp = str(info.get("gen_prompt") or "").strip()
            if source_mode == "local" or not gp:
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
                existing.crop_to_aspect = existing.crop_to_aspect or crop_to_aspect
                existing.edit_refs_required = existing.edit_refs_required or edit_refs_required

                if source_mode == "local":
                    existing.source_mode = "local"
                    existing.can_generate = False
                    existing.status = "missing_local"
                else:
                    should_upgrade = (
                        existing.source_mode == "auto"
                        and (
                            (not existing.gen_prompt and bool(gp))
                            or (bool(gp) and bool(edit_refs) and not existing.edit_refs)
                        )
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
                if source_mode == "local":
                    can_gen = False
                    task_status = "missing_local"
                else:
                    can_gen = bool(gp)
                    task_status = "pending" if can_gen else "missing_prompt"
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
                    status=task_status,
                    source_mode=source_mode,
                    crop_to_aspect=crop_to_aspect,
                    edit_refs_required=edit_refs_required,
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

        # Propagate blocked status when a required edit_refs dependency cannot be generated
        task_by_id = {t.task_id: t for t in ordered_tasks}
        changed = True
        while changed:
            changed = False
            for t in ordered_tasks:
                if not t.can_generate or not t.edit_refs_required:
                    continue
                blocked_by = [
                    task_by_id[dep_id]
                    for dep_id in t.depends_on
                    if dep_id in task_by_id and not task_by_id[dep_id].can_generate
                ]
                if blocked_by:
                    t.can_generate = False
                    t.status = (
                        "waiting_local"
                        if any(b.status in ("missing_local", "waiting_local") for b in blocked_by)
                        else "missing_prompt"
                    )
                    changed = True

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


def _norm_fs_key(path: pathlib.Path) -> str:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    return os.path.normcase(str(resolved))


def build_cross_script_shot_pool_jobs(
    scripts: list[BatchScriptItem],
    pending_by_script: dict[int, list[int]],
    outputs_dir: pathlib.Path | None = None,
) -> list[PoolJob]:
    """Build ONE unified dependency-aware `PoolJob` queue across all queued scripts.

    Jobs are ordered script-by-script (`script 0`, then `script 1`, ...) so FIFO
    work-stealing in `WorkerPool.run_batch_parallel` finishes earlier scripts as
    soon as possible while immediately keeping idle GPUs busy on subsequent
    scripts (zero per-script synchronization barrier).

    Preserves:
    - Globally unique `job_id` (`S{script_idx}:{shot_id}`) even when multiple
      JSON scripts reuse the same shot IDs (`SHOT_01`, `CUT_01`, ...).
    - Intra-script dependencies (`@PREV_LAST_FRAME`, `@FRAME:...`, `from_video`).
    - Cross-script video file dependencies when a shot references another queued
      script's output `.mp4` via `@FRAME:<path>:...` or `from_video`.
    - Sequential serialization if two queued scripts target the exact same
      output `.mp4` file path (duplicate `project_id` + same `shot_id`).
    """
    script_pending_shot_ids: dict[int, set[str]] = {}
    output_path_to_job_id: dict[str, str] = {}
    same_output_prev_dep: dict[str, str] = {}

    for script_idx, item in enumerate(scripts):
        pending_indices = pending_by_script.get(script_idx) or []
        shots_list = item.data.get("shots") or []
        pending_ids: set[str] = set()
        for s_idx in pending_indices:
            sid = str(shots_list[s_idx]["id"])
            pending_ids.add(sid)
            gid = f"S{script_idx}:{sid}"
            if outputs_dir is not None:
                out_key = _norm_fs_key(outputs_dir / item.project_id / f"{sid}.mp4")
                prev_gid = output_path_to_job_id.get(out_key)
                if prev_gid is not None and prev_gid != gid:
                    same_output_prev_dep[gid] = prev_gid
                output_path_to_job_id[out_key] = gid
        script_pending_shot_ids[script_idx] = pending_ids

    jobs: list[PoolJob] = []
    for script_idx, item in enumerate(scripts):
        pending_indices = pending_by_script.get(script_idx) or []
        if not pending_indices:
            continue
        shots_list = item.data.get("shots") or []
        assets_map = item.data.get("assets") or {}
        all_shot_ids = {str(s.get("id", "")) for s in shots_list if s.get("id")}
        pending_ids = script_pending_shot_ids[script_idx]

        for s_idx in pending_indices:
            sh = shots_list[s_idx]
            sid = str(sh["id"])
            gid = f"S{script_idx}:{sid}"
            deps: set[str] = set()

            # 1. Intra-script shot dependencies
            for dep_sid in get_shot_dependencies(sh, s_idx, shots_list, assets_map):
                if dep_sid != sid and dep_sid in pending_ids:
                    deps.add(f"S{script_idx}:{dep_sid}")

            # 2. Same-output-file serialization across duplicate project_ids
            prev_same = same_output_prev_dep.get(gid)
            if prev_same and prev_same != gid:
                deps.add(prev_same)

            # 3. Cross-script video file dependencies (@FRAME:<path> or asset.from_video)
            if outputs_dir is not None and output_path_to_job_id:
                for ref_id in sh.get("refs") or []:
                    if ref_id == "@PREV_LAST_FRAME":
                        continue
                    ext_source = ""
                    parsed = parse_frame_ref(ref_id)
                    if parsed is not None:
                        src_sid = extract_source_shot_id(
                            parsed.get("source", ""),
                            all_shot_ids,
                            explicit_shot=bool(parsed.get("explicit_shot")),
                        )
                        if src_sid is None:
                            ext_source = str(parsed.get("source") or "").strip()
                    else:
                        info = assets_map.get(ref_id)
                        if info and isinstance(info.get("from_video"), dict):
                            fv_src = str(info["from_video"].get("source") or "").strip()
                            if extract_source_shot_id(fv_src, all_shot_ids) is None:
                                ext_source = fv_src

                    if not ext_source:
                        continue

                    cand_path = pathlib.Path(ext_source)
                    if cand_path.is_absolute():
                        candidates = [cand_path]
                    else:
                        candidates = [
                            outputs_dir / item.project_id / cand_path,
                            outputs_dir / cand_path,
                            outputs_dir.parent / cand_path,
                        ]
                    for cand in candidates:
                        dep_gid = output_path_to_job_id.get(_norm_fs_key(cand))
                        if dep_gid and dep_gid != gid:
                            deps.add(dep_gid)
                            break

            jobs.append(
                PoolJob(
                    job_id=gid,
                    payload=BatchShotJob(
                        script_idx=script_idx,
                        script_order=script_idx + 1,
                        script_item=item,
                        shot_idx=s_idx,
                        shot_id=sid,
                    ),
                    depends_on=deps if deps else None,
                )
            )
    return jobs
