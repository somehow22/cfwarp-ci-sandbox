#!/usr/bin/env python3
"""Verify that one BuildKit provenance attestation binds a runtime child/source."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def digest_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def verify(index: dict[str, Any], attestation_raw: bytes, statement_raw: bytes, child: str, source: str) -> None:
    descriptors = [
        item for item in index.get("manifests", [])
        if item.get("annotations", {}).get("vnd.docker.reference.type") == "attestation-manifest"
        and item.get("annotations", {}).get("vnd.docker.reference.digest") == child
    ]
    if len(descriptors) != 1:
        raise ValueError("expected exactly one provenance descriptor bound to the runtime child")
    descriptor = descriptors[0]
    if digest_bytes(attestation_raw) != descriptor.get("digest"):
        raise ValueError("attestation manifest digest mismatch")
    attestation = json.loads(attestation_raw)
    layers = [
        item for item in attestation.get("layers", [])
        if item.get("mediaType") == "application/vnd.in-toto+json"
        and item.get("annotations", {}).get("in-toto.io/predicate-type", "").startswith("https://slsa.dev/provenance/")
    ]
    if len(layers) != 1:
        raise ValueError("expected exactly one SLSA provenance statement layer")
    if digest_bytes(statement_raw) != layers[0].get("digest"):
        raise ValueError("provenance statement digest mismatch")
    statement = json.loads(statement_raw)
    statement_type = statement.get("_type")
    if statement_type not in {
        "https://in-toto.io/Statement/v0.1",
        "https://in-toto.io/Statement/v1",
    }:
        raise ValueError("unexpected in-toto statement type")
    predicate_type = statement.get("predicateType")
    expected_predicate_type = {
        "https://in-toto.io/Statement/v0.1": "https://slsa.dev/provenance/v0.2",
        "https://in-toto.io/Statement/v1": "https://slsa.dev/provenance/v1",
    }[statement_type]
    if predicate_type != expected_predicate_type:
        raise ValueError("statement is not SLSA provenance")
    if layers[0].get("annotations", {}).get("in-toto.io/predicate-type") != predicate_type:
        raise ValueError("provenance layer and statement predicate types differ")
    child_hex = child.removeprefix("sha256:")
    if not any(item.get("digest", {}).get("sha256") == child_hex for item in statement.get("subject", [])):
        raise ValueError("provenance subject does not bind the runtime child")

    if predicate_type == "https://slsa.dev/provenance/v0.2":
        source_bound = any(
            source in item.get("digest", {}).values()
            for item in statement.get("predicate", {}).get("materials", [])
        )
    else:
        request = (
            statement.get("predicate", {})
            .get("buildDefinition", {})
            .get("externalParameters", {})
            .get("request", {})
        )
        args = request.get("args", {})
        root_args = request.get("root", {}).get("request", {}).get("args", {})
        source_bound = all(
            value == source
            for value in (
                args.get("build-arg:COMMIT"),
                args.get("label:org.opencontainers.image.revision"),
                root_args.get("build-arg:COMMIT"),
                root_args.get("label:org.opencontainers.image.revision"),
                root_args.get("vcs:revision"),
            )
        )
    if not source_bound:
        raise ValueError("provenance materials do not bind the source revision")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--attestation", required=True, type=Path)
    parser.add_argument("--statement", required=True, type=Path)
    parser.add_argument("--child", required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    verify(
        json.loads(args.index.read_text()),
        args.attestation.read_bytes(),
        args.statement.read_bytes(),
        args.child,
        args.source,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
