# 3. npm

[← 2. Maven](03-maven.md) · [4. Images →](05-images.md)

`apps/todo-ui` installs every package from `todomvc` and publishes itself as
`@todomvc/todo-ui` to the same project. `todomvc` serves its own packages
first and everything else from its linked `npmjs` proxy.

## The client configuration

[`apps/todo-ui/.npmrc`](../apps/todo-ui/.npmrc):

```ini
registry=https://demo.container-registry.com/pkg/npm/todomvc/
//demo.container-registry.com/pkg/npm/todomvc/:_auth=${HARBOR_AUTH}
```

One registry covers both directions: installs, the `@todomvc` scope and
`npm publish` all go to `todomvc`. A consumer of the package uses the same two
lines and needs no scope mapping.

`todomvc` is private, so the file names the credential, never its value. npm
expands `${HARBOR_AUTH}` from the environment; set it to base64 of
`jwt:<token>`. Harbor also accepts the bare token as `_authToken` (Bearer);
`_auth` sends the same HTTP Basic credential as Maven, docker and helm. A robot
*secret* works only as Basic.

```bash
export HARBOR_AUTH="$(printf 'jwt:%s' "$TOKEN" | base64 | tr -d '\n')"
```

Without it the registry refuses the request:

```console
$ unset HARBOR_AUTH; npm view @todomvc/todo-ui version
npm error code E401
npm error Incorrect or missing password.
...
```

The lockfile keeps `resolved` URLs on `registry.npmjs.org`; npm rewrites them
to the configured registry, so `npm ci` fetches every tarball from `todomvc`.

## Build

```bash
npm ci
npm run build      # dist/, with VITE_API_BASE empty from .env.production
```

`dist/` is what both the package and the `todo-ui` image ship
([4. Images](05-images.md)).

## Publish, keyless

In CI `$TOKEN` is the GitHub OIDC token ([6. Pipeline](07-pipeline.md)). This
run used the token of the temporary `publisher` ServiceAccount described in
[2. Maven](03-maven.md#build-and-deploy-keyless), whose robot has push on
`todomvc`.

```console
$ export HARBOR_AUTH="$(printf 'jwt:%s' "$(kubectl -n todomvc create token publisher --audience $HOST)" | base64 | tr -d '\n')"
$ npm version 0.0.2-local --no-git-tag-version
$ npm publish --loglevel http
npm notice Publishing to https://harbor.example.com/pkg/npm/todomvc/ with tag latest and default access
npm http fetch PUT 201 https://harbor.example.com/pkg/npm/todomvc/@todomvc%2ftodo-ui 171ms
+ @todomvc/todo-ui@0.0.2-local
```

Run `npm run build` first: `files` in `package.json` is `["dist", "README.md"]`
and `dist` is not in git, so a publish without it ships an empty package at a
version you cannot reuse. Published versions are immutable.

## Resolve it back

The committed `.npmrc` and a pull token:

```console
$ npm view @todomvc/todo-ui@0.0.2-local name version dist.tarball
name = '@todomvc/todo-ui'
version = '0.0.2-local'
dist.tarball = 'https://harbor.example.com/pkg/npm/todomvc/@todomvc%2ftodo-ui/-/todo-ui-0.0.2-local.tgz'
```

The pipeline's `verify` job runs the same command after every publish. In a
consuming project, `npm install @todomvc/todo-ui vue` resolves both from
`todomvc`: the scoped package from its own content, `vue` through `npmjs`.

## Next

[4. Images](05-images.md)
