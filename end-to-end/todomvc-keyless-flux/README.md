# End to end: TodoMVC, keyless, from source to Flux

**Level:** end to end · **Artifact types:** Maven, npm, OCI images, Helm chart · **Keyless:** yes

[← Example catalogue](../../README.md)

The complete, runnable example of [8gears Container Registry (8gcr)](https://container-registry.com/8gcr)
as the only artifact store of a project, with one project for everything. A
Java/Maven backend and an npm frontend are built in GitHub Actions, packaged as
container images and a Helm chart, and deployed by Flux to a Kubernetes
cluster. Every dependency comes through the project `todomvc`, every artifact
goes into it, and no registry secret is stored anywhere.

The TodoMVC apps in `apps/` only exist to give the flow something real to build.

## The flow

```mermaid
flowchart LR
    subgraph GH["GitHub Actions"]
      MVN["mvn verify / deploy"]
      NPM["npm ci / publish"]
      IMG["docker build / push"]
      CH["helm package / push"]
    end
    subgraph H["8gcr"]
      T["todomvc<br/>jar, npm package,<br/>images, chart"]
      MP["maven-central<br/>proxy, read-only"]
      NP["npmjs<br/>proxy, read-only"]
      D["dockerhub<br/>proxy, read-only"]
    end
    subgraph K["Kubernetes (kind)"]
      F["Flux<br/>OCIRepository + HelmRelease"]
      KL["kubelet"]
    end
    T -. "linked, lookup order 1" .-> MP
    T -. "linked, lookup order 2" .-> NP
    T -. "linked, lookup order 3" .-> D
    T -- dependencies --> MVN
    MVN -- jar --> T
    T -- dependencies --> NPM
    NPM -- "@todomvc/todo-ui" --> T
    T -- base images --> IMG
    IMG -- todo-api, todo-ui --> T
    CH -- charts/todomvc --> T
    T -- chart --> F
    T -- images --> KL
```

## The project layout

| Project | Kind | Clients use it for |
|---|---|---|
| `todomvc` | hosted, private, links the three proxies below | everything: Maven mirror and deploy, npm registry and publish, base images, push and pull of the images and the Helm chart |
| `maven-central` | proxy cache of Maven Central, read-only, public | only through `todomvc` |
| `npmjs` | proxy cache of npmjs.org, read-only, public | only through `todomvc` |
| `dockerhub` | proxy cache of Docker Hub, read-only, private | only through `todomvc` |

`todomvc` links the three proxies with *Linked Projects*. A request to
`todomvc` is answered from its own content first, then from the linked
projects in lookup order. [01: Concepts](docs/01-concepts.md#why-one-project)
has the reasons.

## Prerequisites

- 8gcr 2.16.1 or later with *Linked Projects*, *Package Repositories* and *Federated Robot Accounts* enabled (opt-in commercial features of 8gcr), and admin credentials
- a fork of this repository with GitHub Actions enabled
- Docker, kind 0.33+, kubectl, Python 3.10+
- for local builds: JDK 21 and Maven 3.9, Node 22

## The keyless trust chain

```mermaid
flowchart LR
    GHA["GitHub Actions job"] -- "OIDC token<br/>aud = registry host" --> TI1["trusted issuer github-actions<br/>online JWKS"]
    SA["Kubernetes ServiceAccount<br/>todomvc/todomvc"] -- "SA token<br/>aud = registry host" --> TI2["trusted issuer kind-todomvc<br/>offline, pinned JWKS"]
    TI1 -- "repository + ref = refs/heads/main" --> R1["robot todomvc-ci<br/>push todomvc"]
    TI1 -- "repository + event_name = pull_request" --> R2["robot todomvc-ci-pr<br/>pull todomvc"]
    TI2 -- "sub = system:serviceaccount:todomvc:todomvc" --> R3["robot todomvc-k8s<br/>pull todomvc"]
```

Every client sends the token as the HTTP Basic password with user `jwt`.
Harbor checks signature, issuer and audience, then maps the claims to a robot
that has no secret of its own. Flux's source-controller and the kubelet (through
a KEP-4412 credential provider) both mint the ServiceAccount token themselves.

## Read it in order

The sections follow the flow. Paths and headings are stable for linking.

| Step | Page |
|---|---|
| Concepts | [docs/01-concepts.md](docs/01-concepts.md): one project, linked projects, trust chain |
| 1. Setup | [docs/02-setup.md](docs/02-setup.md): `setup.py`, the API calls behind it |
| 2. Maven | [docs/03-maven.md](docs/03-maven.md): resolve through `todomvc`, deploy to it, resolve it back |
| 3. npm | [docs/04-npm.md](docs/04-npm.md): the same for npm, with a scoped package |
| 4. Images | [docs/05-images.md](docs/05-images.md): package the build output, base images through the linked proxy, push the app images |
| 5. Helm chart | [docs/06-helm-chart.md](docs/06-helm-chart.md): package and push the chart as OCI |
| 6. Pipeline | [docs/07-pipeline.md](docs/07-pipeline.md): the GitHub Actions workflows, tokens, robots, timings |
| 7. Flux deploy | [docs/08-flux-deploy.md](docs/08-flux-deploy.md): kind, offline trusted issuer, Flux and kubelet without secrets |

## Setup and run

From this directory:

`setup.py` rewrites the trusted issuers and the robots' claim rules on the
instance it targets. Without `HARBOR_URL` it targets the shared demo, so set it
first.

```bash
export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your own instance, always set
export GITHUB_REPO=<owner>/<repo>  # your fork; the CI robots trust only this repository
./setup.py                         # projects, links, trusted issuer, robots
# push a change under this directory to main, or: gh workflow run e2e-todomvc-publish.yml --ref main
# build the credential provider first, see docs/08-flux-deploy.md
kind create cluster --config deploy/kind/kind-config.yaml
kubectl apply -f deploy/kind/node-audience-rbac.yaml
./setup.py kind                    # trust this cluster
kubectl apply -f https://github.com/fluxcd/flux2/releases/download/v2.10.0/install.yaml
kubectl apply -f deploy/flux/
```

Run the flow against your own instance. The committed files name
`demo.container-registry.com`, the [shared public demo](../../docs/shared-demo.md);
change it as described under [Repository layout](#repository-layout).

## Cleanup

```bash
kind delete cluster --name todomvc
```

Then remove the three links of `todomvc` (**Projects → todomvc → Linked
Projects**; a project with links cannot be deleted), delete the project
`todomvc`, the trusted issuers `github-actions` and `kind-todomvc` and the
robots `todomvc-ci`, `todomvc-ci-pr` and `todomvc-k8s` in the portal. The proxy
projects `npmjs`, `maven-central` and `dockerhub` are shared with the
artifact-type examples.

## Repository layout

```
apps/todo-api/   Spring Boot backend: the Maven artifact, and the image that packages it
apps/todo-ui/    Vue 3 frontend: the npm package @todomvc/todo-ui, and the image that packages it
chart/todomvc/   Helm chart for both, pushed as OCI
deploy/flux/     Namespace, ServiceAccount, OCIRepository, HelmRelease
deploy/kind/     kind config and the kubelet credential provider
setup.py         The only provisioning step, idempotent (helpers in ../../lib)
docs/            The walkthrough, 01 to 08

../../.github/workflows/e2e-todomvc-*.yml, _e2e-todomvc-pipeline.yml   the pipeline
../../.github/actions/8gcr-token                                      the OIDC token action
```

To point this at your own instance, change `demo.container-registry.com` in
`apps/todo-api/pom.xml`, `apps/todo-api/.mvn/settings.xml`, `apps/todo-ui/.npmrc`,
`../../.github/workflows/_e2e-todomvc-pipeline.yml`, `chart/todomvc/values.yaml`,
`deploy/flux/` and `deploy/kind/`.

The transcripts in the docs ran against an 8gcr build with Linked Projects on
2026-12-01 and show the registry host as `harbor.example.com`; the output is
what the commands printed, trimmed. Lines quoted from GitHub Actions runs say
so where they appear.
