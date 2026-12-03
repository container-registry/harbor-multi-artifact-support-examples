# 6. Pipeline

[← 5. Helm chart](06-helm-chart.md) · [7. Flux deploy →](08-flux-deploy.md)

One reusable workflow, [`_e2e-todomvc-pipeline.yml`](../../../.github/workflows/_e2e-todomvc-pipeline.yml),
runs steps 2 to 5 from two entry points:

| Entry point | Trigger | `publish` | Token becomes |
|---|---|---|---|
| [`e2e-todomvc-build.yml`](../../../.github/workflows/e2e-todomvc-build.yml) | `pull_request` | false | `todomvc-ci-pr`, pull only |
| [`e2e-todomvc-publish.yml`](../../../.github/workflows/e2e-todomvc-publish.yml) | push to `main` that changes the example, `lib/` or `.github/`, and `workflow_dispatch` of `main` | true | `todomvc-ci`, push and pull |

```
maven   resolve through todomvc, verify, deploy the jar to todomvc
npm     install through todomvc, build, publish @todomvc/todo-ui to todomvc
images  after maven and npm, for todo-api and todo-ui: package the jar or dist/,
        base images through todomvc, push to todomvc
chart   after images: helm package, push to todomvc/charts
verify  after all four: pull images and chart, npm view, mvn dependency:get (publish only)
```

Every job talks to one project, `todomvc`, and the pipeline has one
registry setting per client: `OCI_PROJECT`, `NPM_REGISTRY` and
`MAVEN_REPOSITORY` all point at it.

## Who may push

Both entry points grant `id-token: write`. The boundary that matters is in
Harbor's claim rules ([1. Setup](02-setup.md#secretless-robots-and-claim-rules)):
only a token whose `ref` is `refs/heads/main` maps to the robot that can push,
and a `pull_request` token maps to the one that can only pull, whatever the
pull request's build code does with it. `e2e-todomvc-publish.yml` also skips its job on any
ref but `main`. Pull requests from forks get no OIDC token from GitHub, so
their runs fail at the auth step.

## The token

[`.github/actions/8gcr-token`](../../../.github/actions/8gcr-token/action.yml) asks
GitHub for an OIDC token with the registry host as audience, masks it, and
returns it as the password. There is no exchange step: Harbor validates the
token itself. The action logs the claims that matter:

```console
token for aud=demo.container-registry.com event_name=pull_request ref=refs/pull/12/merge, valid 300s
```

**The token is valid for 300 seconds.** The first run of this pipeline minted
one token at the start of the Maven job and used it for `mvn deploy` seven
minutes later; the deploy failed with
`status code: 401, reason phrase: Unauthorized (401)`.

`todomvc` is private, so reads need a token too. Every step that talks to the
registry mints its own token right before it runs: setting the version,
the Maven build, the deploy, the npm install, the publish, the image login and
the push. How each client takes the token:

```bash
printf '%s' "$TOKEN" | docker login $HOST -u jwt --password-stdin
printf '%s' "$TOKEN" | helm registry login $HOST -u jwt --password-stdin
export HARBOR_AUTH="$(printf 'jwt:%s' "$TOKEN" | base64 | tr -d '\n')"     # read by the committed .npmrc
HARBOR_USERNAME=jwt HARBOR_PASSWORD="$TOKEN" mvn -s .mvn/settings.xml deploy
```

The image builds hold no token for package resolution at all: they package
the jar and `dist/` that the Maven and npm jobs uploaded as workflow artifacts
([4. Images](05-images.md#build-and-push)).

## Versions

Each publishing job computes its version, `0.1.<run_number>` with
`-rc<attempt>` on a rerun, with
[`.github/actions/version`](../../../.github/actions/version/action.yml). Release
versions are immutable, and "Re-run failed jobs" does not rerun jobs that
succeeded, so a shared version job would hand a rerun the old value. `verify`
reads each job's version from its outputs.

## Pull requests can read, not push

On a pull request the same jobs run with `publish: false`. The token resolves
to `todomvc-ci-pr`, which may pull from `todomvc`. That is enough to resolve
Maven and npm dependencies and base images through it, so the builds succeed. Each image job then tries to
push with a fresh token and expects to be refused. From a run on
[PR #12](https://github.com/container-registry/harbor-multi-artifact-support-examples/pull/12):

```console
token for aud=demo.container-registry.com event_name=pull_request ref=refs/pull/12/merge, valid 300s
error from registry: unauthorized to access repository: todomvc/todo-api, action: push: unauthorized to access repository: todomvc/todo-api, action: push
```

## Read back

After a publish, `verify` reads everything back on a clean runner, with the
committed client configuration and a pull of each artifact from `todomvc`.
It first logs in as shown under [The token](#the-token): `docker login`,
`helm registry login` and the `HARBOR_AUTH` export.

```bash
docker pull "$OCI_PROJECT/todo-api:$GITHUB_SHA"      # and todo-ui
helm show chart "oci://$OCI_PROJECT/charts/todomvc" --version "$CHART_VERSION"
npm view "@todomvc/todo-ui@$NPM_VERSION" name version dist.tarball
mvn -s .mvn/settings.xml -Dmaven.repo.local="$(mktemp -d)" dependency:get -Dtransitive=false \
  -Dartifact="com.containerregistry.todo:todo-api:$MAVEN_VERSION"
```

The same reads from a workstation are in [2. Maven](03-maven.md#resolve-it-back),
[3. npm](04-npm.md#resolve-it-back) and [5. Helm chart](06-helm-chart.md#push-as-oci).

## Running it against your own fork

1. Run `./setup.py` against your own instance, with
   `HARBOR_URL=https://harbor.example.com` and `GITHUB_REPO=<owner>/<repo>`.
   On a shared instance it would rewrite the claim rules of `todomvc-ci` and
   `todomvc-ci-pr` to your fork, and the original repository's CI would stop
   matching.
2. Change `demo.container-registry.com` in the files listed in the
   [README](../README.md#repository-layout).
3. Push a change under `end-to-end/todomvc-keyless-flux/` to `main`, or run
   `gh workflow run e2e-todomvc-publish.yml --ref main`. The publish workflow
   is path-filtered and does not run for unrelated pushes.

## Next

[7. Flux deploy](08-flux-deploy.md)
