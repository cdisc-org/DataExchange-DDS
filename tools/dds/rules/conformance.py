"""Conformance rules CF-01 and CF-02."""

from __future__ import annotations

import re

from jsonschema.validators import validator_for

from ..instance import render_path
from ..profiles import ProfileEntry, ProfileRegistry, build_view
from . import Context

__all__ = ["check"]

CLAIM = re.compile(r"^https?://\S+/\d+\.\d+$")
_MAX_MESSAGE = 300
_GROUP_AFTER = 3        # more same-cause errors than this are reported once, with a count


def check(ctx: Context, registry: ProfileRegistry) -> None:
    subject = ctx.subject
    raw = subject.data.get("profile")

    # CF-01
    if not raw:
        ctx.add("CF-01", subject, ("profile",) if "profile" in subject.data else (),
                "the instance makes no profile claim, so nothing states what it conforms to",
                "add profile: [<profile id>/<major>.<minor>], for example "
                "https://cdisc.org/dds/profiles/define-xml/sdtm/1.0")
        return
    claims = subject.claims
    good: list[tuple[int, str]] = []
    for i, claim in enumerate(claims):
        if CLAIM.match(claim):
            good.append((i, claim))
        else:
            ctx.add("CF-01", subject, ("profile", i),
                    f"profile claim {claim!r} is not a profile URI ending in a major.minor version",
                    "write the claim as <profile id>/<major>.<minor>")

    # CF-02
    entries: list[tuple[int, str, ProfileEntry]] = []
    for i, claim in good:
        entry = registry.lookup(claim)
        if entry is None:
            known = ", ".join(sorted(f"{e.id}/{'.'.join(e.version.split('.')[:2])}"
                                     for e in registry.entries)) or "none"
            ctx.add("CF-02", subject, ("profile", i),
                    f"no schema is known for the claimed profile {claim} (known: {known})",
                    f"pass --profile-schema {claim}=PATH to give the profile's JSON Schema")
        else:
            entries.append((i, claim, entry))

    # An element that already has a lineage or linking finding is not reported again here.
    label = ctx.label(subject)
    found = {f.path for f in ctx.findings if f.instance == label}
    # One cause repeated over many elements (a list written where an object belongs, in every
    # code list item) is reported once, on its first element, with a count of the others.
    groups: dict[tuple[str, str], list[tuple]] = {}
    fixes: dict[tuple[str, str], str] = {}
    for i, claim, entry in entries:
        if len(claims) > 1:
            others = [e for _, _, e in entries if e is not entry]
            view, index_map = build_view(subject.data, entry, others)
        else:
            view, index_map = subject.data, {}
        schema = entry.schema
        validator = validator_for(schema)(schema)
        errors = sorted(validator.iter_errors(view), key=lambda e: [str(p).zfill(8) for p in e.absolute_path])
        for err in errors:
            raw, text = tuple(err.absolute_path), _describe(err)
            if err.validator is None:           # a false schema: a slot the profile does not allow
                prop = _false_schema_slot(view, raw, err.instance)
                if prop is not None:
                    raw += (prop,)
                    text = f"{prop} is not allowed by this profile"
            path = _to_instance_path(raw, index_map)
            if path in found:
                continue
            message = f"does not conform to {claim}: {text}"
            key = (_pattern(path), message)
            if path not in groups.setdefault(key, []):
                groups[key].append(path)
            fixes[key] = "see the profile's rules; the schema is " + entry.schema_path.name
    for key, paths in groups.items():
        pattern, message = key
        if len(paths) > _GROUP_AFTER:
            message += f" (and {len(paths) - 1} more at {pattern})"
            paths = paths[:1]
        for path in paths:
            ctx.add("CF-02", subject, path, message, fixes[key])


def _false_schema_slot(view: dict, path: tuple, value) -> str | None:
    """jsonschema reports a false property schema at the owning object, without the property
    name: find the one member of that object that holds the rejected value."""
    node = view
    for part in path:
        try:
            node = node[part]
        except (KeyError, IndexError, TypeError):
            return None
    if not isinstance(node, dict):
        return None
    keys = [k for k, v in node.items() if v == value]
    return keys[0] if len(keys) == 1 else None


def _pattern(path: tuple) -> str:
    return render_path(tuple("*" if isinstance(p, int) else p for p in path)).replace(".*", "[*]")


def _describe(err) -> str:
    """A short message for a schema error, without the element's whole content."""
    alternatives = err.schema.get(err.validator) if isinstance(err.schema, dict) else None
    if err.validator in ("anyOf", "oneOf") and isinstance(alternatives, list):
        required = [alt.get("required") for alt in alternatives if isinstance(alt, dict)]
        if required and all(isinstance(r, list) and set(alt) == {"required"}
                            for r, alt in zip(required, alternatives)):
            options = " | ".join(", ".join(r) for r in required)
            return f"needs {'exactly' if err.validator == 'oneOf' else 'at least'} one of: {options}"
        if err.context:
            best = min(err.context, key=lambda e: len(e.absolute_path))
            return f"matches none of the {len(alternatives)} allowed forms; for example: {_describe(best)}"
    message = err.message
    if isinstance(err.instance, (dict, list)):
        text = repr(err.instance)
        if message.startswith(text):
            message = "the element" + message[len(text):]
    if len(message) > _MAX_MESSAGE:
        message = message[:_MAX_MESSAGE] + "..."
    return message


def _to_instance_path(path: tuple, index_map: dict[str, list[int]]) -> tuple:
    if len(path) >= 2 and path[0] in index_map and isinstance(path[1], int):
        mapping = index_map[path[0]]
        if path[1] < len(mapping):
            return (path[0], mapping[path[1]]) + path[2:]
    return path
