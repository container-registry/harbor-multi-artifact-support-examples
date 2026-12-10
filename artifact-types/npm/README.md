# npm: publish to a hosted project, resolve through a proxy

**Level:** artifact type · **Artifact types:** npm · **Keyless:** no (robot secret)

[← Example catalogue](../../README.md)

Two projects with one job each: `npmjs`, a read-only proxy cache of npmjs.org,
and `example-npm`, a hosted project for your own packages. The sample package
is scoped (`@example/hello`), so one `.npmrc` routes the scope to the hosted
project and everything else to the proxy. See
[docs/concepts.md](../../docs/concepts.md) for why the two are separate.

## Prerequisites

- 8gcr 2.16.1 or later with *Package Repositories* (an opt-in commercial feature of 8gcr) enabled, admin credentials
- Node 18+ with npm, Python 3.10+

## Setup

The transcripts on this page ran against the [shared demo](../../docs/shared-demo.md),
`https://demo.container-registry.com`; against your own instance the host in
the output is yours. Every command takes the host from `HARBOR_URL`.

```console
$ export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your instance
$ HOST=${HARBOR_URL#https://}
$ ./setup.py
==> Target: https://demo.container-registry.com
  ok authenticated

==> Proxy and hosted project
  ok endpoint npmjs id=8 npm -> https://registry.npmjs.org
  ok project npmjs (proxy cache of npmjs, public=true)
  ok project example-npm (hosted, public)

==> Robot that may publish to the hosted project
  ok robot robot$example-npm id=4, secret rotated and written to .robot.env (mode 600)
    resolve -> https://demo.container-registry.com/pkg/npm/npmjs/
    publish -> https://demo.container-registry.com/pkg/npm/example-npm/

==> Done
```

[`sample/.npmrc`](sample/.npmrc) reads the host from the environment; npm
expands `${HARBOR_URL}`:

```ini
registry=${HARBOR_URL}/pkg/npm/npmjs/
@example:registry=${HARBOR_URL}/pkg/npm/example-npm/
```

## Run

Publish. Harbor accepts a robot secret only as HTTP Basic, so it goes into
`_auth`; `_authToken` (Bearer) works for federated tokens, not for secrets.
The credential goes into a user config, not the tracked `.npmrc`:

```console
$ set -a; . ./.robot.env; set +a
$ export NPM_CONFIG_USERCONFIG="$(mktemp)"
$ printf '//%s/pkg/npm/example-npm/:_auth=%s\n' "$HOST" \
    "$(printf '%s:%s' "$HARBOR_ROBOT_USER" "$HARBOR_ROBOT_SECRET" | base64 | tr -d '\n')" > "$NPM_CONFIG_USERCONFIG"
$ cd sample
$ npm version "0.1.$(date +%Y%m%d%H%M%S)" --no-git-tag-version   # versions are immutable
v0.1.20261209214536
$ npm publish --loglevel http
npm notice Publishing to https://demo.container-registry.com/pkg/npm/example-npm/ with tag latest and default access
npm http fetch PUT 201 https://demo.container-registry.com/pkg/npm/example-npm/@example%2fhello 8111ms
+ @example/hello@0.1.20261209214536
```

Install it from a new project with the same `.npmrc` and no credential (both
projects are public). `left-pad` stands in for any public dependency:

```console
$ cd "$(mktemp -d)" && cp <repo>/artifact-types/npm/sample/.npmrc . && npm init -y
$ npm install @example/hello@0.1.20261209214536 left-pad --loglevel http
npm http fetch GET 200 https://demo.container-registry.com/pkg/npm/example-npm/@example%2fhello 94ms (cache miss)
npm http fetch GET 200 https://demo.container-registry.com/pkg/npm/npmjs/left-pad 271ms (cache miss)
added 2 packages in 2s
$ node -e "console.log(require('@example/hello')('8gcr'))"
hello, 8gcr
```

Republishing an existing version with different content is refused:

```console
npm error 409 Conflict - PUT https://demo.container-registry.com/pkg/npm/example-npm/@example%2fhello - immutable: version 0.1.20261209214536 already exists with different payload
```

## Cleanup

Delete the project `example-npm` and the robot `example-npm` in the portal, and
`.robot.env` locally. `npmjs` is shared with other examples.
