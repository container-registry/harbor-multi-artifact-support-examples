# 2. Maven

[← 1. Setup](02-setup.md) · [3. npm →](04-npm.md)

`apps/todo-api` resolves every dependency and plugin from `todomvc` and
deploys its jar to the same project. `todomvc` serves its own artifacts first
and everything else from its linked `maven-central` proxy.

## The client configuration

[`apps/todo-api/.mvn/settings.xml`](../apps/todo-api/.mvn/settings.xml):

```xml
<mirror>
  <id>8gcr</id>
  <mirrorOf>*</mirrorOf>
  <url>https://demo.container-registry.com/pkg/maven/todomvc</url>
</mirror>
...
<server>
  <id>8gcr</id>
  <username>${env.HARBOR_USERNAME}</username>
  <password>${env.HARBOR_PASSWORD}</password>
</server>
```

and in [`pom.xml`](../apps/todo-api/pom.xml):

```xml
<distributionManagement>
  <repository>
    <id>8gcr</id>
    <url>${harbor.url}/pkg/maven/${harbor.maven.project}</url>
  </repository>
</distributionManagement>
```

- `mirrorOf *` rather than `central`: `central` covers the built-in
  repository for dependencies and plugins, but not repositories that
  third-party POMs declare themselves. The wildcard sends those to `todomvc`
  too.
- One id, `8gcr`, ties the mirror and `distributionManagement` to the same
  `<server>` credential. `todomvc` is private, so Maven authenticates for
  reads as well as for the deploy.
- There is one resolution source. Which project answers a request is the
  lookup order of `todomvc`, not a list of repositories in the client, so
  Maven makes one request per file.

## Build and deploy, keyless

The token is the password, user `jwt`. In CI that is the GitHub OIDC token
([6. Pipeline](07-pipeline.md)). To show the same mechanism from a workstation,
this run used a token of a ServiceAccount `publisher` in the kind cluster of
[7. Flux deploy](08-flux-deploy.md), which the setup script does not create.
It was set up for this run and removed afterwards:

```bash
kubectl -n todomvc create sa publisher
ISSUER_ID=$(curl -su "admin:$HARBOR_PASS" "$API/trusted-issuers?q=name%3Dkind-todomvc" | jq '.[0].id')
PUSH='[{"resource":"repository","action":"push"},{"resource":"repository","action":"pull"},
       {"resource":"artifact","action":"read"},{"resource":"tag","action":"create"}]'
ROBOT_ID=$(curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/robots" -d "{
  \"name\":\"probe-publisher\",\"level\":\"system\",\"duration\":-1,\"trusted_issuer_id\":$ISSUER_ID,
  \"permissions\":[{\"kind\":\"project\",\"namespace\":\"todomvc\",\"access\":$PUSH}]}" | jq .id)
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/trusted-issuers/$ISSUER_ID/claims" \
  -d "{\"rules\":[{\"robot_id\":$ROBOT_ID,\"claim_path\":\"sub\",\"value\":\"system:serviceaccount:todomvc:publisher\"}]}"
```

The robot create response carries no secret:
`{"id":4,"name":"robot$probe-publisher","trusted_issuer_id":2,...}`.

The build and deploy, inside `maven:3.9-eclipse-temurin-21`:

```console
$ export HARBOR_USERNAME=jwt HARBOR_PASSWORD="$(kubectl -n todomvc create token publisher --audience $HOST --duration 1h)"
$ mvn -B -q -s .mvn/settings.xml versions:set -DnewVersion=0.0.2-local -DgenerateBackupPoms=false
$ mvn -B -s .mvn/settings.xml deploy -DskipTests
...
[INFO] Uploaded to 8gcr: https://harbor.example.com/pkg/maven/todomvc/com/containerregistry/todo/todo-api/0.0.2-local/todo-api-0.0.2-local.pom (2.0 kB at 4.1 kB/s)
[INFO] Uploaded to 8gcr: https://harbor.example.com/pkg/maven/todomvc/com/containerregistry/todo/todo-api/0.0.2-local/todo-api-0.0.2-local.jar (54 MB at 27 MB/s)
[INFO] Uploaded to 8gcr: https://harbor.example.com/pkg/maven/todomvc/com/containerregistry/todo/todo-api/maven-metadata.xml (396 B at 11 kB/s)
[INFO] BUILD SUCCESS
```

Release versions are immutable, so CI sets one per run
(`0.1.<run_number>`, see [6. Pipeline](07-pipeline.md#versions)).

## What Harbor serves back

Harbor generates `maven-metadata.xml` from what it holds and serves checksums
it computes itself:

```console
$ curl -s -u "admin:$HARBOR_PASS" $HARBOR_URL/pkg/maven/todomvc/com/containerregistry/todo/todo-api/maven-metadata.xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
  <groupId>com.containerregistry.todo</groupId>
  <artifactId>todo-api</artifactId>
  <versioning>
    <latest>0.0.2-local</latest>
    <release>0.0.2-local</release>
    <versions>
      <version>0.0.1-local</version>
      <version>0.0.2-local</version>
    </versions>
    <lastUpdated>20261201114649</lastUpdated>
  </versioning>
</metadata>
$ U=$HARBOR_URL/pkg/maven/todomvc/com/containerregistry/todo/todo-api/0.0.2-local/todo-api-0.0.2-local.pom
$ curl -s -u "admin:$HARBOR_PASS" $U.sha1; echo; curl -s -u "admin:$HARBOR_PASS" $U | shasum -a 1
966cf2d527beac178968fb453db8ec690f144122
966cf2d527beac178968fb453db8ec690f144122  -
```

`0.0.1-local` is an earlier deploy of the same build with an admin
credential; the read-back below fetches it.

## Resolve it back

The committed settings, unchanged, and an empty local repository: the mirror
that serves the build's dependencies also serves the published jar, because
`todomvc` looks in its own content first.

```console
$ mvn -B -s .mvn/settings.xml -Dmaven.repo.local="$(mktemp -d)" dependency:get -Dtransitive=false \
    -Dartifact=com.containerregistry.todo:todo-api:0.0.1-local
...
[INFO] Downloaded from 8gcr: https://harbor.example.com/pkg/maven/todomvc/com/containerregistry/todo/todo-api/0.0.1-local/todo-api-0.0.1-local.pom (2.0 kB at 4.2 kB/s)
[INFO] Downloaded from 8gcr: https://harbor.example.com/pkg/maven/todomvc/com/containerregistry/todo/todo-api/0.0.1-local/todo-api-0.0.1-local.jar (54 MB at 50 MB/s)
[INFO] BUILD SUCCESS
```

The pipeline's `verify` job runs the same command after every publish. A
project that consumes the jar uses the same `settings.xml`; it needs no extra
`<repository>`.

### Remove the temporary identity

After the deploy and the read-back (and the npm publish in [3. npm](04-npm.md),
which uses the same identity). Deleting the robot also deletes its claim rule:

```bash
curl -su "admin:$HARBOR_PASS" -X DELETE "$API/robots/$ROBOT_ID"   # $ROBOT_ID from the setup block
kubectl -n todomvc delete sa publisher
```

## Next

[3. npm](04-npm.md)
