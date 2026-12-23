"""
Results on disk, each under a fingerprint of everything that produced it.

The fingerprint covers the inputs and the code: the module that computes a result, every module
of the package it imports, the settings these modules read and the prompts they load. Docstrings
and comments are left out. So a changed prompt or limit runs again, and a changed text on the
help page does not. Only successes are stored; a failed call is tried again next time.
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import importlib.util
import json
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

from ai_act_assistant import config
from ai_act_assistant.texts import load_prompt

PACKAGE = "ai_act_assistant"
DOCUMENTED = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _source(module: str) -> str:
    return Path(importlib.util.find_spec(module).origin).read_text(encoding="utf-8")


def _without_docstrings(tree: ast.Module) -> ast.Module:
    for node in ast.walk(tree):
        if isinstance(node, DOCUMENTED) and ast.get_docstring(node) is not None:
            node.body = node.body[1:]
    return tree


def _imports(tree: ast.Module) -> set[str]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(PACKAGE):
            names = [f"{node.module}.{alias.name}" for alias in node.names]
            modules = (
                [name for name in names if importlib.util.find_spec(name)]
                if (importlib.util.find_spec(node.module).submodule_search_locations)
                else []
            )
            found.update([node.module, *modules])
    return found - {PACKAGE, f"{PACKAGE}.config"}


def _settings(tree: ast.Module) -> set[str]:
    return {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "config"
    }


def _prompts(tree: ast.Module) -> set[str]:
    return {
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "load_prompt"
        and node.args
        and isinstance(node.args[0], ast.Constant)
    }


@lru_cache
def code_fingerprint(module: str) -> str:
    """A hash of a module, all it imports from the package, its settings and its prompts."""
    waiting, seen = [module], {}
    settings, prompts = set(), set()
    while waiting:
        name = waiting.pop()
        if name in seen:
            continue
        tree = _without_docstrings(ast.parse(_source(name)))
        seen[name] = ast.dump(tree)
        settings |= _settings(tree)
        prompts |= _prompts(tree)
        waiting += _imports(tree)
    values = {name: getattr(config, name, None) for name in sorted(settings)}
    parts = [
        *(f"{name}:{seen[name]}" for name in sorted(seen)),
        # Paths differ between computers and say nothing about a result.
        *(f"{name}={value!r}" for name, value in values.items() if not isinstance(value, Path)),
        *(f"{name}:{load_prompt(name)}" for name in sorted(prompts)),
    ]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[: config.FINGERPRINT_CHARS]


class ResultCache:
    """JSON files at `root/<name>/<key>.json`."""

    def __init__(self, root: Path = config.EVALUATION_CACHE) -> None:
        self.root = root
        self._locks: dict[str, Lock] = {}

    def get_or_run(self, name: str, module: str, inputs: Any, run: Callable[[], Any]) -> Any:
        """The stored result for these inputs and this code, or a new one."""
        text = json.dumps(
            {"code": code_fingerprint(module), "inputs": inputs}, sort_keys=True, default=str
        )
        path = self.root / name / f"{hashlib.sha256(text.encode()).hexdigest()}.json"
        # Threads that ask the same at once wait for one call instead of paying for several.
        with self._locks.setdefault(str(path), Lock()):
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
            result = run()
            path.parent.mkdir(parents=True, exist_ok=True)
            # Written beside the target and renamed, so a crash leaves no half file.
            draft = path.with_suffix(".tmp")
            draft.write_text(json.dumps(result, ensure_ascii=False, default=str), encoding="utf-8")
            draft.replace(path)
            return result
