# Concepts: one project, linked projects, trust chain

[README](../README.md) · [Setup →](02-setup.md)

## Two kinds of project, and links between them

**Proxy cache.** A project bound at creation to a *registry endpoint* (an
upstream such as npmjs.org). It serves what it holds and fetches a miss from
upstream, storing it for the next request. Here every proxy cache is read-only.

**Hosted.** A plain project. It holds what you push. The same project serves
npm, Maven, OCI images and Helm charts; no package-type setting is needed.

**Linked projects** (an opt-in commercial feature of 8gcr). A hosted project
can link other projects, hosted or proxy cache, in a *lookup order*. A proxy
cache cannot link anything itself. A pull from it resolves in this order:

1. the project's own content,
2. each linked project in lookup order, and for a proxy cache also its upstream.

That applies to every format: npm and Maven requests walk the same lookup
order as image and chart pulls. A lookup walks at most 25 projects and follows
at most 3 links (`linked_projects_max_lookup`, `linked_projects_max_depth` in
System Settings); here every link is one step deep. Pushes and publishes always land in the
project itself. Authorization is checked against the project only, so a client
that may pull from it reads linked content without any grant on the linked
project.

## The layout

| Project | Kind | Holds |
|---|---|---|
| `todomvc` | hosted, private, links the three proxies below | the `todo-api` jar, the `@todomvc/todo-ui` package, the `todo-api` and `todo-ui` images, `charts/todomvc` |
| `maven-central` | proxy, read-only, public | Maven Central |
| `npmjs` | proxy, read-only, public | npmjs.org |
| `dockerhub` | proxy, read-only, private | Docker Hub |

Lookup order of `todomvc`: `todomvc`, `maven-central`, `npmjs`, `dockerhub`.

```mermaid
flowchart LR
    C["mvn, npm, docker, helm, Flux, kubelet<br/>harbor.example.com/.../todomvc"] --> T["todomvc<br/>private"]
    T -- "own content: jar, npm package, images, chart" --> T
    T -- "1. Maven dependencies and plugins" --> M["maven-central<br/>proxy of Maven Central"]
    T -- "2. npm packages" --> N["npmjs<br/>proxy of npmjs.org"]
    T -- "3. library/nginx, library/eclipse-temurin, ..." --> D["dockerhub<br/>proxy of Docker Hub"]
```

### Why one project

Every client has one URL, for what the app publishes and for everything it is
built on:

| Client | Resolves from | Publishes to |
|---|---|---|
| Maven | mirror `*` → `.../pkg/maven/todomvc` | `distributionManagement` → `.../pkg/maven/todomvc` |
| npm | `registry=` → `.../pkg/npm/todomvc/` | `npm publish` → the same |
| docker, buildx | `todomvc/library/<image>` | `todomvc/<app>` |
| helm | | `oci://.../todomvc/charts` |
| Flux, kubelet | `todomvc/charts/todomvc`, `todomvc/<app>` | |

- **One credential, one grant.** CI holds one push grant, on `todomvc`. Flux
  and the kubelet hold one pull grant, on `todomvc`, and that grant also reads
  Docker Hub content through the private `dockerhub` proxy.
- **The registry decides the order, not the client.** Maven asks one mirror
  and npm one registry. Which proxy serves a miss is the lookup order of
  `todomvc`, changed in one place.
- **A consumer of the published artifacts uses the same settings.** The
  committed `.npmrc` and `.mvn/settings.xml` resolve the app's own
  `@todomvc/todo-ui` and `todo-api` exactly like their dependencies.

### Tags and version ranges

`tags/list` on `todomvc` lists its own tags plus the tags its linked projects
hold; a linked proxy contributes only what it has cached and is never asked
upstream for a tag list. CI pushes the images and the chart into `todomvc`
itself, so their tags are always listed, and Flux's `semver` range on the
chart works. Do not point a range at an image that exists only upstream.

With a pull token for `todomvc`, here the cluster's ServiceAccount token from
[7. Flux deploy](08-flux-deploy.md):

```console
$ SA=$(kubectl -n todomvc create token todomvc --audience $HOST)
$ curl -s -u "jwt:$SA" $HARBOR_URL/v2/todomvc/charts/todomvc/tags/list
{"name":"todomvc/charts/todomvc","tags":["0.1.1","0.1.2","0.1.3"]}
$ curl -s -u "jwt:$SA" $HARBOR_URL/v2/todomvc/library/nginx/tags/list
{"name":"todomvc/library/nginx","tags":["alpine"]}
```

`alpine` is the one `nginx` tag the `dockerhub` proxy had cached after the
image build; the 1437 tags Docker Hub lists for `nginx` are not merged in.

### Private, and what that means for builds

`todomvc` is private, so every client authenticates, including `npm ci` and
the Maven build. A build therefore runs where its token is: the Maven and npm
jobs resolve dependencies with their own short-lived token, and the image
builds package their output (the jar, `dist/`) instead of resolving a second
time inside `docker build`. The image build only pulls base images, after a
`docker login`. [04](05-images.md#build-and-push) shows the Dockerfiles.

## The trust chain

Nothing stores a registry password. Every client presents a short-lived token
as the HTTP Basic password, user `jwt`. Harbor validates it against a *trusted
issuer* (signature, `iss`, and `aud`, which must equal the registry host) and
maps its claims to a *secretless robot*:

| Who | Token | Trusted issuer | Claim rules | Robot | Can |
|---|---|---|---|---|---|
| GitHub Actions on `main` | GitHub OIDC, 300 s | `github-actions`, online JWKS | `repository`, `ref = refs/heads/main` | `todomvc-ci` | push and pull `todomvc` |
| GitHub Actions, pull requests | GitHub OIDC, 300 s | `github-actions` | `repository`, `event_name = pull_request` | `todomvc-ci-pr` | pull `todomvc` |
| Flux and kubelet | ServiceAccount token | `kind-todomvc`, offline, pinned JWKS | `sub = system:serviceaccount:todomvc:todomvc` | `todomvc-k8s` | pull `todomvc` |

A token that matches no robot is treated as anonymous.

| Client | How the token is passed |
|---|---|
| Maven | `<server>` id `8gcr` (shared by the mirror and `distributionManagement`), `${env.HARBOR_USERNAME}` / `${env.HARBOR_PASSWORD}` |
| npm | `//host/pkg/npm/todomvc/:_auth=${HARBOR_AUTH}` in the committed `.npmrc`, `HARBOR_AUTH` = base64 of `jwt:<token>`. `_authToken=<token>` (Bearer) also works. |
| docker, helm | `login -u jwt --password-stdin` |
| Flux source-controller | ServiceAccount annotations, `credential.auth.fluxcd.io/username: jwt` |
| kubelet | KEP-4412 credential provider returning `jwt` and the pod's ServiceAccount token |

## Next

[Setup](02-setup.md)
