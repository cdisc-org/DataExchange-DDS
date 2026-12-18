"""Checks for the DDS model examples and profiles.

Run from the repository root with ``make test`` or ``pytest tests``.

Example files whose name starts with ``invalid-`` are expected to fail validation;
all other example files are expected to pass.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
from linkml.generators.jsonschemagen import JsonSchemaGenerator

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "model" / "dds.yaml"
PROFILES = ROOT / "profiles"
RESOLVER = ROOT / "tools" / "dds_profile_snapshot.py"
PARENT_PROFILE = "define-xml"
CHILD_PROFILES = ["define-xml-sdtm", "define-xml-adam"]


def _errors(schema: dict, instance_path: Path) -> list[str]:
    validator = jsonschema.Draft202012Validator(schema)
    instance = json.loads(instance_path.read_text(encoding="utf-8"))
    return [error.message for error in validator.iter_errors(instance)]


def _check(schema: dict, example: Path) -> None:
    errors = _errors(schema, example)
    if example.name.startswith("invalid-"):
        assert errors, f"{example.name} should be invalid but passed validation"
    else:
        assert not errors, f"{example.name} should be valid: {errors[:3]}"


@pytest.fixture(scope="session")
def model_schema() -> dict:
    return json.loads(JsonSchemaGenerator(str(MODEL)).serialize())


MODEL_EXAMPLES = sorted((ROOT / "model" / "examples").rglob("*.json"))


@pytest.mark.parametrize("example", MODEL_EXAMPLES, ids=lambda p: p.name)
def test_model_example(model_schema: dict, example: Path) -> None:
    _check(model_schema, example)


PROFILE_EXAMPLES = sorted(PROFILES.glob("*/examples/*.json"))


@pytest.mark.parametrize("example", PROFILE_EXAMPLES, ids=lambda p: f"{p.parts[-3]}/{p.name}")
def test_profile_example(example: Path) -> None:
    profile = example.parents[1]
    schema_path = profile / f"{profile.name}.schema.json"
    assert schema_path.exists(), f"{profile.name} has examples but no {schema_path.name}"
    _check(json.loads(schema_path.read_text(encoding="utf-8")), example)


def _resolve(base: Path, profile: str, output: Path, *extra: str) -> None:
    result = subprocess.run(
        [sys.executable, str(RESOLVER), "--base", str(base),
         "--differential", str(PROFILES / profile / "profile.yaml"),
         "--output", str(output), *extra],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, f"resolving {profile} failed:\n{result.stdout}\n{result.stderr}"


@pytest.fixture(scope="session")
def parent_snapshot(tmp_path_factory: pytest.TempPathFactory) -> Path:
    output = tmp_path_factory.mktemp("profiles") / f"{PARENT_PROFILE}.snapshot.yaml"
    # The model does not declare a version yet, while the profiles pin baseVersion 1.0.0.
    _resolve(MODEL, PARENT_PROFILE, output, "--allow-unversioned-base")
    return output


def test_parent_profile_resolves(parent_snapshot: Path) -> None:
    assert parent_snapshot.exists()


@pytest.mark.parametrize("profile", CHILD_PROFILES)
def test_child_profile_resolves(parent_snapshot: Path, profile: str, tmp_path: Path) -> None:
    _resolve(parent_snapshot, profile, tmp_path / "snapshot.yaml",
             "--json-schema", str(tmp_path / f"{profile}.schema.json"))
