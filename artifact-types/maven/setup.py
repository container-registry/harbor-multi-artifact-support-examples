#!/usr/bin/env python3
"""Provision the Maven example: read-only maven-central proxy, hosted example-maven (linking
maven-central where the server has Linked Projects), a publishing robot.

Idempotent. Writes .robot.env (mode 600) with a freshly rotated robot secret.
Usage: HARBOR_URL=https://harbor.example.com HARBOR_PASS=... ./setup.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
import harborlib as hl  # noqa: E402

HOSTED = "example-maven"


def provision(h):
    hl.say("Proxy and hosted project")
    hl.ensure_shared_proxy(h, "maven-central")
    linked = hl.has_linked_projects(h)
    if linked:
        hl.ensure_linked_project(h, HOSTED, ["maven-central"], public=True)
    else:
        hl.ensure_hosted_project(h, HOSTED)
    hl.say("Robot that may publish to the hosted project")
    hl.robot_with_secret(h, "example-maven", "Maven example: deploy to example-maven",
                         hl.grant(hl.PUSH, HOSTED), Path(__file__).parent / ".robot.env")
    if linked:
        print(f"    resolve and publish -> {hl.pkg_url(h, 'maven', HOSTED, '/pkg')}")
    else:
        print(f"    resolve -> {hl.pkg_url(h, 'maven', 'maven-central')}\n    publish -> {hl.pkg_url(h, 'maven', HOSTED)}")


if __name__ == "__main__":
    hl.example_main(__doc__, provision)
