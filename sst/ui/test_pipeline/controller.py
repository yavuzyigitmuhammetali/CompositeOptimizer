from __future__ import annotations

import itertools
import json
import math
import os
import threading
import uuid
from copy import deepcopy
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from PySide6.QtCore import QObject, QProcess, Signal

from sst.ui.rule_weight_limits import ABSOLUTE_RULE_WEIGHT_MAX, normalize_rule_weight_max
from sst.ui.test_pipeline.types import (
    StepResult,
    StepStatus,
    TestRecommendation,
    TestStepId,
)
from sst.worker_main import _build_problem_for_streaming


def _clone_request(payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        encoded = json.dumps(payload, ensure_ascii=False)
        decoded = json.loads(encoded)
        if isinstance(decoded, dict):
            return decoded
    except Exception:
        pass
    return deepcopy(payload) if isinstance(payload, dict) else {}


def _split_error_messages(exc: Exception) -> List[str]:
    text = str(exc or "").strip()
    if not text:
        return ["Bilinmeyen hata."]
    parts = [chunk.strip() for chunk in text.split(";")]
    return [chunk for chunk in parts if chunk]


def _known_rule_names(request: Dict[str, Any]) -> List[str]:
    raw_rules = request.get("rules")
    if not isinstance(raw_rules, list):
        return []
    names: List[str] = []
    for entry in raw_rules:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name")
        if isinstance(name, str) and name.strip():
            names.append(name.strip())
    return names


def _tag_message(message: str, rule_names: Sequence[str]) -> str:
    lowered = str(message).lower()
    for rule_name in rule_names:
        if str(rule_name).lower() in lowered:
            return f"[{rule_name}] {message}"
    return message


def _active_hard_rule_names(request: Dict[str, Any]) -> List[str]:
    raw_rules = request.get("rules")
    if not isinstance(raw_rules, list):
        return []
    names: List[str] = []
    for entry in raw_rules:
        if not isinstance(entry, dict):
            continue
        if not bool(entry.get("enabled", True)):
            continue
        mode = str(entry.get("mode", "SOFT")).upper()
        if mode != "HARD":
            continue
        name = str(entry.get("name", "")).strip()
        if name:
            names.append(name)
    return names


def _active_soft_rules(request: Dict[str, Any]) -> List[Dict[str, Any]]:
    rules: List[Dict[str, Any]] = []
    by_name: Dict[str, Dict[str, Any]] = {}

    raw_rules = request.get("rules")
    if isinstance(raw_rules, list):
        for entry in raw_rules:
            if not isinstance(entry, dict):
                continue
            if not bool(entry.get("enabled", True)):
                continue
            mode = str(entry.get("mode", "SOFT")).upper()
            if mode != "SOFT":
                continue
            name = str(entry.get("name", "")).strip()
            if not name:
                continue
            try:
                weight = int(entry.get("weight", 1))
            except Exception:
                weight = 1
            by_name[name] = {"name": name, "weight": max(0, weight)}

    # Drop-off strategy is a SOFT objective rule sourced from request["drop_off"].
    # Include it explicitly so Test Lab advisor can see current UI weight changes.
    drop_off = request.get("drop_off")
    if isinstance(drop_off, dict) and bool(drop_off.get("enabled", True)):
        try:
            drop_weight = int(drop_off.get("weight", 0) or 0)
        except Exception:
            drop_weight = 0
        drop_entry: Dict[str, Any] = {"name": "DropOffStrategy", "weight": max(0, drop_weight)}
        strategy_id = str(drop_off.get("strategy_id", "")).strip()
        if strategy_id:
            drop_entry["strategy_id"] = strategy_id
        by_name["DropOffStrategy"] = drop_entry

    rules.extend(by_name.values())
    return rules


def _with_uniform_soft_weights(request: Dict[str, Any], *, uniform_weight: int) -> Dict[str, Any]:
    normalized_weight = max(1, int(uniform_weight))
    cloned = _clone_request(request)

    raw_rules = cloned.get("rules")
    if isinstance(raw_rules, list):
        updated: List[Dict[str, Any]] = []
        for entry in raw_rules:
            if not isinstance(entry, dict):
                continue
            item = dict(entry)
            enabled = bool(item.get("enabled", True))
            mode = str(item.get("mode", "SOFT")).upper()
            if enabled and mode == "SOFT":
                item["weight"] = int(normalized_weight)
            updated.append(item)
        cloned["rules"] = updated

    drop_off = cloned.get("drop_off")
    if isinstance(drop_off, dict) and bool(drop_off.get("enabled", True)):
        drop_clone = dict(drop_off)
        drop_clone["weight"] = int(normalized_weight)
        cloned["drop_off"] = drop_clone

    return cloned


def _normalize_rule_key(value: Any) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    return "".join(char for char in text if char.isalnum())


def _rule_report_lookup(rule_report: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Tuple[str, Any]]]:
    exact: Dict[str, Any] = {}
    normalized: Dict[str, Tuple[str, Any]] = {}
    if not isinstance(rule_report, dict):
        return exact, normalized
    for raw_key, raw_value in rule_report.items():
        key = str(raw_key)
        exact[key] = raw_value
        norm = _normalize_rule_key(key)
        if norm and norm not in normalized:
            normalized[norm] = (key, raw_value)
    return exact, normalized


def _resolve_rule_report_entry(
    rule_report: Dict[str, Any],
    rule_name: str,
    *,
    exact_index: Optional[Dict[str, Any]] = None,
    normalized_index: Optional[Dict[str, Tuple[str, Any]]] = None,
) -> Tuple[Any, Optional[str]]:
    exact = exact_index if isinstance(exact_index, dict) else {}
    normalized = normalized_index if isinstance(normalized_index, dict) else {}
    if not exact and not normalized:
        exact, normalized = _rule_report_lookup(rule_report)

    if rule_name in exact:
        return exact.get(rule_name), rule_name
    norm = _normalize_rule_key(rule_name)
    if norm and norm in normalized:
        matched_key, entry = normalized[norm]
        return entry, matched_key
    return None, None


def _with_disabled_rules(request: Dict[str, Any], disabled_rule_names: Iterable[str]) -> Dict[str, Any]:
    disabled_set = {str(item).strip() for item in disabled_rule_names if str(item).strip()}
    cloned = _clone_request(request)
    rules = cloned.get("rules")
    if not isinstance(rules, list):
        return cloned
    updated_rules: List[Dict[str, Any]] = []
    for entry in rules:
        if not isinstance(entry, dict):
            continue
        item = dict(entry)
        name = str(item.get("name", "")).strip()
        if name in disabled_set:
            item["enabled"] = False
        updated_rules.append(item)
    cloned["rules"] = updated_rules
    return cloned


def _with_hard_rules_only(request: Dict[str, Any]) -> Dict[str, Any]:
    cloned = _clone_request(request)
    rules = cloned.get("rules")
    if isinstance(rules, list):
        updated_rules: List[Dict[str, Any]] = []
        for entry in rules:
            if not isinstance(entry, dict):
                continue
            item = dict(entry)
            mode = str(item.get("mode", "SOFT")).upper()
            if mode != "HARD":
                item["enabled"] = False
            updated_rules.append(item)
        cloned["rules"] = updated_rules

    # Drop-off strategy is always soft objective guidance; disable it in hard-only analysis.
    drop_off = cloned.get("drop_off")
    if isinstance(drop_off, dict):
        drop_clone = dict(drop_off)
        drop_clone["enabled"] = False
        cloned["drop_off"] = drop_clone

    return cloned


def _max_cpu_workers() -> int:
    return max(1, int(os.cpu_count() or 1))


def _with_max_performance_solve(request: Dict[str, Any]) -> Dict[str, Any]:
    cloned = _clone_request(request)
    solve_cfg = cloned.get("solve")
    if not isinstance(solve_cfg, dict):
        solve_cfg = {}
    else:
        solve_cfg = dict(solve_cfg)
    solve_cfg["num_search_workers"] = _max_cpu_workers()
    solve_cfg["deterministic"] = False
    cloned["solve"] = solve_cfg
    return cloned


def _normalize_probe_status(status_name: str) -> str:
    normalized = str(status_name or "").strip().upper()
    if normalized in {"OPTIMAL", "FEASIBLE"}:
        return "FEASIBLE"
    if normalized in {"INFEASIBLE", "UNKNOWN", "MODEL_INVALID"}:
        return normalized
    return "ERROR"


def _disabled_rule_names(request: Dict[str, Any]) -> Tuple[str, ...]:
    disabled: List[str] = []
    rules = request.get("rules")
    if not isinstance(rules, list):
        return tuple(disabled)
    for entry in rules:
        if not isinstance(entry, dict):
            continue
        if bool(entry.get("enabled", True)):
            continue
        name = str(entry.get("name", "")).strip()
        if name:
            disabled.append(name)
    return tuple(disabled)


def _solve_request_status(
    request: Dict[str, Any],
    *,
    time_limit_s: float,
    stop_event: Optional[threading.Event] = None,
    explain_infeasibility: bool = False,
) -> Tuple[str, Optional[Any]]:
    if stop_event is not None and stop_event.is_set():
        return "STOPPED", None

    try:
        problem = _build_problem_for_streaming(request)
    except Exception:
        return "ERROR", None

    stop_flag = stop_event or threading.Event()
    stop_poller_done = threading.Event()
    solver_holder: Dict[str, Any] = {}

    def _on_solver_created(solver: Any) -> None:
        solver_holder["solver"] = solver

    poller: Optional[threading.Thread] = None
    if stop_event is not None:

        def _poll_stop() -> None:
            while not stop_poller_done.wait(0.05):
                if not stop_flag.is_set():
                    continue
                solver = solver_holder.get("solver")
                if solver is None:
                    continue
                try:
                    solver.StopSearch()
                except Exception:
                    pass
                return

        poller = threading.Thread(target=_poll_stop, daemon=True)
        poller.start()

    try:
        solution = problem.solve(
            stage="feasible",
            time_limit_s=float(max(0.1, time_limit_s)),
            explain_infeasibility=bool(explain_infeasibility),
            validate_inputs=True,
            enable_objective=False,
            on_solver_created=_on_solver_created if stop_event is not None else None,
        )
    finally:
        stop_poller_done.set()
        if poller is not None:
            poller.join(timeout=0.2)

    if stop_flag.is_set():
        return "STOPPED", solution
    return _normalize_probe_status(getattr(solution, "status", "")), solution


def _is_feasible_request(request: Dict[str, Any], *, time_limit_s: float) -> bool:
    status, _solution = _solve_request_status(
        request,
        time_limit_s=time_limit_s,
        stop_event=None,
        explain_infeasibility=False,
    )
    return status == "FEASIBLE"


def run_static_consistency_check(request: Dict[str, Any]) -> StepResult:
    rule_names = _known_rule_names(request)
    try:
        _build_problem_for_streaming(request)
    except Exception as exc:
        messages = [_tag_message(msg, rule_names) for msg in _split_error_messages(exc)]
        return StepResult(
            step_id=TestStepId.STATIC_CONSISTENCY,
            status=StepStatus.ERROR,
            summary="Statik tutarlilik testinde celiski bulundu.",
            messages=messages,
            is_final=True,
        )
    return StepResult(
        step_id=TestStepId.STATIC_CONSISTENCY,
        status=StepStatus.SUCCESS,
        summary="Statik tutarlilik testi basarili.",
        messages=["Panel/lock/target/rule konfigurasyonu tutarli gorunuyor."],
        is_final=True,
    )


def _normalize_infeasibility_labels(labels: Sequence[str]) -> List[str]:
    messages: List[str] = []
    for raw in labels:
        text = str(raw or "").strip()
        if not text:
            continue
        if text.startswith("hard_rule:"):
            rule_name = text.split(":", 1)[1].strip() or "Bilinmeyen kural"
            messages.append(f"{rule_name} (HARD) nedeniyle imkansizlik olusuyor olabilir.")
            continue
        messages.append(text)
    return messages


def run_infeasibility_analysis(
    request: Dict[str, Any],
    *,
    depth_mode: str,
    stop_event: Optional[threading.Event] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
    progress_event_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> StepResult:
    stop_flag = stop_event or threading.Event()

    def _progress(message: str) -> None:
        callback = progress_cb
        if callback is None:
            return
        try:
            callback(str(message))
        except Exception:
            pass

    def _progress_event(event: str, **payload: Any) -> None:
        callback = progress_event_cb
        if callback is None:
            return
        event_payload: Dict[str, Any] = {
            "step_id": TestStepId.INFEASIBILITY_ANALYSIS.value,
            "event": str(event),
        }
        event_payload.update(payload)
        try:
            callback(event_payload)
        except Exception:
            pass

    depth = str(depth_mode or "FAST").strip().upper()
    if depth not in {"FAST", "DEEP"}:
        depth = "FAST"

    if stop_flag.is_set():
        return StepResult(
            step_id=TestStepId.INFEASIBILITY_ANALYSIS,
            status=StepStatus.STOPPED,
            summary="Imkansizlik analizi kullanici tarafindan durduruldu.",
            messages=[],
            is_final=True,
        )

    hard_only_request = _with_hard_rules_only(request)
    hard_only_request = _with_max_performance_solve(hard_only_request)
    workers = _max_cpu_workers()
    probe_limit_s = 60.0
    hard_rules = _active_hard_rule_names(hard_only_request)
    max_group_size = 1 if depth == "FAST" else len(hard_rules)
    _progress_event(
        "analysis_start",
        workers=workers,
        probe_time_limit_s=probe_limit_s,
        hard_rule_count=len(hard_rules),
        depth=depth,
        max_group_size=max_group_size,
    )

    messages: List[str] = [
        "Soft kurallar gecici olarak devre disi birakildi; yalnizca HARD kurallar analiz edildi.",
        f"Tum denemelerde maksimum donanim kullaniliyor (workers={workers}).",
        f"Her kombinasyon icin sure limiti: {int(probe_limit_s)}sn.",
    ]
    if depth == "FAST":
        messages.append("FAST mod: yalnizca tekli (1'li) hard-kural kapatma denemeleri yapildi.")
    else:
        messages.append("DEEP mod: tum hard-kural kombinasyon seviyeleri tarandi.")

    if not hard_rules:
        messages.append("Aktif HARD kural bulunamadigi icin kombinasyonlu analiz yapilamadi.")
        _progress_event("analysis_done", status="NO_HARD_RULE")
        return StepResult(
            step_id=TestStepId.INFEASIBILITY_ANALYSIS,
            status=StepStatus.WARNING,
            summary="Infeasibility Analysis tamamlandi (HARD kural yok).",
            messages=messages,
            is_final=True,
            data={"mode": depth, "workers": workers, "hard_rules": []},
        )

    _progress(
        f"Infeasibility Analysis basladi: {len(hard_rules)} HARD kural, workers={workers}, timeout={int(probe_limit_s)}sn."
    )

    baseline_status, baseline_solution = _solve_request_status(
        hard_only_request,
        time_limit_s=probe_limit_s,
        stop_event=stop_flag,
        explain_infeasibility=True,
    )

    if baseline_status == "STOPPED" or stop_flag.is_set():
        _progress_event("analysis_stopped", status="STOPPED")
        return StepResult(
            step_id=TestStepId.INFEASIBILITY_ANALYSIS,
            status=StepStatus.STOPPED,
            summary="Infeasibility Analysis kullanici tarafindan durduruldu.",
            messages=messages,
            is_final=True,
            data={"mode": depth, "workers": workers},
        )

    assumption_messages: List[str] = []
    if baseline_solution is not None:
        assumption_messages = _normalize_infeasibility_labels(
            list(getattr(baseline_solution, "infeasible_assumptions", []) or [])
        )
    if assumption_messages:
        messages.extend(assumption_messages)
    _progress_event(
        "baseline_result",
        status=baseline_status,
        assumptions=list(assumption_messages),
    )

    if baseline_status == "FEASIBLE":
        messages.append("Tum HARD kurallar aktifken en az bir feasible cozum bulundu.")
        _progress_event("analysis_done", status="FEASIBLE")
        return StepResult(
            step_id=TestStepId.INFEASIBILITY_ANALYSIS,
            status=StepStatus.SUCCESS,
            summary="Hard-kural seti feasible gorunuyor.",
            messages=messages,
            is_final=True,
            data={"mode": depth, "status": "FEASIBLE", "workers": workers},
        )

    if baseline_status == "ERROR":
        messages.append("Hard-only model kurulumu/solve adimi basarisiz oldu.")
        _progress_event("analysis_done", status="ERROR")
        return StepResult(
            step_id=TestStepId.INFEASIBILITY_ANALYSIS,
            status=StepStatus.ERROR,
            summary="Imkansizlik analizi baslatilamadi.",
            messages=messages,
            is_final=True,
            data={"mode": depth, "status": "ERROR", "workers": workers},
        )

    if baseline_status == "UNKNOWN":
        messages.append("Tum HARD kurallar aktifken 60sn icinde karar verilemedi (UNKNOWN).")
    elif baseline_status == "INFEASIBLE":
        messages.append("Tum HARD kurallar aktifken model INFEASIBLE.")
    elif baseline_status == "MODEL_INVALID":
        messages.append("Hard-only model MODEL_INVALID dondu; yine de kombinasyon taramasi devam ediyor.")

    feasible_hits: List[Tuple[str, ...]] = []
    feasible_hit_sets: List[Set[str]] = []
    unknown_hits: List[Tuple[str, ...]] = []
    tested_count = 0
    skipped_count = 0

    for group_size in range(1, max_group_size + 1):
        combo_total = int(math.comb(len(hard_rules), group_size))
        _progress(f"Asama {group_size}: {combo_total} kombinasyon taraniyor.")
        _progress_event("stage_start", stage=group_size, total=combo_total)
        stage_tested = 0
        stage_skipped = 0
        for combo_index, combo in enumerate(itertools.combinations(hard_rules, group_size), start=1):
            if stop_flag.is_set():
                data = {
                    "mode": depth,
                    "status": baseline_status,
                    "workers": workers,
                    "tested_combinations": tested_count,
                    "skipped_combinations": skipped_count,
                    "feasible_combinations": [list(item) for item in feasible_hits],
                    "unknown_combinations": [list(item) for item in unknown_hits],
                    "hard_rules": list(hard_rules),
                    "single_hits": [item[0] for item in feasible_hits if len(item) == 1],
                    "pair_hits": [list(item) for item in feasible_hits if len(item) == 2],
                }
                _progress_event(
                    "analysis_stopped",
                    status="STOPPED",
                    tested=tested_count,
                    skipped=skipped_count,
                )
                return StepResult(
                    step_id=TestStepId.INFEASIBILITY_ANALYSIS,
                    status=StepStatus.STOPPED,
                    summary="Infeasibility Analysis durduruldu (kismi sonuc).",
                    messages=messages,
                    is_final=True,
                    data=data,
                )

            combo_set: Set[str] = set(combo)
            if any(hit_set.issubset(combo_set) for hit_set in feasible_hit_sets):
                skipped_count += 1
                stage_skipped += 1
                _progress_event(
                    "combo_skipped",
                    stage=group_size,
                    index=combo_index,
                    combo=list(combo),
                    reason="superset_of_feasible_hit",
                )
                continue

            combo_label = " + ".join(combo)
            _progress(
                f"Asama {group_size} ({combo_index}/{combo_total}): {combo_label} kapatilarak deneniyor."
            )
            _progress_event(
                "combo_try",
                stage=group_size,
                index=combo_index,
                total=combo_total,
                combo=list(combo),
            )
            candidate_request = _with_disabled_rules(hard_only_request, combo)
            candidate_status, _candidate_solution = _solve_request_status(
                candidate_request,
                time_limit_s=probe_limit_s,
                stop_event=stop_flag,
                explain_infeasibility=False,
            )
            if candidate_status == "STOPPED" or stop_flag.is_set():
                data = {
                    "mode": depth,
                    "status": baseline_status,
                    "workers": workers,
                    "tested_combinations": tested_count,
                    "skipped_combinations": skipped_count,
                    "feasible_combinations": [list(item) for item in feasible_hits],
                    "unknown_combinations": [list(item) for item in unknown_hits],
                    "hard_rules": list(hard_rules),
                    "single_hits": [item[0] for item in feasible_hits if len(item) == 1],
                    "pair_hits": [list(item) for item in feasible_hits if len(item) == 2],
                }
                _progress_event(
                    "analysis_stopped",
                    status="STOPPED",
                    tested=tested_count,
                    skipped=skipped_count,
                )
                return StepResult(
                    step_id=TestStepId.INFEASIBILITY_ANALYSIS,
                    status=StepStatus.STOPPED,
                    summary="Infeasibility Analysis durduruldu (kismi sonuc).",
                    messages=messages,
                    is_final=True,
                    data=data,
                )

            tested_count += 1
            stage_tested += 1
            if candidate_status == "FEASIBLE":
                feasible_hits.append(tuple(combo))
                feasible_hit_sets.append(set(combo))
                _progress(f"Cozum bulundu: {combo_label} kapatildiginda model feasible.")
                _progress_event(
                    "combo_result",
                    stage=group_size,
                    index=combo_index,
                    combo=list(combo),
                    status="FEASIBLE",
                )
            elif candidate_status in {"UNKNOWN", "MODEL_INVALID", "ERROR"}:
                unknown_hits.append(tuple(combo))
                _progress(
                    f"Belirsiz sonuc: {combo_label} kombinasyonunda {candidate_status} (60sn)."
                )
                _progress_event(
                    "combo_result",
                    stage=group_size,
                    index=combo_index,
                    combo=list(combo),
                    status=str(candidate_status),
                )
            else:
                _progress_event(
                    "combo_result",
                    stage=group_size,
                    index=combo_index,
                    combo=list(combo),
                    status="INFEASIBLE",
                )
        _progress(
            f"Asama {group_size} tamamlandi: denenen={stage_tested}, atlanan_superset={stage_skipped}."
        )
        _progress_event(
            "stage_done",
            stage=group_size,
            tested=stage_tested,
            skipped=stage_skipped,
        )

    if feasible_hits:
        for combo in feasible_hits:
            combo_label = " + ".join(combo)
            if len(combo) == 1:
                messages.append(f"{combo_label} kurali kapatildiginda imkansizlik giderildi.")
            else:
                messages.append(
                    f"{combo_label} kurallari birlikte kapatildiginda imkansizlik giderildi."
                )
    else:
        messages.append("Tarama sonunda imkansizligi gideren bir HARD-kural kombinasyonu bulunamadi.")

    if unknown_hits:
        for combo in unknown_hits:
            combo_label = " + ".join(combo)
            messages.append(
                f"{combo_label} kombinasyonunda 60sn icinde karar verilemedi (UNKNOWN)."
            )
    if skipped_count > 0:
        messages.append(
            f"Daha once cozum acan kombinasyonlarin supersetleri tekrar denenmedi (atlanan: {skipped_count})."
        )

    summary = (
        "Infeasibility Analysis tamamlandi: "
        f"{len(feasible_hits)} cozum acan kombinasyon, {len(unknown_hits)} UNKNOWN, {skipped_count} atlanan superset."
    )
    _progress_event(
        "analysis_done",
        status="COMPLETED",
        tested=tested_count,
        skipped=skipped_count,
        feasible=len(feasible_hits),
        unknown=len(unknown_hits),
    )
    return StepResult(
        step_id=TestStepId.INFEASIBILITY_ANALYSIS,
        status=StepStatus.WARNING,
        summary=summary,
        messages=messages,
        is_final=True,
        data={
            "mode": depth,
            "status": baseline_status,
            "workers": workers,
            "tested_combinations": tested_count,
            "skipped_combinations": skipped_count,
            "feasible_combinations": [list(item) for item in feasible_hits],
            "unknown_combinations": [list(item) for item in unknown_hits],
            "hard_rules": list(hard_rules),
            "single_hits": [item[0] for item in feasible_hits if len(item) == 1],
            "pair_hits": [list(item) for item in feasible_hits if len(item) == 2],
            "soft_ignored": True,
            "probe_time_limit_s": probe_limit_s,
            "baseline_disabled_rules": list(_disabled_rule_names(hard_only_request)),
        },
    )


def compute_weight_recommendations(
    *,
    rule_report: Dict[str, Any],
    active_soft_rules: Sequence[Dict[str, Any]],
    max_weight: int = ABSOLUTE_RULE_WEIGHT_MAX,
) -> List[TestRecommendation]:
    if not isinstance(rule_report, dict):
        return []
    if not active_soft_rules:
        return []

    report_exact, report_normalized = _rule_report_lookup(rule_report)
    effective_max_weight = int(normalize_rule_weight_max(max_weight))
    ordered_names: List[str] = []
    soft_penalties: Dict[str, int] = {}
    soft_weights: Dict[str, int] = {}

    for rule in active_soft_rules:
        name = str(rule.get("name", "")).strip()
        if not name or name in soft_weights:
            continue
        ordered_names.append(name)
        try:
            current_weight = int(rule.get("weight", 1) or 1)
        except Exception:
            current_weight = 1
        soft_weights[name] = max(1, min(int(effective_max_weight), current_weight))
        entry, _matched_key = _resolve_rule_report_entry(
            rule_report,
            name,
            exact_index=report_exact,
            normalized_index=report_normalized,
        )
        penalty = 0
        if isinstance(entry, dict):
            try:
                penalty = int(entry.get("penalty", 0) or 0)
            except Exception:
                penalty = 0
        elif entry is not None:
            try:
                penalty = int(entry or 0)
            except Exception:
                penalty = 0
        soft_penalties[name] = max(0, int(penalty))

    if not ordered_names:
        return []

    positive_penalties = [value for value in soft_penalties.values() if int(value) > 0]
    suggested_by_name: Dict[str, int] = {}
    max_penalty = int(max(positive_penalties)) if positive_penalties else 0
    used_compression = False

    if not positive_penalties:
        for name in ordered_names:
            suggested_by_name[name] = 1
    else:
        min_positive = int(min(positive_penalties))
        lcm_limit = int(effective_max_weight) * int(min_positive)
        lcm_value = 1
        lcm_exceeded_limit = False
        for penalty_value in positive_penalties:
            penalty_int = int(max(1, int(penalty_value)))
            lcm_value = (lcm_value // max(1, math.gcd(lcm_value, penalty_int))) * penalty_int
            if lcm_value > lcm_limit:
                lcm_exceeded_limit = True
                break

        raw_weights: Dict[str, float] = {}
        if lcm_exceeded_limit:
            used_compression = True
            for name in ordered_names:
                penalty_value = int(soft_penalties.get(name, 0))
                if penalty_value <= 0:
                    # Zero-penalty rules receive protective high priority in inverse-ratio mode.
                    raw_weights[name] = float(effective_max_weight)
                else:
                    raw_weights[name] = (
                        float(effective_max_weight) * float(min_positive) / float(max(1, penalty_value))
                    )
        else:
            highest_positive_raw = max(1, int(lcm_value // max(1, min_positive)))
            for name in ordered_names:
                penalty_value = int(soft_penalties.get(name, 0))
                if penalty_value <= 0:
                    raw_weights[name] = float(highest_positive_raw * 2)
                else:
                    raw_weights[name] = float(int(lcm_value // max(1, penalty_value)))

        raw_max = max((float(value) for value in raw_weights.values()), default=1.0)
        scale = 1.0
        if raw_max > float(effective_max_weight):
            used_compression = True
            scale = float(effective_max_weight) / float(max(1.0, raw_max))

        for name in ordered_names:
            suggested_by_name[name] = max(
                1,
                min(
                    int(effective_max_weight),
                    int(round(float(raw_weights.get(name, 1.0)) * scale)),
                ),
            )

    for name in ordered_names:
        suggested_by_name[name] = max(
            1,
            min(int(effective_max_weight), int(suggested_by_name.get(name, 1))),
        )

    # Normalize to the smallest integer ratio (e.g. 1000,4,4 -> 250,1,1).
    final_values = [int(suggested_by_name.get(name, 1)) for name in ordered_names]
    if final_values:
        gcd_value = 0
        for value in final_values:
            gcd_value = int(math.gcd(int(gcd_value), int(value)))
        if gcd_value > 1:
            for name in ordered_names:
                suggested_by_name[name] = max(
                    1,
                    int(int(suggested_by_name.get(name, 1)) // int(gcd_value)),
                )

    total_penalty = int(sum(int(value) for value in soft_penalties.values()))
    recommendations: List[TestRecommendation] = []
    for name in ordered_names:
        current_weight = int(soft_weights.get(name, 1))
        suggested_weight = int(suggested_by_name.get(name, 1))
        penalty_value = int(soft_penalties.get(name, 0))
        share = (
            (float(penalty_value) / float(total_penalty))
            if total_penalty > 0
            else 0.0
        )
        if positive_penalties:
            if penalty_value <= 0:
                reason = (
                    f"Esit agirlik testinde {name} cezasi 0 gorundu. "
                    f"Toplu ters-oran agirlik setinde {name} icin korumali yuksek oncelik onerildi."
                )
            else:
                if used_compression:
                    reason = (
                        f"Esit agirlik test cezasi {penalty_value} (pay %{share * 100.0:.1f}); "
                        f"max ceza {max_penalty}. EKOK tabanli ters-oran seti Rule Weight Max={effective_max_weight} ile "
                        "sikistirilarak tam sayiya yuvarlandi."
                    )
                else:
                    reason = (
                        f"Esit agirlik test cezasi {penalty_value} (pay %{share * 100.0:.1f}); "
                        f"max ceza {max_penalty}. EKOK tabanli ters-oran agirlik seti hesaplandi."
                    )
        else:
            reason = (
                "Esit agirlik testinde tum soft ceza puanlari 0 goruldu; "
                "tum soft agirliklar 1 olarak onerildi."
            )
        relative_delta = abs(float(suggested_weight - current_weight) / float(max(1, current_weight)))
        impact = "Yuksek" if relative_delta >= 0.50 else "Orta"
        recommendations.append(
            TestRecommendation(
                rule_name=name,
                current_weight=int(current_weight),
                suggested_weight=int(suggested_weight),
                reason=reason,
                confidence="Yuksek",
                impact=impact,
            )
        )

    return recommendations


def run_weight_advisor(
    request: Dict[str, Any],
    *,
    rule_report: Optional[Dict[str, Any]],
    max_weight: int = ABSOLUTE_RULE_WEIGHT_MAX,
) -> StepResult:
    active_soft_rules = _active_soft_rules(request)
    if not active_soft_rules:
        return StepResult(
            step_id=TestStepId.WEIGHT_ADVISOR,
            status=StepStatus.WARNING,
            summary="Aktif SOFT kural bulunamadi.",
            messages=["Agirlik onerisi uretilmesi icin en az bir aktif SOFT kural gereklidir."],
            is_final=True,
        )

    uniform_weight = 100
    uniform_request = _with_uniform_soft_weights(request, uniform_weight=uniform_weight)
    resolved_report: Optional[Dict[str, Any]] = None
    report_source = "uniform_equal_weight_test"
    try:
        problem = _build_problem_for_streaming(uniform_request)
        solve_cfg = uniform_request.get("solve") if isinstance(uniform_request.get("solve"), dict) else {}
        requested_limit = 0.0
        if isinstance(solve_cfg, dict):
            try:
                requested_limit = float(solve_cfg.get("time_limit_s") or 0.0)
            except Exception:
                requested_limit = 0.0
        base_limit = requested_limit if requested_limit > 0.0 else 20.0
        base_limit = max(8.0, min(45.0, base_limit))
        budgets: List[float] = [base_limit]
        if base_limit < 30.0:
            budgets.append(30.0)
        for budget in budgets:
            solution = problem.solve(
                time_limit_s=float(budget),
                explain_infeasibility=False,
                validate_inputs=True,
            )
            status_name = str(solution.status).upper()
            if status_name in {"FEASIBLE", "OPTIMAL"}:
                resolved_report = dict(solution.rule_report or {})
                break
            if status_name in {"INFEASIBLE", "MODEL_INVALID"}:
                break
    except Exception:
        resolved_report = None

    if resolved_report is None and isinstance(rule_report, dict):
        resolved_report = dict(rule_report)
        report_source = "probe_fallback"

    if not resolved_report:
        return StepResult(
            step_id=TestStepId.WEIGHT_ADVISOR,
            status=StepStatus.WARNING,
            summary="Agirlik analizi icin ceza dagilimi bulunamadi.",
            messages=[
                "Esit agirlik test solve'i ile ceza dagilimi uretilmedi.",
                "Once Feasibility Probe adiminda en az bir cozum bulun veya mevcut kural setiyle cozum uretilebilir oldugunu dogrulayin.",
            ],
            is_final=True,
        )

    recommendations = compute_weight_recommendations(
        rule_report=resolved_report,
        active_soft_rules=active_soft_rules,
        max_weight=int(normalize_rule_weight_max(max_weight)),
    )
    report_exact, report_normalized = _rule_report_lookup(resolved_report)
    analyzed_rows: List[Tuple[str, int, int]] = []
    for rule in active_soft_rules:
        name = str(rule.get("name", "")).strip()
        if not name:
            continue
        try:
            weight = int(rule.get("weight", 0) or 0)
        except Exception:
            weight = 0
        entry, _matched_key = _resolve_rule_report_entry(
            resolved_report,
            name,
            exact_index=report_exact,
            normalized_index=report_normalized,
        )
        penalty = 0
        if isinstance(entry, dict):
            try:
                penalty = int(entry.get("penalty", 0) or 0)
            except Exception:
                penalty = 0
        elif entry is not None:
            try:
                penalty = int(entry or 0)
            except Exception:
                penalty = 0
        analyzed_rows.append((name, weight, max(0, int(penalty))))
    analyzed_rows.sort(key=lambda item: item[2], reverse=True)
    analysis_line = ", ".join(
        f"{name}(w={weight}, p={penalty})"
        for name, weight, penalty in analyzed_rows[:8]
    )
    source_line = (
        (
            f"Soft Advisor modu: esit soft agirlik testi (N={uniform_weight}) ile toplu tavsiye uretildi."
        )
        if report_source == "uniform_equal_weight_test"
        else (
            "Soft Advisor modu: esit agirlik testi basarisiz; mevcut probe ceza dagilimi ile toplu tavsiye uretildi."
        )
    )
    if not recommendations:
        return StepResult(
            step_id=TestStepId.WEIGHT_ADVISOR,
            status=StepStatus.SUCCESS,
            summary="Agirliklar dengeli gorunuyor.",
            messages=[
                source_line,
                "Belirgin dominant veya asiri dusuk payli bir SOFT kural tespit edilmedi.",
                (
                    f"Analiz edilen soft kurallar: {analysis_line}"
                    if analysis_line
                    else "Analiz edilen aktif soft kural bulunamadi."
                ),
            ],
            is_final=True,
            data={"recommendations": []},
        )

    messages = [
        source_line,
        (
            f"Analiz edilen soft kurallar: {analysis_line}"
            if analysis_line
            else "Analiz edilen aktif soft kural bulunamadi."
        )
    ]
    messages.extend(
        [
            (
                f"{rec.rule_name}: {rec.reason} "
                f"Oneri agirlik: {rec.current_weight} -> {rec.suggested_weight} ({rec.confidence})"
            )
            for rec in recommendations
        ]
    )
    return StepResult(
        step_id=TestStepId.WEIGHT_ADVISOR,
        status=StepStatus.SUCCESS,
        summary=f"{len(recommendations)} agirlik onerisi uretildi.",
        messages=messages,
        is_final=True,
        data={"recommendations": [item.to_dict() for item in recommendations]},
    )


class TestPipelineController(QObject):
    __test__ = False

    step_result = Signal(object)
    log_message = Signal(str)
    analysis_progress = Signal(object)
    first_solution_time_changed = Signal(object)
    recommendations_changed = Signal(object)
    run_all_finished = Signal()
    running_changed = Signal(bool)
    _advance_run_all_requested = Signal()
    _running_state_refresh_requested = Signal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._request: Dict[str, Any] = {}
        self._advisor_max_weight: int = int(ABSOLUTE_RULE_WEIGHT_MAX)
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker_process: Optional[QProcess] = None
        self._current_job_id: Optional[str] = None
        self._pending_worker_output: str = ""
        self._feasibility_probe_ready_for_pipeline: bool = False
        self._feasibility_probe_user_stop_requested: bool = False
        self._feasibility_probe_auto_stop_reason: Optional[str] = None
        self._feasibility_probe_stop_sent: bool = False
        self._latest_rule_report: Optional[Dict[str, Any]] = None
        self._latest_soft_penalty_total: Optional[int] = None
        self._latest_solution_payload: Optional[Dict[str, Any]] = None
        self._penalty_history_sum: Dict[str, int] = {}
        self._penalty_history_samples: int = 0
        self._first_solution_seconds: Optional[float] = None
        self._run_all_queue: List[TestStepId] = []
        self._run_all_active: bool = False
        self._run_all_depth: str = "FAST"
        self._run_all_waiting_step: Optional[TestStepId] = None
        self._step_thread: Optional[threading.Thread] = None
        self._non_stream_step_running: bool = False
        self._advance_run_all_requested.connect(self._start_next_run_all_step)
        self._running_state_refresh_requested.connect(self._emit_running_state)

    def set_request(self, request: Dict[str, Any]) -> None:
        with self._lock:
            self._request = _clone_request(request if isinstance(request, dict) else {})
            self._latest_rule_report = None
            self._latest_soft_penalty_total = None
            self._latest_solution_payload = None
            self._penalty_history_sum = {}
            self._penalty_history_samples = 0
            self._first_solution_seconds = None
            self._feasibility_probe_ready_for_pipeline = False
            self._feasibility_probe_user_stop_requested = False
            self._feasibility_probe_auto_stop_reason = None
            self._feasibility_probe_stop_sent = False

    def set_rule_weight_max(self, maximum: int) -> None:
        with self._lock:
            self._advisor_max_weight = int(normalize_rule_weight_max(maximum))

    def is_busy(self) -> bool:
        with self._lock:
            job_active = bool(self._current_job_id)
            return bool(self._non_stream_step_running or job_active)

    def _emit_running_state(self) -> None:
        self.running_changed.emit(self.is_busy())

    def _advisor_rule_report_snapshot(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            samples = int(self._penalty_history_samples)
            sums = dict(self._penalty_history_sum)
            latest = dict(self._latest_rule_report) if isinstance(self._latest_rule_report, dict) else None
        if samples > 0 and sums:
            aggregated: Dict[str, Any] = {}
            for rule_name, penalty_sum in sums.items():
                try:
                    avg_penalty = int(round(float(penalty_sum) / float(samples)))
                except Exception:
                    avg_penalty = int(max(0, penalty_sum))
                aggregated[str(rule_name)] = {"penalty": max(0, avg_penalty)}
            return aggregated
        return latest

    def start_step(self, step_id: TestStepId, *, depth_mode: str) -> None:
        with self._lock:
            request = _clone_request(self._request)
            advisor_max_weight = int(self._advisor_max_weight)
            busy_now = bool(self._non_stream_step_running or self._current_job_id)
        if not request:
            result = StepResult(
                step_id=step_id,
                status=StepStatus.ERROR,
                summary="Test istegi hazir degil.",
                messages=["Panel/rule ayarlari okunamadi."],
                is_final=True,
            )
            self.step_result.emit(result)
            return
        if busy_now:
            self.log_message.emit("Calisan bir test adimi varken yenisi baslatilamaz.")
            return

        self._stop_event.clear()
        if step_id == TestStepId.FEASIBILITY_PROBE:
            self._start_feasibility_probe(request=request)
            return

        running_result = StepResult(
            step_id=step_id,
            status=StepStatus.RUNNING,
            summary="Calisiyor...",
            messages=[],
            is_final=False,
        )
        self.step_result.emit(running_result)
        self.running_changed.emit(True)

        with self._lock:
            self._non_stream_step_running = True
        self._step_thread = threading.Thread(
            target=self._run_non_stream_step_thread,
            kwargs={
                "step_id": step_id,
                "depth_mode": str(depth_mode),
                "request": request,
                "advisor_max_weight": int(advisor_max_weight),
            },
            daemon=True,
        )
        self._step_thread.start()

    def start_run_all(self, *, depth_mode: str) -> None:
        with self._lock:
            if self._run_all_active:
                self.log_message.emit("Run All zaten aktif.")
                return
            if self._non_stream_step_running or self._current_job_id:
                self.log_message.emit(
                    "Calisan bir adim varken Run All baslatilamaz. Once mevcut islemi tamamlayin."
                )
                return
            self._run_all_active = True
            self._run_all_depth = str(depth_mode or "FAST")
            self._run_all_queue = [
                TestStepId.STATIC_CONSISTENCY,
                TestStepId.FEASIBILITY_PROBE,
            ]
            self._run_all_waiting_step = None
        self.log_message.emit(
            "Run All baslatildi. Feasibility Probe tamamlaninca akista otomatik dallanma yapilacak."
        )
        self._start_next_run_all_step()

    def stop(self, *, cancel_run_all: bool = False) -> None:
        self._stop_event.set()
        emit_run_all_finished = False
        with self._lock:
            if cancel_run_all:
                emit_run_all_finished = bool(self._run_all_active)
                self._run_all_active = False
                self._run_all_queue = []
                self._run_all_waiting_step = None
        self._request_probe_stop(
            reason="Kullanici STOP istedi. Feasibility Probe sonlandiriliyor.",
            user_requested=True,
        )
        self.running_changed.emit(self.is_busy())
        if emit_run_all_finished:
            self.run_all_finished.emit()

    def shutdown(self) -> None:
        self.stop(cancel_run_all=True)
        process = self._worker_process
        if process is not None:
            try:
                process.closeWriteChannel()
            except Exception:
                pass
            try:
                process.terminate()
                if not process.waitForFinished(500):
                    process.kill()
            except Exception:
                pass
        self._worker_process = None
        self._current_job_id = None

    def _request_probe_stop(self, *, reason: str, user_requested: bool) -> None:
        with self._lock:
            process = self._worker_process
            job_id = self._current_job_id
            if process is None or not job_id:
                if user_requested:
                    self._feasibility_probe_user_stop_requested = True
                elif self._feasibility_probe_auto_stop_reason is None:
                    self._feasibility_probe_auto_stop_reason = str(reason)
                return
            if process.state() != QProcess.ProcessState.Running:
                if user_requested:
                    self._feasibility_probe_user_stop_requested = True
                elif self._feasibility_probe_auto_stop_reason is None:
                    self._feasibility_probe_auto_stop_reason = str(reason)
                return
            if self._feasibility_probe_stop_sent:
                return
            self._feasibility_probe_stop_sent = True
            if user_requested:
                self._feasibility_probe_user_stop_requested = True
                self._feasibility_probe_auto_stop_reason = None
            elif self._feasibility_probe_auto_stop_reason is None:
                self._feasibility_probe_auto_stop_reason = str(reason)

        try:
            stop_message = {"type": "STOP", "job_id": job_id}
            process.write((json.dumps(stop_message) + "\n").encode("utf-8"))
            if user_requested:
                self.log_message.emit("Feasibility Probe icin STOP gonderildi.")
            else:
                self.log_message.emit(str(reason))
        except Exception as exc:
            self.log_message.emit(f"STOP gonderilemedi: {exc}")

    def _start_next_run_all_step(self) -> None:
        with self._lock:
            if not self._run_all_active:
                return
            if not self._run_all_queue:
                self._run_all_active = False
                waiting = self._current_job_id is not None
                if waiting:
                    self.log_message.emit(
                        "Run All kuyrugu bitti, ancak aktif bir probe hala calisiyor."
                    )
                self.run_all_finished.emit()
                return
            step = self._run_all_queue.pop(0)
            self._run_all_waiting_step = step
            depth = self._run_all_depth
        self.start_step(step, depth_mode=depth)

    def _plan_run_all_after_feasibility_probe(self) -> None:
        chosen_step: Optional[TestStepId] = None
        with self._lock:
            if not self._run_all_active:
                return
            if self._run_all_waiting_step != TestStepId.FEASIBILITY_PROBE:
                return
            if self._first_solution_seconds is not None:
                chosen_step = TestStepId.WEIGHT_ADVISOR
            else:
                chosen_step = TestStepId.INFEASIBILITY_ANALYSIS
            self._run_all_queue = [chosen_step]
        if chosen_step == TestStepId.WEIGHT_ADVISOR:
            self.log_message.emit(
                "Run All dallanmasi: ilk cozum bulundu, Soft Weight Advisor adimina geciliyor."
            )
        elif chosen_step == TestStepId.INFEASIBILITY_ANALYSIS:
            self.log_message.emit(
                "Run All dallanmasi: cozum bulunamadi, Infeasibility Analysis adimina geciliyor."
            )

    def _notify_pipeline_step_ready(self, step_id: TestStepId) -> None:
        with self._lock:
            if not self._run_all_active:
                return
            if self._run_all_waiting_step != step_id:
                return
            self._run_all_waiting_step = None
        # Marshal continuation back to controller's Qt thread.
        self._advance_run_all_requested.emit()

    def _run_non_stream_step_thread(
        self,
        *,
        step_id: TestStepId,
        depth_mode: str,
        request: Dict[str, Any],
        advisor_max_weight: int,
    ) -> None:
        result: Optional[StepResult] = None
        try:
            if self._stop_event.is_set():
                result = StepResult(
                    step_id=step_id,
                    status=StepStatus.STOPPED,
                    summary="Kullanici tarafindan durduruldu.",
                    messages=[],
                    is_final=True,
                )
            elif step_id == TestStepId.STATIC_CONSISTENCY:
                result = run_static_consistency_check(request)
            elif step_id == TestStepId.INFEASIBILITY_ANALYSIS:
                result = run_infeasibility_analysis(
                    request,
                    depth_mode=str(depth_mode),
                    stop_event=self._stop_event,
                    progress_cb=self.log_message.emit,
                    progress_event_cb=self.analysis_progress.emit,
                )
            elif step_id == TestStepId.WEIGHT_ADVISOR:
                result = run_weight_advisor(
                    request,
                    rule_report=self._advisor_rule_report_snapshot(),
                    max_weight=int(advisor_max_weight),
                )
            else:
                result = StepResult(
                    step_id=step_id,
                    status=StepStatus.ERROR,
                    summary="Bilinmeyen test adimi.",
                    messages=[f"Adim taninmiyor: {step_id.value}"],
                    is_final=True,
                )
        except Exception as exc:
            result = StepResult(
                step_id=step_id,
                status=StepStatus.ERROR,
                summary="Test adimi beklenmeyen bir hatayla sonlandi.",
                messages=[str(exc)],
                is_final=True,
            )
        finally:
            if result is not None:
                self.step_result.emit(result)
                if result.data and step_id == TestStepId.WEIGHT_ADVISOR:
                    recommendations = result.data.get("recommendations", [])
                    self.recommendations_changed.emit(recommendations)
                self._notify_pipeline_step_ready(step_id)
            else:
                self.log_message.emit("Test adimi sonucu uretilmeden sonlandi.")
            with self._lock:
                self._non_stream_step_running = False
                self._step_thread = None
            self._running_state_refresh_requested.emit()

    @staticmethod
    def _worker_launch_command() -> tuple[str, List[str]]:
        import sys

        if bool(getattr(sys, "frozen", False)):
            return str(sys.executable), ["--sst-worker"]
        return str(sys.executable), ["-m", "sst.worker_main"]

    def _ensure_worker_running(self) -> bool:
        if self._worker_process is not None and self._worker_process.state() == QProcess.ProcessState.Running:
            return True
        self._worker_process = QProcess(self)
        self._worker_process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._worker_process.readyReadStandardOutput.connect(self._on_worker_stdout)
        self._worker_process.readyReadStandardError.connect(self._on_worker_stderr)
        self._worker_process.finished.connect(self._on_worker_finished)
        program, args = self._worker_launch_command()
        self._worker_process.start(program, args)
        if not self._worker_process.waitForStarted(5000):
            self._worker_process = None
            return False
        return True

    def _start_feasibility_probe(self, *, request: Dict[str, Any]) -> None:
        if not self._ensure_worker_running():
            result = StepResult(
                step_id=TestStepId.FEASIBILITY_PROBE,
                status=StepStatus.ERROR,
                summary="Test worker baslatilamadi.",
                messages=["Feasibility Probe icin ayri worker process acilamadi."],
                is_final=True,
            )
            self.step_result.emit(result)
            self._running_state_refresh_requested.emit()
            self._plan_run_all_after_feasibility_probe()
            self._notify_pipeline_step_ready(TestStepId.FEASIBILITY_PROBE)
            return

        job_id = str(uuid.uuid4())[:8]
        solve_cfg = dict(request.get("solve") or {})
        # Test Lab probe uses multi-core LIVE streaming for faster/steadier first-solution discovery.
        workers = max(1, int(os.cpu_count() or 1))
        solve_cfg["mode"] = "live"
        solve_cfg["deterministic"] = False
        solve_cfg["num_search_workers"] = workers
        solve_cfg.setdefault("top_n", 20)
        request["solve"] = solve_cfg
        artifacts_cfg = dict(request.get("artifacts") or {})
        artifacts_cfg["render"] = False
        artifacts_cfg["include_json"] = False
        artifacts_cfg["include_all_solutions"] = False
        request["artifacts"] = artifacts_cfg

        with self._lock:
            self._current_job_id = job_id
            self._pending_worker_output = ""
            self._first_solution_seconds = None
            self._penalty_history_sum = {}
            self._penalty_history_samples = 0
            self._feasibility_probe_ready_for_pipeline = False
            self._feasibility_probe_user_stop_requested = False
            self._feasibility_probe_auto_stop_reason = None
            self._feasibility_probe_stop_sent = False

        message = {"type": "JOB", "job_id": job_id, "payload": request}
        self._worker_process.write((json.dumps(message) + "\n").encode("utf-8"))
        self.log_message.emit(
            f"Feasibility Probe baslatildi (LIVE stream, workers={workers})."
        )
        self.step_result.emit(
            StepResult(
                step_id=TestStepId.FEASIBILITY_PROBE,
                status=StepStatus.RUNNING,
                summary="Feasibility Probe calisiyor...",
                messages=[
                    "Ilk cozum bulundugunda veya solver IDLE oldugunda adim otomatik sonlandirilir."
                ],
                is_final=False,
            )
        )
        self._running_state_refresh_requested.emit()

    def _on_worker_stdout(self) -> None:
        if self._worker_process is None:
            return
        chunk = self._worker_process.readAllStandardOutput().data().decode("utf-8")
        self._pending_worker_output += chunk
        while "\n" in self._pending_worker_output:
            line, self._pending_worker_output = self._pending_worker_output.split("\n", 1)
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except Exception:
                self.log_message.emit(f"Gecersiz worker JSON: {line}")
                continue
            self._handle_worker_message(message)

    def _on_worker_stderr(self) -> None:
        if self._worker_process is None:
            return
        data = self._worker_process.readAllStandardError().data().decode("utf-8").strip()
        if data:
            self.log_message.emit(f"Worker: {data}")

    def _on_worker_finished(self, _exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        with self._lock:
            had_active_job = bool(self._current_job_id)
            self._current_job_id = None
            self._feasibility_probe_stop_sent = False
            run_all_active = bool(self._run_all_active)
            waiting_step = self._run_all_waiting_step
        if had_active_job:
            self.step_result.emit(
                StepResult(
                    step_id=TestStepId.FEASIBILITY_PROBE,
                    status=StepStatus.ERROR,
                    summary="Test worker beklenmedik sekilde sonlandi.",
                    messages=["Feasibility Probe tamamlanmadan worker prosesi kapandi."],
                    is_final=True,
                )
            )
        if had_active_job and run_all_active and waiting_step == TestStepId.FEASIBILITY_PROBE:
            self._plan_run_all_after_feasibility_probe()
            self._notify_pipeline_step_ready(TestStepId.FEASIBILITY_PROBE)
        self._running_state_refresh_requested.emit()

    def _handle_worker_message(self, message: Dict[str, Any]) -> None:
        msg_type = str(message.get("type", ""))
        job_id = str(message.get("job_id", ""))
        with self._lock:
            current_job_id = self._current_job_id
        if not current_job_id or job_id != current_job_id:
            return

        if msg_type == "ACK":
            return
        if msg_type == "SOLUTION":
            payload = message.get("payload")
            if not isinstance(payload, dict):
                payload = {}
            rule_report = payload.get("rule_report")
            if isinstance(rule_report, dict):
                self._latest_rule_report = dict(rule_report)
                try:
                    self._latest_soft_penalty_total = int(
                        sum(
                            int((entry or {}).get("penalty", 0) or 0)
                            for entry in rule_report.values()
                            if isinstance(entry, dict)
                        )
                    )
                except Exception:
                    self._latest_soft_penalty_total = None
                with self._lock:
                    self._penalty_history_samples += 1
                    for rule_name, entry in rule_report.items():
                        penalty_value = 0
                        if isinstance(entry, dict):
                            try:
                                penalty_value = int(entry.get("penalty", 0) or 0)
                            except Exception:
                                penalty_value = 0
                        elif entry is not None:
                            try:
                                penalty_value = int(entry or 0)
                            except Exception:
                                penalty_value = 0
                        key = str(rule_name)
                        self._penalty_history_sum[key] = (
                            int(self._penalty_history_sum.get(key, 0)) + max(0, int(penalty_value))
                        )
            self._latest_solution_payload = dict(payload)
            found_elapsed_ms = payload.get("found_elapsed_ms")
            first_solution = None
            if found_elapsed_ms is not None:
                try:
                    first_solution = int(found_elapsed_ms) / 1000.0
                except Exception:
                    first_solution = None
            if first_solution is not None and self._first_solution_seconds is None:
                self._first_solution_seconds = float(first_solution)
                self.first_solution_time_changed.emit(self._first_solution_seconds)
                self.log_message.emit(
                    f"Ilk cozum {self._first_solution_seconds:.3f}s icinde bulundu."
                )
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.SUCCESS,
                        summary=f"Ilk cozum {self._first_solution_seconds:.3f}s icinde bulundu.",
                        messages=[
                            "Arama kullanici durdurana kadar devam ediyor."
                        ],
                        is_final=False,
                    )
                )
                self._request_probe_stop(
                    reason="Ilk cozum bulundu. Feasibility Probe otomatik sonlandiriliyor.",
                    user_requested=False,
                )
            return

        if msg_type == "IDLE":
            if self._first_solution_seconds is None:
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.WARNING,
                        summary="Cozum bulunamadi; model imkansiz olabilir.",
                        messages=[
                            "Solver IDLE durumuna gecti ve ilk feasible cozum uretemedi."
                        ],
                        is_final=False,
                    )
                )
            else:
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.WARNING,
                        summary="Solver IDLE: Stop/Devam karari kullanicida.",
                        messages=[],
                        is_final=False,
                    )
                )
            self._request_probe_stop(
                reason="Solver IDLE durumuna gecti. Feasibility Probe otomatik sonlandiriliyor.",
                user_requested=False,
            )
            return

        if msg_type == "DONE":
            with self._lock:
                self._current_job_id = None
                user_stop_requested = self._feasibility_probe_user_stop_requested
                auto_stop_reason = self._feasibility_probe_auto_stop_reason
                self._feasibility_probe_user_stop_requested = False
                self._feasibility_probe_auto_stop_reason = None
                self._feasibility_probe_stop_sent = False
            if user_stop_requested:
                stopped_messages: List[str] = []
                if self._first_solution_seconds is None:
                    stopped_messages.append(
                        "Kullanici erken durdurdugu icin imkansizlik kesin kanitlanamadi."
                    )
                else:
                    stopped_messages.append(
                        f"Ilk cozum {self._first_solution_seconds:.3f}s icinde bulundu."
                    )
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.STOPPED,
                        summary="Feasibility Probe kullanici tarafindan durduruldu.",
                        messages=stopped_messages,
                        is_final=True,
                    )
                )
            elif self._first_solution_seconds is not None:
                done_messages: List[str] = []
                if auto_stop_reason:
                    done_messages.append(str(auto_stop_reason))
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.SUCCESS,
                        summary=(
                            f"Feasibility Probe tamamlandi. "
                            f"Ilk cozum {self._first_solution_seconds:.3f}s icinde bulundu."
                        ),
                        messages=done_messages,
                        is_final=True,
                    )
                )
            elif auto_stop_reason:
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.WARNING,
                        summary="Cozum bulunamadi; Feasibility Probe otomatik sonlandirildi.",
                        messages=[str(auto_stop_reason)],
                        is_final=True,
                    )
                )
            elif self._first_solution_seconds is None:
                self.step_result.emit(
                    StepResult(
                        step_id=TestStepId.FEASIBILITY_PROBE,
                        status=StepStatus.WARNING,
                        summary="Cozum bulunamadan tamamlandi.",
                        messages=[
                            "Kisa surede cozum uretilmedi. Imkansizlik analizi adimini calistirin."
                        ],
                        is_final=True,
                    )
                )
            self._plan_run_all_after_feasibility_probe()
            if not self._feasibility_probe_ready_for_pipeline:
                self._feasibility_probe_ready_for_pipeline = True
                self._notify_pipeline_step_ready(TestStepId.FEASIBILITY_PROBE)
            self._running_state_refresh_requested.emit()
            return

        if msg_type == "ERROR":
            with self._lock:
                self._current_job_id = None
                self._feasibility_probe_stop_sent = False
            self.step_result.emit(
                StepResult(
                    step_id=TestStepId.FEASIBILITY_PROBE,
                    status=StepStatus.ERROR,
                    summary="Feasibility Probe hatasi.",
                    messages=[str(message.get("message") or "Bilinmeyen worker hatasi.")],
                    is_final=True,
                )
            )
            self._plan_run_all_after_feasibility_probe()
            if not self._feasibility_probe_ready_for_pipeline:
                self._feasibility_probe_ready_for_pipeline = True
                self._notify_pipeline_step_ready(TestStepId.FEASIBILITY_PROBE)
            self._running_state_refresh_requested.emit()


__all__ = [
    "TestPipelineController",
    "compute_weight_recommendations",
    "run_infeasibility_analysis",
    "run_static_consistency_check",
    "run_weight_advisor",
]
