from __future__ import annotations

import importlib
import pkgutil
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Type

from pyc2_tdl.tactics.core.tactic_base import TacticBase


class TacticRegistry:
    _registry: Dict[str, Type[TacticBase]] = {}

    @classmethod
    def register_tactic(cls, tactic_cls: Optional[Type[TacticBase]] = None):
        def decorator(kls: Type[TacticBase]) -> Type[TacticBase]:
            cls._registry[kls.__name__] = kls
            return kls

        return decorator(tactic_cls) if tactic_cls is not None else decorator

    @classmethod
    def get_tactic(cls, name: str) -> Type[TacticBase]:
        return cls._registry[name]

    @classmethod
    def get_all_tactics(cls) -> Dict[str, Type[TacticBase]]:
        return dict(cls._registry)

    @classmethod
    def export_definitions(cls) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for name, kls in sorted(cls._registry.items(), key=lambda kv: kv[0].lower()):
            out.append(asdict(kls.get_definition()))
        return out

    @classmethod
    def discover_tactics(cls, package: str = "pyc2_tdl.tactics") -> None:
        try:
            pkg = importlib.import_module(package)
        except Exception:
            return

        if not hasattr(pkg, "__path__"):
            return

        for mod in pkgutil.iter_modules(pkg.__path__, prefix=f"{package}."):
            importlib.import_module(mod.name)

