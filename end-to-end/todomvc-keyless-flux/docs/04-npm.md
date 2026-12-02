# 3. npm

[← 2. Maven](03-maven.md) · [4. Images →](05-images.md)

`apps/todo-ui` installs every package through the hosted `todomvc-npm`
project, which links the read-only `npmjs` proxy, and publishes itself as
`@todomvc/todo-ui` to the same project.

## The client configuration

[`apps/todo-ui/.npmrc`](../apps/todo-ui/.npmrc):

```ini
registry=https://demo.container-registry.com/pkg/npm/todomvc-npm/
```

One line covers both directions. `todomvc-npm` answers from what it holds and
passes every other name to `npmjs` through the link, and `npm publish` goes to
the same project. A consumer of the package uses the same line.

A name that `todomvc-npm` does not hold falls through to npmjs.org, your own
scope included. Publish every `@todomvc` package before anything depends on
it, or a package of the same name on npmjs.org could be installed instead.

The lockfile keeps `resolved` URLs on `registry.npmjs.org`; npm rewrites those
to the configured registry. From a clean cache (local 2.17 build):

```console
$ rm -rf node_modules && npm cache clean --force
$ npm ci --loglevel http 2>&1 | grep -oE 'fetch GET [0-9]+ http://[^/]+/pkg/npm/[^/]+/' | sort | uniq -c
  38 fetch GET 200 http://localhost:8836/pkg/npm/todomvc-npm/
```

Every request went to `todomvc-npm`.

## Publish, keyless

Harbor reads HTTP Basic from `_auth`; `_authToken` (Bearer) is not accepted.
The credential belongs to the hosted project only, and in a user config, not in
the tracked `.npmrc`. npm merges both:

```bash
TOKEN="$HARBOR_PASSWORD"                      # the token minted in 2. Maven, or the CI token
export NPM_CONFIG_USERCONFIG="$(mktemp)"      # or your ~/.npmrc
echo "//$HOST/pkg/npm/todomvc-npm/:_auth=$(printf 'jwt:%s' "$TOKEN" | base64 | tr -d '\n')" > "$NPM_CONFIG_USERCONFIG"
```

```console
$ NPM_CONFIG_USERCONFIG=<file with admin credentials> npm whoami --registry $HARBOR_URL/pkg/npm/todomvc-npm/
admin
```

In CI `$TOKEN` is the GitHub OIDC token ([6. Pipeline](07-pipeline.md)). This
run used the token of the temporary `publisher` ServiceAccount described in
[2. Maven](03-maven.md#build-and-deploy-keyless), whose robot also had push on
`todomvc-npm`. (That run appended the credential to the project `.npmrc` and
restored the file afterwards; the user config above is the safer place.) It
ran against the demo (2.16, `/npm/` paths) before the move to linked projects:

```console
$ npm run build
✓ built in 379ms
$ npm version 0.0.1-local --no-git-tag-version
$ npm publish --loglevel http
npm notice Publishing to https://demo.container-registry.com/npm/todomvc-npm/ with tag latest and default access
npm http fetch PUT 201 https://demo.container-registry.com/npm/todomvc-npm/@todomvc%2ftodo-ui 7146ms
+ @todomvc/todo-ui@0.0.1-local
```

Run `npm run build` first: `files` in `package.json` is `["dist", "README.md"]`
and `dist` is not in git, so a publish without it ships an empty package at a
version you cannot reuse. Published versions are immutable:

```console
$ npm publish        # 0.0.1-local again, different package.json
npm error code E409
npm error 409 Conflict - PUT https://demo.container-registry.com/npm/todomvc-npm/@todomvc%2ftodo-ui - immutable: version 0.0.1-local already exists with different payload
```

## Resolve it back

A new project with only the committed `.npmrc` and no credential (both projects
are public; local 2.17 build):

```console
$ npm init -y && npm install @todomvc/todo-ui@0.1.144033 vue@3 --loglevel http
npm http fetch GET 200 http://localhost:8836/pkg/npm/todomvc-npm/@todomvc%2ftodo-ui 15ms (cache miss)
npm http fetch GET 200 http://localhost:8836/pkg/npm/todomvc-npm/vue 227ms (cache miss)
npm http fetch GET 200 http://localhost:8836/pkg/npm/todomvc-npm/@todomvc%2ftodo-ui/-/todo-ui-0.1.144033.tgz 490ms (cache miss)
npm http fetch GET 200 http://localhost:8836/pkg/npm/todomvc-npm/vue/-/vue-3.5.46.tgz 843ms (cache miss)
added 26 packages in 3s
$ ls node_modules/@todomvc/todo-ui/dist
assets
index.html
```

Both came through `todomvc-npm`: the scoped package from the project itself,
`vue` through its link to `npmjs`.

## Next

[4. Images](05-images.md)
