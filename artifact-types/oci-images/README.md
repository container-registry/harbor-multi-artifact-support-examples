# OCI images: push and pull, base images through a linked proxy

**Level:** artifact type · **Artifact types:** OCI images · **Keyless:** no (robot secret)

[← Example catalogue](../../README.md)

`example-images` is a private project that links the `dockerhub` proxy cache.
One URL serves the images you push and, for anything it does not hold itself,
Docker Hub. See [docs/concepts.md](../../docs/concepts.md#linked-projects).

## Prerequisites

- 8gcr 2.16.1 or later with *Linked Projects* (an opt-in commercial feature of 8gcr) enabled, admin credentials
- Docker, Python 3.10+

## Setup

The transcripts on this page ran against an 8gcr build with Linked Projects;
the host is shown as `harbor.example.com`. Every command takes the host from
`HARBOR_URL`.

```console
$ export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your instance
$ HOST=${HARBOR_URL#https://}
$ ./setup.py
==> Target: https://harbor.example.com
  ok authenticated

==> Docker Hub proxy and the project that links it
  ok features enabled: enable_commercial_linked_projects
  ok endpoint dockerhub id=3 docker-hub -> https://hub.docker.com
  ok project dockerhub (proxy cache of dockerhub, public=false)
  ok project example-images (hosted, private)
  ok example-images lookup order: example-images -> dockerhub

==> Robot that may push and pull
  ok robot robot$example-images id=5, secret rotated and written to .robot.env (mode 600)
    push and pull -> harbor.example.com/example-images/<image>
    Docker Hub    -> harbor.example.com/example-images/library/<image>

==> Done
```

## Run

The robot has a grant on `example-images` only. That is enough to pull Docker
Hub content through it: a pull on a project covers the projects it links.

```console
$ set -a; . ./.robot.env; set +a
$ printf '%s' "$HARBOR_ROBOT_SECRET" | docker login "$HOST" -u "$HARBOR_ROBOT_USER" --password-stdin
Login Succeeded
$ docker build -q --build-arg BASE="$HOST/example-images/library" -t "$HOST/example-images/hello:1.0" sample
sha256:e9315f70ef5f63b1323e971630f4e0f3316d798a614dfca5d76a5ca04e40ad6e
$ docker push "$HOST/example-images/hello:1.0"
...
1.0: digest: sha256:e9315f70ef5f63b1323e971630f4e0f3316d798a614dfca5d76a5ca04e40ad6e size: 855
$ docker rmi "$HOST/example-images/hello:1.0"
$ docker pull "$HOST/example-images/hello:1.0"
Status: Downloaded newer image for harbor.example.com/example-images/hello:1.0
$ docker run --rm "$HOST/example-images/hello:1.0"
hello from example-images
```

Without the login the project is closed:

```console
$ docker logout "$HOST"
$ docker pull "$HOST/example-images/hello:1.0"
Error response from daemon: failed to resolve reference "harbor.example.com/example-images/hello:1.0": pull access denied, repository does not exist or may require authorization: authorization failed: no basic auth credentials
```

Two things to know about linked projects: `tags/list` on `example-images`
lists its own tags plus the tags the `dockerhub` proxy has cached, never tags
that exist only upstream; and a pull that misses `example-images` asks the
linked proxy's upstream, so names you push are looked up on Docker Hub once,
by the existence check `docker push` makes before it uploads.

## Cleanup

Unlink `dockerhub` from `example-images` (**Projects → example-images →
Linked Projects**), then delete the project `example-images` and the robot
`example-images` in the portal, and `.robot.env` locally. A project with links
cannot be deleted. `dockerhub` is shared with other examples.
