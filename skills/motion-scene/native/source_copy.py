"""Native Source Copy invariants.

Provenance: OBS Forum resource source-copy.1261 (Exeldro), public feature
description and update notes only. No donor code downloaded, copied,
installed, or depended on.

Donor behaviour reversed: copy/paste scenes, sources and filters through
the clipboard as JSON text; save/load the same payloads as JSON files;
move one scene (not a whole collection) between collections/machines;
nested scenes and groups travel with the scene; scene filters, script
settings and scene-item transforms copy too; transform copy/paste is
focus-gated; file paths inside a loaded payload are repaired against the
folder the payload was loaded from; vendor requests expose
get_current_scene / get_scene / add_scene / get_source / add_source /
version.

Pure deterministic planning: the host (OBS script / NouGenStream) supplies
a collection snapshot and applies the plan this module emits. This module
touches no clipboard, no OBS state and no network; the only file I/O is
the explicit save_json/load_json helpers the host calls itself.

Collection snapshot shape (host-supplied, JSON-native)::

    {
      "name": "Main", "current_scene": "Hold", "canvas": {...},
      "scenes":  {"Hold": {"name": "Hold", "filters": [...],
                           "items": [{"source": "Cam", "transform": {...}},
                                     {"source": "Nested", ...},
                                     {"source": "Grp", ...}]}},
      "sources": {"Cam": {"name": "Cam", "type": "camera",
                          "settings": {...}, "filters": [...]},
                  "Grp": {"name": "Grp", "type": "group",
                          "items": [{"source": "Cam"}]}},
      "scripts": {"lower.py": {"settings": {...}}},
    }

A scene item references its source/scene/group by name in ``source``
(``source_name``/``scene``/``scene_name``/``group``/``target``/``input``
are also recognised as reference fields when rewiring renames). Scenes and
sources share one namespace, exactly as in OBS: every name must be unique
across both, which is why paste needs an explicit collision policy.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

FORMAT = "nougen-source-copy"
VERSION = 1
KINDS = ("scene", "source", "filter", "transform", "script_settings")
COLLISION_POLICIES = ("rename", "fail", "reuse", "replace")
VENDOR_REQUESTS = ("version", "get_current_scene", "get_scene", "add_scene",
                   "get_source", "add_source")
REFERENCE_FIELDS = ("source", "source_name", "scene", "scene_name",
                    "group", "target", "input")
# Inside settings only these are names of scenes or sources; "target", "input"
# and "group" there are usually something else.
SETTINGS_REFERENCES = ("source", "source_name", "scene", "scene_name")
_SECRET_KEY = re.compile(
    r"pass(word|wd|phrase)?$|secret|token|credential|authorization|"
    r"(api|stream|private|access|auth)[-_ ]?key|^key$", re.I)
PATH_FIELDS = ("file", "path", "image", "media", "local_file", "url_file",
               "font_file", "script_path")
TRANSFORM_FIELDS = ("pos", "rot", "scale", "crop", "alignment", "bounds",
                    "bounds_alignment", "scale_filter", "blend_mode",
                    "visible", "locked")


class SourceCopyError(ValueError):
    """Raised for invalid payloads, missing names and policy refusals."""


# ---------------------------------------------------------------- helpers

def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _names(collection) -> set:
    return set(collection.get("scenes", {})) | set(collection.get("sources", {}))


def unique_name(name: str, taken) -> str:
    """First free ``name``, ``name (1)``, ``name (2)`` ... (deterministic)."""
    if name not in taken:
        return name
    i = 1
    while f"{name} ({i})" in taken:
        i += 1
    return f"{name} ({i})"


def _envelope(kind, name, payload, dependencies=(), extra=None):
    env = {"format": FORMAT, "version": VERSION, "kind": kind, "name": name,
           "payload": copy.deepcopy(payload),
           "dependencies": sorted(set(dependencies))}
    if extra:
        env.update(extra)
    return env


def _without_secrets(node, where, omitted):
    """Copy of ``node`` minus keys that look like stored credentials."""
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if _SECRET_KEY.search(str(key)):
                omitted.append(f"{where}.{key}")
            else:
                out[key] = _without_secrets(value, f"{where}.{key}", omitted)
        return out
    if isinstance(node, list):
        return [_without_secrets(v, where, omitted) for v in node]
    return node


def _check_node(node, what):
    """A scene or source body: a dict whose items and filters are dict lists."""
    if not isinstance(node, dict):
        raise SourceCopyError(f"{what} is not an object")
    for key in ("items", "filters"):
        rows = node.get(key, [])
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise SourceCopyError(f"{what}: {key} must be a list of objects")


def _check_extras(env):
    deps = env.get("dependencies", [])
    if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
        raise SourceCopyError("dependencies must be a list of names")
    if len(set(deps)) != len(deps) or env["name"] in deps:
        raise SourceCopyError("dependencies repeat a name")
    payloads = env.get("dependency_payloads", {})
    if not isinstance(payloads, dict):
        raise SourceCopyError("dependency_payloads must be an object")
    for name, dep in payloads.items():
        if not isinstance(dep, dict) or dep.get("kind") not in ("scene", "source"):
            raise SourceCopyError(f"dependency {name!r} has no valid kind")
        _check_node(dep.get("payload"), f"dependency {name!r}")
    omitted = env.get("secrets_omitted", [])
    if not isinstance(omitted, list) or not all(isinstance(s, str) for s in omitted):
        raise SourceCopyError("secrets_omitted must be a list of names")
    if not isinstance(env.get("scripts", {}), dict):
        raise SourceCopyError("scripts must be an object")
    places = env.get("placements", [])
    if not isinstance(places, list) or not all(
            isinstance(p, dict) and isinstance(p.get("item"), dict) for p in places):
        raise SourceCopyError("placements must be a list of scene items")


def validate_envelope(env, expect_kind=None):
    if not isinstance(env, dict):
        raise SourceCopyError("payload is not a JSON object")
    if env.get("format") != FORMAT:
        raise SourceCopyError(f"foreign payload format {env.get('format')!r}")
    if env.get("version") != VERSION:
        raise SourceCopyError(f"unsupported payload version {env.get('version')!r}")
    if env.get("kind") not in KINDS:
        raise SourceCopyError(f"unknown payload kind {env.get('kind')!r}")
    if expect_kind and env["kind"] != expect_kind:
        raise SourceCopyError(
            f"expected a {expect_kind} payload, got {env['kind']}")
    if not isinstance(env.get("name"), str) or not env["name"]:
        raise SourceCopyError("payload has no name")
    if "payload" not in env:
        raise SourceCopyError("payload body missing")
    _check_node(env["payload"], "payload body")
    _check_extras(env)
    return env


# ------------------------------------------------------------------- copy

def _scene_dependencies(collection, scene_name, seen, deps, stack):
    """Walk items of a scene/group, collecting nested scenes+groups+sources."""
    if scene_name in stack:
        raise SourceCopyError(
            "nested scene cycle: " + " -> ".join(stack + [scene_name]))
    scenes = collection.get("scenes", {})
    sources = collection.get("sources", {})
    node = scenes.get(scene_name) or sources.get(scene_name) or {}
    for item in node.get("items", []):
        ref = next((item[f] for f in REFERENCE_FIELDS if item.get(f)), None)
        if not ref:
            continue
        if ref == scene_name or ref in stack:
            raise SourceCopyError(
                "nested scene cycle: "
                + " -> ".join(stack + [scene_name, ref]))
        if ref in seen:
            continue
        seen.add(ref)
        deps.append(ref)
        if ref in scenes or (ref in sources
                             and sources[ref].get("type") == "group"):
            _scene_dependencies(collection, ref, seen, deps,
                                stack + [scene_name])


def _dependency_payloads(collection, deps):
    out = {}
    for dep in deps:
        for kind, bucket in (("scene", "scenes"), ("source", "sources")):
            if dep in collection.get(bucket, {}):
                out[dep] = {"kind": kind,
                            "payload": copy.deepcopy(collection[bucket][dep])}
                break
        # missing references stay named in dependencies; diagnostics flag them
    return out


def copy_scene(collection, name, *, include_scripts=False):
    """Envelope for one scene plus its full dependency closure.

    Nested scenes and groups are included as dependency payloads so the
    scene lands whole in another collection; scene filters ride on the
    scene itself. Script settings are opt-in (donor option): ``True`` for
    every script, or a list of script names. Values that look like stored
    credentials stay behind and are listed in ``secrets_omitted``.
    """
    scenes = collection.get("scenes", {})
    if name not in scenes:
        raise SourceCopyError(f"no scene named {name!r}")
    seen, deps = {name}, []
    _scene_dependencies(collection, name, seen, deps, [])
    payload = copy.deepcopy(scenes[name])
    if collection.get("canvas") is not None:
        payload.setdefault("canvas", copy.deepcopy(collection["canvas"]))
    extra = {"dependency_payloads": _dependency_payloads(collection, deps)}
    if include_scripts:
        have = collection.get("scripts", {})
        chosen = sorted(have) if include_scripts is True else list(include_scripts)
        if missing := [s for s in chosen if s not in have]:
            raise SourceCopyError(f"no script named {missing[0]!r}")
        omitted = []
        if chosen:
            extra["scripts"] = {s: _without_secrets(copy.deepcopy(have[s]), s, omitted)
                                for s in chosen}
        if omitted:
            extra["secrets_omitted"] = omitted
    return _envelope("scene", name, payload, deps, extra)


def copy_source(collection, name):
    """Envelope for one source (filters included), with scene-item data."""
    sources = collection.get("sources", {})
    scenes = collection.get("scenes", {})
    if name in scenes and name not in sources:
        return copy_scene(collection, name)
    if name not in sources:
        raise SourceCopyError(f"no source named {name!r}")
    payload = copy.deepcopy(sources[name])
    # scene item data: where this source sits, so paste can restore layout
    placements = []
    for scene_name in sorted(scenes):
        for item in scenes[scene_name].get("items", []):
            if item.get("source") == name:
                placements.append({"scene": scene_name,
                                   "item": copy.deepcopy(item)})
    deps = []
    if payload.get("type") == "group":
        seen = {name}
        _scene_dependencies(collection, name, seen, deps, [])
    return _envelope("source", name, payload, deps,
                     {"placements": placements,
                      "dependency_payloads": _dependency_payloads(collection, deps)})


def copy_filter(collection, owner_name, filter_name):
    """Envelope for one filter off a source or a scene (scene-filter option)."""
    owner = (collection.get("sources", {}).get(owner_name)
             or collection.get("scenes", {}).get(owner_name))
    if owner is None:
        raise SourceCopyError(f"no source or scene named {owner_name!r}")
    for flt in owner.get("filters", []):
        if flt.get("name") == filter_name:
            return _envelope("filter", filter_name, flt,
                             extra={"owner": owner_name})
    raise SourceCopyError(f"{owner_name!r} has no filter {filter_name!r}")


def copy_transform(item, *, focused=True):
    """Envelope for a scene item's transform. Focus-gated, as the donor is:
    copy/paste transform only works while the host app has focus, so a
    stray hotkey in another window cannot clobber the clipboard payload."""
    if not focused:
        raise SourceCopyError("transform copy requires host focus")
    transform = {k: copy.deepcopy(item[k]) for k in TRANSFORM_FIELDS
                 if k in item}
    if isinstance(item.get("transform"), dict):
        transform.update(copy.deepcopy(item["transform"]))
    if not transform:
        raise SourceCopyError("scene item carries no transform")
    return _envelope("transform", item.get("source", "item"), transform)


def paste_transform(item, env, *, focused=True):
    """New item dict with the payload transform applied; identity preserved."""
    if not focused:
        raise SourceCopyError("transform paste requires host focus")
    validate_envelope(env, expect_kind="transform")
    out = copy.deepcopy(item)
    out["transform"] = copy.deepcopy(env["payload"])
    for key in TRANSFORM_FIELDS:
        if key in env["payload"]:
            out[key] = copy.deepcopy(env["payload"][key])
    return out


def copy_script_settings(collection, script_name):
    scripts = collection.get("scripts", {})
    if script_name not in scripts:
        raise SourceCopyError(f"no script named {script_name!r}")
    omitted = []
    body = _without_secrets(copy.deepcopy(scripts[script_name]), script_name, omitted)
    return _envelope("script_settings", script_name, body,
                     extra={"secrets_omitted": omitted} if omitted else None)


# ------------------------------------------------------- clipboard / files

def to_clipboard_text(env) -> str:
    """Canonical JSON text: pasteable into a text editor and diffable."""
    validate_envelope(env)
    return _canonical(env)


def from_clipboard_text(text, expect_kind=None):
    try:
        env = json.loads(text)
    except (TypeError, ValueError, RecursionError) as exc:
        raise SourceCopyError(f"clipboard text is not JSON: {exc}") from exc
    return validate_envelope(env, expect_kind=expect_kind)


def save_json(env, path):
    """Write the envelope as a .json preset file; returns the path."""
    validate_envelope(env)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(env, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    return str(path)


def load_json(path, expect_kind=None):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")  # Windows tools add a BOM
    except UnicodeDecodeError as exc:
        raise SourceCopyError(f"{path} is not a text file") from exc
    return from_clipboard_text(text, expect_kind=expect_kind)


# ------------------------------------------------------------ path repair

def path_repair_candidates(original: str, load_dir: str) -> list:
    """Donor repair order: progressively longer suffixes of the original
    path re-rooted at the folder the payload was loaded from.

    ``C:\\Users\\Test\\Pictures\\Exeldro.jpg`` loaded from
    ``C:\\Users\\Exeldro\\Downloads`` tries ``Downloads/Exeldro.jpg``,
    ``Downloads/Pictures/Exeldro.jpg``, ``Downloads/Test/Pictures/...``,
    ``Downloads/Users/Test/Pictures/...``.
    """
    parts = [p for p in original.replace("\\", "/").split("/")
             if p and p not in (".", "..") and not p.endswith(":")]
    base = load_dir.replace("\\", "/").rstrip("/")
    return [f"{base}/{'/'.join(parts[i:])}"
            for i in range(len(parts) - 1, -1, -1)]


def repair_paths(payload, load_dir, exists):
    """Rewrite known path fields whose target is missing.

    ``exists`` is a predicate or a set of existing paths. Returns
    (repaired_payload, repairs, unresolved) where repairs maps
    original -> chosen candidate. Originals that exist are untouched;
    unresolvable paths stay as-is and are reported, never invented.
    """
    exists_fn = exists if callable(exists) else (lambda p: p in exists)
    repairs, unresolved = {}, []

    def walk(node):
        if isinstance(node, dict):
            out = {}
            for key, value in node.items():
                if key in PATH_FIELDS and isinstance(value, str) and value:
                    if exists_fn(value):
                        out[key] = value
                    else:
                        chosen = next(
                            (c for c in path_repair_candidates(value, load_dir)
                             if exists_fn(c)), None)
                        if chosen:
                            repairs[value] = chosen
                            out[key] = chosen
                        else:
                            unresolved.append(value)
                            out[key] = value
                else:
                    out[key] = walk(value)
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(copy.deepcopy(payload)), repairs, sorted(set(unresolved))


# ------------------------------------------------------------------ paste

def _rename_keys(row, keys, renames):
    return {k: renames.get(v, v) if k in keys and isinstance(v, str) else v
            for k, v in row.items()}


def _rewire_settings(node, renames):
    if isinstance(node, dict):
        return {k: _rewire_settings(v, renames) for k, v in
                _rename_keys(node, SETTINGS_REFERENCES, renames).items()}
    if isinstance(node, list):
        return [_rewire_settings(v, renames) for v in node]
    return node


def _rewire(node, renames):
    """Point a scene or source body at renamed nodes. Only fields that name a
    scene or source change; filter names and other settings stay as they are."""
    if not renames:
        return node
    out = dict(node)
    if "items" in out:
        out["items"] = [_rename_keys(item, REFERENCE_FIELDS + ("name",), renames)
                        for item in out["items"]]
    if "settings" in out:
        out["settings"] = _rewire_settings(out["settings"], renames)
    if "filters" in out:
        out["filters"] = [
            {**flt, "settings": _rewire_settings(flt["settings"], renames)}
            if "settings" in flt else flt for flt in out["filters"]]
    return out


def _plan_scripts(scripts, target, collision, warnings):
    """Which script settings to write. One already in the target is only
    overwritten under ``replace``; a script cannot land under another name."""
    have = target.get("scripts", {})
    clash = sorted(s for s in scripts if s in have and have[s] != scripts[s])
    if clash and collision == "fail":
        raise SourceCopyError("script settings already in target: " + ", ".join(clash))
    if clash and collision != "replace":
        warnings += [f"script {s!r} kept its settings in the target" for s in clash]
        return {s: copy.deepcopy(v) for s, v in scripts.items() if s not in clash}
    return copy.deepcopy(scripts)


def _repaired(payload, load_dir, exists, warnings):
    """A copy of ``payload`` with paths repaired when the host asked for it."""
    if load_dir is None or exists is None:
        return copy.deepcopy(payload)
    body, repairs, unresolved = repair_paths(payload, load_dir, exists)
    warnings += [f"path repaired {a} -> {b}" for a, b in sorted(repairs.items())]
    warnings += [f"path unresolved {p}" for p in unresolved]
    return body


def plan_paste(env, target, *, collision="rename", target_owner=None,
               load_dir=None, exists=None):
    """Plan landing an envelope in a target collection. Executes nothing.

    Collision policies for names already present in the target (scenes and
    sources share one namespace): ``rename`` lands as ``name (1)`` and
    rewires every reference; ``fail`` refuses the whole paste naming the
    collisions; ``reuse`` keeps the existing node and rewires references
    to it; ``replace`` overwrites the existing node in place.
    """
    validate_envelope(env)
    if collision not in COLLISION_POLICIES:
        raise SourceCopyError(f"collision policy {collision!r}")
    kind, name = env["kind"], env["name"]
    taken = _names(target)
    warnings = [f"left out of the copy, enter it again: {s}"
                for s in env.get("secrets_omitted", [])]

    if kind == "filter":
        if not target_owner:
            raise SourceCopyError("filter paste needs target_owner")
        if target_owner not in taken:
            raise SourceCopyError(f"no target owner {target_owner!r}")
        sources = target.get("sources", {})  # an empty node is still a node
        owner = (sources if target_owner in sources else target["scenes"])[target_owner]
        existing = {f.get("name") for f in owner.get("filters", [])}
        final = name
        if name in existing and collision == "reuse":
            return {"kind": kind, "creates": [], "renames": {},
                    "reuses": [name], "replaces": [], "warnings": warnings}
        if name in existing:
            if collision == "fail":
                raise SourceCopyError(
                    f"filter {name!r} already on {target_owner!r}")
            if collision == "rename":
                final = unique_name(name, existing)
        payload = _repaired(env["payload"], load_dir, exists, warnings)
        payload["name"] = final
        return {"kind": kind, "creates": [], "renames": {name: final}
                if final != name else {}, "reuses": [], "replaces": [],
                "attach_filter": {"owner": target_owner, "filter": payload},
                "warnings": warnings}

    if kind == "transform":
        raise SourceCopyError("use paste_transform for transform payloads")
    if kind == "script_settings":
        # Pasting one script's settings is itself the request to overwrite them,
        # so only the two policies that protect the target hold it back.
        if collision in ("fail", "reuse") and not _plan_scripts(
                {name: env["payload"]}, target, collision, warnings):
            return {"kind": kind, "creates": [], "renames": {},
                    "reuses": [name], "replaces": [], "warnings": warnings}
        return {"kind": kind, "creates": [], "renames": {}, "reuses": [],
                "replaces": [], "warnings": warnings,
                "apply_script_settings": {"script": name,
                                          "settings": _repaired(
                                              env["payload"], load_dir, exists,
                                              warnings)}}

    # scene / source: the node itself plus every dependency payload
    nodes = [(kind, name, env["payload"])]
    for dep_name in env.get("dependencies", []):
        dep = env.get("dependency_payloads", {}).get(dep_name)
        if dep:
            nodes.append((dep["kind"], dep_name, dep["payload"]))
        else:
            warnings.append(f"dependency {dep_name!r} has no payload; "
                            "host must already provide it")

    collisions = [n for _, n, _ in nodes if n in taken]
    if collisions and collision == "fail":
        raise SourceCopyError(
            "names already exist in target: " + ", ".join(sorted(collisions)))

    renames, creates, reuses, replaces = {}, [], [], []
    # Incoming names count as used, or a renamed node could take one of them.
    reserved = set(taken) | {n for _, n, _ in nodes}
    for node_kind, node_name, _ in nodes:
        if node_name not in taken:
            reserved.add(node_name)
        elif collision == "rename":
            final = unique_name(node_name, reserved)
            renames[node_name] = final
            reserved.add(final)
        elif collision == "reuse":
            reuses.append(node_name)
        elif collision == "replace":
            replaces.append(node_name)

    for node_kind, node_name, payload in nodes:
        if node_name in reuses:
            continue
        final = renames.get(node_name, node_name)
        body = _rewire(copy.deepcopy(payload), renames)
        body["name"] = final
        body = _repaired(body, load_dir, exists, warnings)
        creates.append({"kind": node_kind, "name": final, "payload": body})

    plan = {"kind": kind, "creates": creates, "renames": renames,
            "reuses": sorted(reuses), "replaces": sorted(replaces),
            "warnings": warnings}
    if env.get("scripts"):
        plan["apply_scripts"] = _repaired(
            _plan_scripts(env["scripts"], target, collision, warnings),
            load_dir, exists, warnings)
    if env.get("placements"):
        # Where the source sat before. The host offers these; apply_plan does
        # not add anything to a scene by itself.
        plan["placements"] = [
            {**p, "item": _rename_keys(p["item"], REFERENCE_FIELDS + ("name",), renames)}
            for p in copy.deepcopy(env["placements"])]
    return plan


def apply_plan(target, plan):
    """Apply a plan to a snapshot copy (host-side reference implementation).

    Returns the new collection; the input snapshot is not mutated.
    """
    out = copy.deepcopy(target)
    out.setdefault("scenes", {})
    out.setdefault("sources", {})
    for node in plan.get("creates", []):
        bucket, other = (("scenes", "sources") if node["kind"] == "scene"
                         else ("sources", "scenes"))
        out[other].pop(node["name"], None)  # one name, one node
        out[bucket][node["name"]] = copy.deepcopy(node["payload"])
    if plan.get("attach_filter"):
        attach = plan["attach_filter"]
        owner = (out["sources"] if attach["owner"] in out["sources"]
                 else out["scenes"])[attach["owner"]]
        filters = owner.setdefault("filters", [])
        new = copy.deepcopy(attach["filter"])
        at = next((i for i, f in enumerate(filters)
                   if f.get("name") == new["name"]), len(filters))
        filters[at:at + 1] = [new]  # a replaced filter keeps its place
    if plan.get("apply_script_settings"):
        apply_ = plan["apply_script_settings"]
        out.setdefault("scripts", {})[apply_["script"]] = copy.deepcopy(
            apply_["settings"])
    for script, settings in plan.get("apply_scripts", {}).items():
        out.setdefault("scripts", {})[script] = copy.deepcopy(settings)
    return out


# ---------------------------------------------------------- vendor / diag

def handle_vendor_request(collection, request, params=None):
    """obs-websocket vendor surface, planned: reads return envelopes,
    adds return paste plans. Unknown requests are refused by name."""
    params = params or {}
    if request not in VENDOR_REQUESTS:
        raise SourceCopyError(f"unknown vendor request {request!r}")
    need = {"get_scene": "name", "get_source": "name",
            "add_scene": "payload", "add_source": "payload"}.get(request)
    if need and (need not in params or need == "name" and not isinstance(params[need], str)):
        raise SourceCopyError(f"{request} needs {need!r}")
    if request == "version":
        return {"format": FORMAT, "version": VERSION}
    if request == "get_current_scene":
        current = collection.get("current_scene")
        if not current:
            raise SourceCopyError("collection has no current scene")
        return copy_scene(collection, current)
    if request == "get_scene":
        return copy_scene(collection, params["name"])
    if request == "get_source":
        return copy_source(collection, params["name"])
    if request == "add_scene":
        return plan_paste(validate_envelope(params["payload"], "scene"),
                          collection,
                          collision=params.get("collision", "rename"))
    if request == "add_source":
        return plan_paste(validate_envelope(params["payload"], "source"),
                          collection,
                          collision=params.get("collision", "rename"))
    raise SourceCopyError(f"unhandled vendor request {request!r}")


def diagnostics(collection):
    """Name/dependency health of a snapshot; empty list means clean."""
    problems = []
    scenes, sources = collection.get("scenes", {}), collection.get("sources", {})
    for name in sorted(set(scenes) & set(sources)):
        problems.append(f"name {name!r} is both a scene and a source")
    for bucket_name, bucket in (("scene", scenes), ("source", sources)):
        for name in sorted(bucket):
            if not name:
                problems.append(f"{bucket_name} with empty name")
            if bucket[name].get("name") not in (None, name):
                problems.append(
                    f"{bucket_name} key {name!r} != payload name "
                    f"{bucket[name].get('name')!r}")
            filter_names = [f.get("name") for f in bucket[name].get("filters", [])]
            for dup in sorted({f for f in filter_names
                               if f and filter_names.count(f) > 1}):
                problems.append(f"{name!r} has duplicate filter {dup!r}")
    known = _names(collection)
    for name in sorted(known):
        node = scenes.get(name) or sources.get(name) or {}
        for item in node.get("items", []):
            ref = next((item[f] for f in REFERENCE_FIELDS if item.get(f)), None)
            if ref and ref not in known:
                problems.append(f"{name!r} references missing {ref!r}")
    # nested-scene cycles, reported once per cycle entry point
    for name in sorted(scenes):
        try:
            _scene_dependencies(collection, name, {name}, [], [])
        except SourceCopyError as exc:
            problems.append(str(exc))
            break
    current = collection.get("current_scene")
    if current and current not in scenes:
        problems.append(f"current_scene {current!r} is not a scene")
    return problems
