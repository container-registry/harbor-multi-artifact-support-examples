# OCI images: push and pull, base images through a linked project

**Level:** artifact type · **Artifact types:** OCI images · **Keyless:** no (robot secret)

[← Example catalogue](../../README.md)

`example-images` is a private project that links the `dockerhub` proxy cache at
rank 1. One URL serves the images you push and, for anything it does not hold
itself, Docker Hub. See
[docs/concepts.md](../../docs/concepts.md#linked-projects).

## Prerequisites

- 8gcr 2.17 with *Linked Projects* (an opt-in commercial feature of 8gcr) enabled, admin credentials
- Podman or Docker (the transcripts use Podman; Docker takes the same commands without `--tls-verify`), Python 3.10+ with the standard library only

## Setup

The transcripts on this page ran against a local 8gcr 2.17 build at
`http://localhost:8836` with Podman, since the [shared demo](../../docs/shared-demo.md)
still runs 2.16. Against your own instance the host in the output is yours, and
over HTTPS the `--tls-verify=false` flags go away. Every command takes the host
from `HARBOR_URL`.

```console
$ export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your instance
$ HOST=${HARBOR_URL#*://}
$ ./setup.py
==> Target: http://localhost:8836
  ok authenticated

==> Docker Hub proxy and the project that links it
  ok endpoint dockerhub id=78 docker-hub -> https://hub.docker.com
  ok project dockerhub (proxy cache of dockerhub, public=false)
  ok project example-images (hosted, private)
  ok example-images links dockerhub at rank 1
  ok example-images lookup order: example-images -> dockerhub

==> Robot that may push and pull
  ok robot robot$example-images id=7, secret rotated and written to .robot.env (mode 600)
    push and pull -> localhost:8836/example-images/<image>
    Docker Hub    -> localhost:8836/example-images/library/<image>

==> Done
```

The link is one API call; the script also reorders and checks it on reruns:

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' \
  -X POST "$HARBOR_URL/api/v2.0/projects/example-images/linked-projects" \
  -d '{"linked_project_name":"dockerhub","rank":1}'
```

## Run

The robot has a grant on `example-images` only. That is enough to pull Docker
Hub content through it: authorization is checked against the project named in
the pull, not the linked one.

```console
$ set -a; . ./.robot.env; set +a
$ printf '%s' "$HARBOR_ROBOT_SECRET" | podman login --tls-verify=false "$HOST" -u "$HARBOR_ROBOT_USER" --password-stdin
Login Succeeded!
$ podman build -q --tls-verify=false --build-arg BASE="$HOST/example-images/library" -t "$HOST/example-images/hello:1.0" sample
99d9274daa589580aabca4896289b9e185b5df2fa9bbd5efc93a2867b8cc69f7
$ podman push -q --tls-verify=false "$HOST/example-images/hello:1.0"
$ podman rmi "$HOST/example-images/hello:1.0"
$ podman pull -q --tls-verify=false "$HOST/example-images/hello:1.0"
99d9274daa589580aabca4896289b9e185b5df2fa9bbd5efc93a2867b8cc69f7
$ podman run --rm "$HOST/example-images/hello:1.0"
hello from example-images
$ podman pull -q --tls-verify=false "$HOST/example-images/library/alpine:3.20"
bf8527eb54c3680e728d5b4b383a8ba730d72dae7236fbc8dff97ed6b224a731
```

`busybox` and `alpine` came from Docker Hub through the link and are now
cached in `dockerhub`. Without the login the project is closed:

```console
$ podman logout "$HOST"
$ podman pull --tls-verify=false "$HOST/example-images/hello:1.0"
Error: ... reading manifest 1.0 in localhost:8836/example-images/hello: unauthorized: unauthorized to access repository: example-images/hello, action: pull
```

`tags/list` on a linked repository shows the tags the linked projects store.
For a proxy cache that is only what was already pulled through it, not every
tag upstream.

## Cleanup

Delete the project `example-images` and the robot `example-images` in the
portal, and `.robot.env` locally. `dockerhub` is shared with other examples.
