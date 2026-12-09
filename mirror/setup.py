#!/usr/bin/env python3
"""Provision one mirror endpoint for five upstreams: project mirror linking five proxy caches.

Idempotent. Turns on the Linked Projects beta, creates one registry endpoint and one public
proxy-cache project per upstream, and the public project mirror that links them in rank order.
Usage: HARBOR_URL=https://harbor.example.com HARBOR_PASS=... ./setup.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import harborlib as hl  # noqa: E402

MIRROR = "mirror"
# Rank order. A repository name that exists on several upstreams is served by the first one here.
UPSTREAMS = [
    ("mirror-dockerhub", "docker-hub", "https://hub.docker.com"),
    ("mirror-ghcr", "github-ghcr", "https://ghcr.io"),
    ("mirror-k8s", "docker-registry", "https://registry.k8s.io"),
    ("mirror-quay", "docker-registry", "https://quay.io"),
    ("mirror-mcr", "docker-registry", "https://mcr.microsoft.com"),
]


def provision(h):
    hl.say("Linked Projects beta")
    hl.ensure_feature(h, "enable_commercial_linked_projects")
    # Public, because a public project can only link public projects and nodes pull anonymously.
    hl.say("One proxy cache per upstream")
    for name, typ, url in UPSTREAMS:
        hl.ensure_proxy_project(h, name, name, hl.ensure_endpoint(h, name, typ, url), public=True)
    hl.say("The mirror project and its links")
    hl.ensure_hosted_project(h, MIRROR, public=True)
    hl.ensure_linked_projects(h, MIRROR, [(name, rank) for rank, (name, _, _) in enumerate(UPSTREAMS, 1)])
    host = h.url.split("://", 1)[1]
    print(f"    mirror endpoint for every upstream -> https://{host}/v2/{MIRROR}")


if __name__ == "__main__":
    hl.example_main(__doc__, provision)
