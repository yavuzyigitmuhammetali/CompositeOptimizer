"""Persistent profile storage for left-side UI configuration scopes."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from PySide6.QtCore import QStandardPaths


PROFILE_STORE_VERSION = 2
PROFILE_STORE_ENV = "SST_UI_PROFILE_STORE"
PROFILE_SCOPE_RULE_SET = "rule_set"
PROFILE_SCOPE_BASIC_INPUTS = "basic_inputs"
PROFILE_SCOPES: tuple[str, ...] = (
    PROFILE_SCOPE_RULE_SET,
    PROFILE_SCOPE_BASIC_INPUTS,
)


@dataclass(frozen=True)
class UiProfile:
    name: str
    payload: Dict[str, Any]
    created_at_ms: int
    updated_at_ms: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": str(self.name),
            "payload": _deep_copy_json(self.payload),
            "created_at_ms": int(self.created_at_ms),
            "updated_at_ms": int(self.updated_at_ms),
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> Optional["UiProfile"]:
        if not isinstance(raw, dict):
            return None
        name = str(raw.get("name") or "").strip()
        payload = raw.get("payload")
        if not name or not isinstance(payload, dict):
            return None
        try:
            created = int(raw.get("created_at_ms") or 0)
        except Exception:
            created = 0
        try:
            updated = int(raw.get("updated_at_ms") or 0)
        except Exception:
            updated = 0
        now_ms = int(time.time() * 1000)
        if created <= 0:
            created = now_ms
        if updated <= 0:
            updated = created
        return cls(
            name=name,
            payload=_deep_copy_json(payload),
            created_at_ms=created,
            updated_at_ms=max(updated, created),
        )


@dataclass(frozen=True)
class ProfileScopeStore:
    profiles: Dict[str, UiProfile]
    active_profile_name: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        ordered = dict(sorted(self.profiles.items(), key=lambda item: item[0].lower()))
        return {
            "active_profile_name": self.active_profile_name,
            "profiles": {name: profile.to_dict() for name, profile in ordered.items()},
        }

    @classmethod
    def empty(cls) -> "ProfileScopeStore":
        return cls(profiles={}, active_profile_name=None)

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "ProfileScopeStore":
        if not isinstance(raw, dict):
            return cls.empty()
        raw_profiles = raw.get("profiles")
        profiles: Dict[str, UiProfile] = {}
        if isinstance(raw_profiles, dict):
            for value in raw_profiles.values():
                profile = UiProfile.from_dict(value if isinstance(value, dict) else {})
                if profile is None:
                    continue
                profiles[profile.name] = profile

        active_profile_name = raw.get("active_profile_name")
        active = (
            str(active_profile_name).strip()
            if isinstance(active_profile_name, str)
            else None
        )
        if active and active not in profiles:
            active = None
        return cls(profiles=profiles, active_profile_name=active)


@dataclass(frozen=True)
class UiProfilesStore:
    scopes: Dict[str, ProfileScopeStore]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": PROFILE_STORE_VERSION,
            "scopes": {
                scope_id: self.scope(scope_id).to_dict() for scope_id in PROFILE_SCOPES
            },
        }

    def scope(self, scope_id: str) -> ProfileScopeStore:
        return self.scopes.get(scope_id, ProfileScopeStore.empty())

    @classmethod
    def empty(cls) -> "UiProfilesStore":
        return cls(
            scopes={scope_id: ProfileScopeStore.empty() for scope_id in PROFILE_SCOPES}
        )


class UiProfilesRepository:
    """Load/save UiProfilesStore with corruption-safe atomic writes."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = path or _default_store_path()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> UiProfilesStore:
        path = self._path
        if not path.exists():
            return UiProfilesStore.empty()

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self._backup_corrupt_store()
            return UiProfilesStore.empty()

        if not isinstance(raw, dict):
            self._backup_corrupt_store()
            return UiProfilesStore.empty()

        raw_scopes = raw.get("scopes")
        if isinstance(raw_scopes, dict):
            scopes: Dict[str, ProfileScopeStore] = {}
            for scope_id in PROFILE_SCOPES:
                scope_raw = raw_scopes.get(scope_id)
                scopes[scope_id] = ProfileScopeStore.from_dict(
                    scope_raw if isinstance(scope_raw, dict) else {}
                )
            return UiProfilesStore(scopes=scopes)

        return self._migrate_legacy_store(raw)

    def save(self, store: UiProfilesStore) -> None:
        data = store.to_dict()
        path = self._path
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_suffix(path.suffix + ".tmp")
        temp_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(temp_path, path)

    def _backup_corrupt_store(self) -> None:
        path = self._path
        if not path.exists():
            return
        backup = path.with_suffix(path.suffix + f".corrupt.{int(time.time() * 1000)}")
        try:
            os.replace(path, backup)
        except Exception:
            pass

    def _migrate_legacy_store(self, raw: Dict[str, Any]) -> UiProfilesStore:
        legacy_profiles = raw.get("profiles")
        if not isinstance(legacy_profiles, dict):
            return UiProfilesStore.empty()

        rule_profiles: Dict[str, UiProfile] = {}
        basic_profiles: Dict[str, UiProfile] = {}
        for value in legacy_profiles.values():
            legacy = UiProfile.from_dict(value if isinstance(value, dict) else {})
            if legacy is None:
                continue
            payload = legacy.payload if isinstance(legacy.payload, dict) else {}
            rule_payload = {
                "rules": payload.get("rules")
                if isinstance(payload.get("rules"), list)
                else [],
                "drop_off": payload.get("drop_off")
                if isinstance(payload.get("drop_off"), dict)
                else {},
            }
            basic_payload = {
                "panels": payload.get("panels")
                if isinstance(payload.get("panels"), list)
                else [],
            }
            rule_profiles[legacy.name] = UiProfile(
                name=legacy.name,
                payload=_deep_copy_json(rule_payload),
                created_at_ms=legacy.created_at_ms,
                updated_at_ms=legacy.updated_at_ms,
            )
            basic_profiles[legacy.name] = UiProfile(
                name=legacy.name,
                payload=_deep_copy_json(basic_payload),
                created_at_ms=legacy.created_at_ms,
                updated_at_ms=legacy.updated_at_ms,
            )

        legacy_active = raw.get("active_profile_name")
        active_name = (
            str(legacy_active).strip() if isinstance(legacy_active, str) else None
        )
        active_rule = (
            active_name if active_name and active_name in rule_profiles else None
        )
        active_basic = (
            active_name if active_name and active_name in basic_profiles else None
        )
        return UiProfilesStore(
            scopes={
                PROFILE_SCOPE_RULE_SET: ProfileScopeStore(
                    profiles=rule_profiles,
                    active_profile_name=active_rule,
                ),
                PROFILE_SCOPE_BASIC_INPUTS: ProfileScopeStore(
                    profiles=basic_profiles,
                    active_profile_name=active_basic,
                ),
            }
        )


def _deep_copy_json(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False))
    except Exception:
        return {}


def _default_store_path() -> Path:
    override = os.environ.get(PROFILE_STORE_ENV, "").strip()
    if override:
        return Path(override).expanduser().resolve()

    config_root = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppConfigLocation
    )
    if config_root:
        return Path(config_root) / "left_ui_profiles.json"

    fallback_root = Path.home() / ".config" / "CompositeOptimizer"
    return fallback_root / "left_ui_profiles.json"
