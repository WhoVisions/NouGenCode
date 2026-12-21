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
from pathlib import Path

FORMAT = "nougen-source-copy"
VERSION = 1
KINDS = ("scene", "source", "filter", "transform", "script_settings")
COLLISION_POLICIES = ("rename", "fail", "reuse", "replace")
VENDOR_REQUESTS = ("version", "get_current_scene", "get_scene", "add_scene",
                   "get_source", "add_source")
REFERENCE_FIELDS = ("source", "source_name", "scene", "scene_name",
                    "group", "target", "input")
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
    if not env.get("name"):
        raise SourceCopyError("payload has no name")
    if "payload" not in env:
        raise SourceCopyError("payload body missing")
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


def copy_scene(collection, name, *, include_scripts=False):
    """Envelope for one scene plus its full dependency closure.

    Nested scenes and groups are included as dependency payloads so the
    scene lands whole in another collection; scene filters ride on the
    scene itself. Script settings are opt-in (donor option).
    """
    scenes = collection.get("scenes", {})
    if name not in scenes:
        raise SourceCopyError(f"no scene named {name!r}")
    seen, deps = {name}, []
    _scene_dependencies(collection, name, seen, deps, [])
    sources = collection.get("sources", {})
    dep_payloads = {}
    for dep in deps:
        if dep in scenes:
            dep_payloads[dep] = {"kind": "scene",
                                 "payload": copy.deepcopy(scenes[dep])}
        elif dep in sources:
            dep_payloads[dep] = {"kind": "source",
                                 "payload": copy.deepcopy(sources[dep])}
        # missing references stay named in dependencies; diagnostics flag them
    payload = copy.deepcopy(scenes[name])
    if collection.get("canvas") is not None:
        payload.setdefault("canvas", copy.deepcopy(collection["canvas"]))
    extra = {"dependency_payloads": dep_payloads}
    if include_scripts and collection.get("scripts"):
        extra["scripts"] = copy.deepcopy(collection["scripts"])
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
                     {"placements": placements})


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
    return _envelope("script_settings", script_name, scripts[script_name])


# ------------------------------------------------------- clipboard / files

def to_clipboard_text(env) -> str:
    """Canonical JSON text: pasteable into a text editor and diffable."""
    validate_envelope(env)
    return _canonical(env)


def from_clipboard_text(text, expect_kind=None):
    try:
        env = json.loads(text)
    except (TypeError, ValueError) as exc:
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
    return from_clipboard_text(Path(path).read_text(encoding="utf-8"),
                               expect_kind=expect_kind)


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
             if p and not p.endswith(":")]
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

def _rewire(node, renames):
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if key in REFERENCE_FIELDS and value in renames:
                out[key] = renames[value]
            elif key == "name" and value in renames:
                out[key] = renames[value]
            else:
                out[key] = _rewire(value, renames)
        return out
    if isinstance(node, list):
        return [_rewire(v, renames) for v in node]
    return node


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
    warnings = []

    if kind == "filter":
        if not target_owner:
            raise SourceCopyError("filter paste needs target_owner")
        if target_owner not in taken:
            raise SourceCopyError(f"no target owner {target_owner!r}")
        owner = (target.get("sources", {}).get(target_owner)
                 or target.get("scenes", {}).get(target_owner))
        existing = {f.get("name") for f in owner.get("filters", [])}
        final = name
        if name in existing:
            if collision == "fail":
                raise SourceCopyError(
                    f"filter {name!r} already on {target_owner!r}")
            if collision == "rename":
                final = unique_name(name, existing)
        payload = copy.deepcopy(env["payload"])
        payload["name"] = final
        return {"kind": kind, "creates": [], "renames": {name: final}
                if final != name else {}, "reuses": [], "replaces": [],
                "attach_filter": {"owner": target_owner, "filter": payload},
                "warnings": warnings}

    if kind == "transform":
        raise SourceCopyError("use paste_transform for transform payloads")
    if kind == "script_settings":
        return {"kind": kind, "creates": [], "renames": {}, "reuses": [],
                "replaces": [], "warnings": warnings,
                "apply_script_settings": {"script": name,
                                          "settings": copy.deepcopy(
                                              env["payload"])}}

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
    reserved = set(taken)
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
        if load_dir is not None and exists is not None:
            body, repairs, unresolved = repair_paths(body, load_dir, exists)
            for original, chosen in sorted(repairs.items()):
                warnings.append(f"path repaired {original} -> {chosen}")
            for original in unresolved:
                warnings.append(f"path unresolved {original}")
        creates.append({"kind": node_kind, "name": final, "payload": body})

    plan = {"kind": kind, "creates": creates, "renames": renames,
            "reuses": sorted(reuses), "replaces": sorted(replaces),
            "warnings": warnings}
    if env.get("scripts"):
        plan["apply_scripts"] = copy.deepcopy(env["scripts"])
    return plan


def apply_plan(target, plan):
    """Apply a plan to a snapshot copy (host-side reference implementation).

    Returns the new collection; the input snapshot is not mutated.
    """
    out = copy.deepcopy(target)
    out.setdefault("scenes", {})
    out.setdefault("sources", {})
    for node in plan.get("creates", []):
        bucket = "scenes" if node["kind"] == "scene" else "sources"
        out[bucket][node["name"]] = copy.deepcopy(node["payload"])
    if plan.get("attach_filter"):
        attach = plan["attach_filter"]
        owner = (out["sources"].get(attach["owner"])
                 or out["scenes"].get(attach["owner"]))
        owner.setdefault("filters", [])
        owner["filters"] = [f for f in owner["filters"]
                            if f.get("name") != attach["filter"]["name"]]
        owner["filters"].append(copy.deepcopy(attach["filter"]))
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
                               if filter_names.count(f) > 1}):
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
