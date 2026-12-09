# One mirror endpoint for every upstream

**Level:** scenario · **Artifact types:** OCI images (proxy) · **Keyless:** no (anonymous pulls)

[← Example catalogue](../../README.md)

Container runtimes configure mirrors per upstream host: one entry for
`docker.io`, one for `ghcr.io`, one for `quay.io`, and so on. A Harbor
proxy-cache project serves exactly one upstream, and its name has to be in the
mirror URL. With one proxy project per upstream, every node therefore carries
a different path for every upstream.

This scenario puts the five proxy caches behind one regular project, `mirror`,
with *Linked Projects*. Every upstream on every node points at the same
endpoint, `https://harbor.example.com/v2/mirror`, and Harbor walks the linked
proxy caches in rank order:

| Rank | Project | Endpoint type | Upstream |
|---|---|---|---|
| 0 | `mirror` | regular project | its own content, searched first |
| 1 | `mirror-dockerhub` | `docker-hub` | `https://hub.docker.com` |
| 2 | `mirror-ghcr` | `github-ghcr` | `https://ghcr.io` |
| 3 | `mirror-k8s` | `docker-registry` | `https://registry.k8s.io` |
| 4 | `mirror-quay` | `docker-registry` | `https://quay.io` |
| 5 | `mirror-mcr` | `docker-registry` | `https://mcr.microsoft.com` |

## Prerequisites

- An 8gcr build with *Linked Projects* (beta, an opt-in commercial feature of
  8gcr), admin credentials. The transcripts ran on an 8gcr 2.17.0 development
  build; the 2.16 [shared demo](../../docs/shared-demo.md) does not have it.
- Python 3.10+
- For the runtime check: Docker, kind 0.33 (kindest/node with containerd
  2.3) and Perl; or a k3s node

## Setup

Run the setup against your own instance (`HARBOR_URL` set to it). It turns on
the Linked Projects beta for the whole instance and creates five registry
endpoints and six public projects. The transcripts ran against
`https://8gcr.container-registry.dev`; on your instance the host in the output
is yours.

```console
$ export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your instance
$ ./setup.py
==> Target: https://8gcr.container-registry.dev
  ok authenticated

==> Linked Projects beta
  ok feature enable_commercial_linked_projects enabled (beta)

==> One proxy cache per upstream
  ok endpoint mirror-dockerhub id=65 docker-hub -> https://hub.docker.com
  ok project mirror-dockerhub (proxy cache of mirror-dockerhub, public=true)
  ok endpoint mirror-ghcr id=66 github-ghcr -> https://ghcr.io
  ok project mirror-ghcr (proxy cache of mirror-ghcr, public=true)
  ok endpoint mirror-k8s id=67 docker-registry -> https://registry.k8s.io
  ok project mirror-k8s (proxy cache of mirror-k8s, public=true)
  ok endpoint mirror-quay id=68 docker-registry -> https://quay.io
  ok project mirror-quay (proxy cache of mirror-quay, public=true)
  ok endpoint mirror-mcr id=69 docker-registry -> https://mcr.microsoft.com
  ok project mirror-mcr (proxy cache of mirror-mcr, public=true)

==> The mirror project and its links
  ok project mirror (hosted, public)
  ok mirror -> linked project mirror-dockerhub rank 1
  ok mirror -> linked project mirror-ghcr rank 2
  ok mirror -> linked project mirror-k8s rank 3
  ok mirror -> linked project mirror-quay rank 4
  ok mirror -> linked project mirror-mcr rank 5
  ok lookup order: mirror -> mirror-dockerhub -> mirror-ghcr -> mirror-k8s -> mirror-quay -> mirror-mcr
    mirror endpoint for every upstream -> https://8gcr.container-registry.dev/v2/mirror

==> Done
```

The same steps by hand:

| Step | Portal | API |
|---|---|---|
| Enable the beta | Configuration → Features → Linked Projects | `PUT /api/v2.0/features/enable_commercial_linked_projects` `{"enabled": true}` |
| Endpoint per upstream | Administration → Registries | `POST /api/v2.0/registries` |
| Proxy cache per upstream | New Project → Proxy Cache | `POST /api/v2.0/projects` with `registry_id` |
| Regular project `mirror` | New Project | `POST /api/v2.0/projects` |
| Link in rank order | `mirror` → Linked Projects | `POST /api/v2.0/projects/mirror/linked-projects` `{"linked_project_name": "mirror-ghcr", "rank": 2}` |
| Check the order | `mirror` → Linked Projects | `GET /api/v2.0/projects/mirror/linked-projects/lookup` |

All projects are public because the nodes pull anonymously, and a public
project can only link public projects. The feature gate is not a
`/configurations` key; that endpoint refuses feature keys.

## Run

### Node configuration

[`containerd/linked/certs.d/`](containerd/linked/certs.d) has one `hosts.toml`
per upstream. The five files differ only in `server`, the upstream used when
the mirror fails:

```toml
# containerd/linked/certs.d/ghcr.io/hosts.toml
server = "https://ghcr.io"

[host."https://harbor.example.com/v2/mirror"]
  capabilities = ["pull", "resolve"]
  override_path = true
```

`override_path = true` stops containerd from appending its own `/v2`, so the
path must carry `/v2/<project>`. For comparison,
[`containerd/per-project/certs.d/`](containerd/per-project/certs.d) is the
setup without linking: the same five files, each with a different project in
the path (`/v2/mirror-dockerhub`, `/v2/mirror-ghcr`, ...). Adding an upstream
needs a new per-host entry on every node in either layout. With `mirror` that
entry uses the same `/v2/mirror` endpoint and Harbor gets a new link; reordering
links needs no node change.

On k3s, [`k3s/registries.yaml`](k3s/registries.yaml) gives every upstream the
same endpoint. k3s turns an endpoint with a `/v2/...` path into
`override_path = true` itself:

```yaml
mirrors:
  "docker.io":
    endpoint:
      - "https://harbor.example.com/v2/mirror"
  "ghcr.io":
    endpoint:
      - "https://harbor.example.com/v2/mirror"
  # registry.k8s.io, quay.io, mcr.microsoft.com: the same endpoint
```

The k3s file was checked with k3s v1.35.5+k3s1 against a project of the same
shape; the containerd files below were checked with kind (containerd 2.3.4).
k3s reads `registries.yaml` at startup, so restart `k3s` or `k3s-agent` on each
node after changing it.

### Pull through the mirror on a kind node

Render the files for your host, start a throwaway cluster whose containerd
reads them ([`kind.yaml`](kind.yaml)) and pull one image per upstream with the
names the runtime normally uses. kind preloads `pause:3.10`, so the k8s check
uses `pause:3.9`:

```console
$ HOST=${HARBOR_URL#https://}
$ rm -rf build && cp -R containerd/linked build
$ find build -name hosts.toml -exec perl -pi -e "s/harbor\.example\.com/$HOST/g" {} +
$ kind create cluster --config kind.yaml
$ N=mirror-control-plane
$ docker exec $N crictl pull docker.io/library/alpine:3.20
Image is up to date for sha256:ab3fe4defd29ba6231229a4d41440ac8bde8218e85870e53876277faa24b35c4
$ docker exec $N crictl pull ghcr.io/stefanprodan/podinfo:6.7.0
Image is up to date for sha256:7ea1fd69fa1ed461175df36f4e9740f4d742108cdffbdfdcd12d737f2cff184d
$ docker exec $N crictl pull quay.io/prometheus/node-exporter:v1.8.2
Image is up to date for sha256:95133add9e51d0bfd49f0135f5000b5a681bcc0f4a2d90d6d379794a6e03e7bd
$ docker exec $N crictl pull mcr.microsoft.com/dotnet/runtime-deps:8.0
Image is up to date for sha256:3cd821204bd7a27b0fe2d3680a0e23dd62d6243933e5f3f3e72a55ca821ea084
$ docker exec $N crictl pull registry.k8s.io/pause:3.9
Image is up to date for sha256:829e9de338bd5fdd3f16f68f83a9fb288fbc8453e881e5d5cfd0f6f2ff72b43e
```

`crictl` prints the same line whether it downloaded or not. Harbor's audit
log (Logs in the portal) shows which project served each pull, recorded on
`mirror` with the path through the link:

```text
anonymous  pull  mirror / mirror-dockerhub / library/alpine@sha256:45e09956dc66...       containerd/v2.3.4
anonymous  pull  mirror / mirror-dockerhub / stefanprodan/podinfo@sha256:53d266d18dcd... containerd/v2.3.4
anonymous  pull  mirror / mirror-quay / prometheus/node-exporter@sha256:1eabab826c9d...  containerd/v2.3.4
anonymous  pull  mirror / mirror-mcr / dotnet/runtime-deps@sha256:b967bcdb156e...        containerd/v2.3.4
anonymous  pull  mirror / mirror-k8s / pause@sha256:3ec98b8452dc...                       containerd/v2.3.4
```

## Things to know

- **The lookup is by repository path, not by the registry the runtime asked
  for.** `ghcr.io/stefanprodan/podinfo:6.7.0` above was served by
  `mirror-dockerhub`, because `stefanprodan/podinfo:6.7.0` also exists on
  Docker Hub and Docker Hub has rank 1. Here the digests are the same. A name
  that exists on a higher-ranked upstream with other content would be served
  from there. Order the ranks deliberately, restrict a proxy cache to the
  repositories it should answer with its *proxy cache filter pattern*
  (`proxy_cache_filter_pattern`), pin images by digest, or pull such an image
  from its proxy project directly (`harbor.example.com/mirror-ghcr/...`).
- **Docker Hub official images.** A single-name path such as `nginx` gets
  `library/` only on a `docker-hub` type proxy. Runtimes already send
  `library/nginx` for `docker.io/nginx`.
- **`mirror` is searched first.** It is a regular project, so it accepts
  pushes, and anything pushed there shadows every upstream for that name and
  tag. Linked content is read-only through `mirror`.
- **One pull grant.** Pull permission is checked on `mirror` only. Pull counts
  land on the proxy project that holds the artifact.
- **Docker Engine** `registry-mirrors` only mirror Docker Hub, so this setup
  does not give Docker Engine access to the other upstreams.
- **Limits.** A lookup covers at most 25 projects and 3 links deep by default
  (System Settings, *Linked Projects Lookup Limit* and *Depth Limit*).

## Cleanup

```console
$ kind delete cluster --name mirror && rm -rf build
```

In Harbor, remove the five links under `mirror` → Linked Projects (a project
that links or is linked cannot be deleted), then delete the repositories and
the projects `mirror`, `mirror-dockerhub`, `mirror-ghcr`, `mirror-k8s`,
`mirror-quay`, `mirror-mcr`, and the five `mirror-*` registry endpoints. Turn
the beta off under Configuration → Features if nothing else uses it.
