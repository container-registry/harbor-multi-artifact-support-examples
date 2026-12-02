# 2. Maven

[← 1. Setup](02-setup.md) · [3. npm →](04-npm.md)

`apps/todo-api` resolves every dependency and plugin through the hosted
`todomvc-maven` project, which links the read-only `maven-central` proxy, and
deploys its jar to the same project.

## The client configuration

[`apps/todo-api/.mvn/settings.xml`](../apps/todo-api/.mvn/settings.xml):

```xml
<mirror>
  <id>8gcr-hosted</id>
  <mirrorOf>*</mirrorOf>
  <url>https://demo.container-registry.com/pkg/maven/todomvc-maven</url>
</mirror>
...
<server>
  <id>8gcr-hosted</id>
  <username>${env.HARBOR_USERNAME}</username>
  <password>${env.HARBOR_PASSWORD}</password>
</server>
```

and in [`pom.xml`](../apps/todo-api/pom.xml):

```xml
<distributionManagement>
  <repository>
    <id>8gcr-hosted</id>
    <url>${harbor.url}/pkg/maven/${harbor.maven.project}</url>
  </repository>
</distributionManagement>
```

- `mirrorOf *` rather than `central`: `central` covers the built-in
  repository for dependencies and plugins, but not repositories that
  third-party POMs declare themselves. The wildcard sends those through
  `todomvc-maven` too.
- `todomvc-maven` answers from what it holds and passes everything else to
  `maven-central` through the link, in one request. Your own artifacts and
  Central's come from the same URL, and your own win if both have a version.
- One id, `8gcr-hosted`, ties the mirror and `distributionManagement` to the
  `<server>` credentials.
- Reading needs no credential: both projects are public, and Maven only sends
  `<server>` credentials when challenged. That is why `docker build`, which has
  none, resolves through the same file.

A cold build with this configuration, the `RUN mvn ... package` step of the
`todo-api` image build from `apps/todo-api`, with no Maven credential (local
2.17 build). The base images come from the private `todomvc` project, so run
`docker login $HOST` first, or drop `--build-arg` to use Docker Hub:

```console
$ docker build --build-arg BASE_REGISTRY=$HOST/todomvc/library . | tee build.log
...
[INFO] BUILD SUCCESS
[INFO] Total time:  01:22 min
$ grep -c 'Downloaded from 8gcr-hosted' build.log
473
$ grep -c 'Downloaded from' build.log
473
```

Every resolved file came through `todomvc-maven`, none from Central directly.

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
  \"permissions\":[{\"kind\":\"project\",\"namespace\":\"todomvc-maven\",\"access\":$PUSH},
                   {\"kind\":\"project\",\"namespace\":\"todomvc-npm\",\"access\":$PUSH}]}" | jq .id)
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/trusted-issuers/$ISSUER_ID/claims" \
  -d "{\"rules\":[{\"robot_id\":$ROBOT_ID,\"claim_path\":\"sub\",\"value\":\"system:serviceaccount:todomvc:publisher\"}]}"
```

The robot create response carries no secret:
`{"id":5,"name":"robot$probe-publisher","secret":null}`. This block was rerun
as written afterwards and created the same claim for robot 6. It is removed again after the read-back, see
[Remove the temporary identity](#remove-the-temporary-identity).

The deploy, run against the demo (2.16, `/maven/` paths) before the move to
linked projects; the mechanism is the same on 2.17:

```console
$ export HARBOR_USERNAME=jwt HARBOR_PASSWORD="$(kubectl -n todomvc create token publisher --audience $HOST --duration 1h)"
$ mvn -B -q -s .mvn/settings.xml versions:set -DnewVersion=0.0.1-local -DgenerateBackupPoms=false
$ mvn -B -s .mvn/settings.xml deploy -DskipTests
...
[INFO] Uploaded to 8gcr-hosted: https://demo.container-registry.com/maven/todomvc-maven/com/containerregistry/todo/todo-api/0.0.1-local/todo-api-0.0.1-local.pom (2.0 kB at 285 B/s)
[INFO] Uploaded to 8gcr-hosted: https://demo.container-registry.com/maven/todomvc-maven/com/containerregistry/todo/todo-api/0.0.1-local/todo-api-0.0.1-local.jar (54 MB at 2.6 MB/s)
[INFO] Uploaded to 8gcr-hosted: https://demo.container-registry.com/maven/todomvc-maven/com/containerregistry/todo/todo-api/maven-metadata.xml (359 B at 3.7 kB/s)
[INFO] BUILD SUCCESS
```

Release versions are immutable, so CI sets one per run
(`0.1.<run_number>`, see [6. Pipeline](07-pipeline.md#versions)).

## What Harbor serves back

Harbor generates `maven-metadata.xml` from what it holds and serves checksums
it computes itself:

```console
$ curl -s $HARBOR_URL/pkg/maven/todomvc-maven/com/containerregistry/todo/todo-api/maven-metadata.xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
  <groupId>com.containerregistry.todo</groupId>
  <artifactId>todo-api</artifactId>
  <versioning>
    <latest>0.1.143851</latest>
    <release>0.1.143851</release>
    <versions>
      <version>0.1.143851</version>
    </versions>
    <lastUpdated>20261202090956</lastUpdated>
  </versioning>
</metadata>
$ U=$HARBOR_URL/pkg/maven/todomvc-maven/com/containerregistry/todo/todo-api/0.1.143851/todo-api-0.1.143851.pom
$ curl -s $U.sha1; echo; curl -s $U | shasum -a 1
40a814e64e49db55cb747ddc04c24a48e3db6a43
40a814e64e49db55cb747ddc04c24a48e3db6a43  -
```

## Resolve it back

The mirror already points at `todomvc-maven`, so a read-back needs no extra
repository. With an empty local repository (local 2.17 build):

```console
$ mvn -B -s .mvn/settings.xml dependency:get -Dtransitive=false \
    -Dartifact=com.containerregistry.todo:todo-api:0.1.143851
[INFO] Downloaded from 8gcr-hosted: http://localhost:8836/pkg/maven/todomvc-maven/com/containerregistry/todo/todo-api/0.1.143851/todo-api-0.1.143851.jar (54 MB at 210 MB/s)
[INFO] BUILD SUCCESS
```

The pipeline's `verify` job runs the same command after every publish. A
project that consumes the jar uses the same mirror.

### Remove the temporary identity

After the deploy and the read-back (and the npm publish in [3. npm](04-npm.md),
which uses the same identity). Deleting the robot also deletes its claim rule:

```bash
curl -su "admin:$HARBOR_PASS" -X DELETE "$API/robots/$ROBOT_ID"   # $ROBOT_ID from the setup block
kubectl -n todomvc delete sa publisher
```

Both temporary robots (5 and 6) were deleted this way; afterwards
`kind-todomvc` held only the claim of `todomvc-k8s`.

## The proxy cache fills less than it serves

Under load, Harbor 2.16.0 drops many proxy-cache writes. Fills run on a fixed
pool of 4 workers with a queue of 16, and a full queue drops the fill with a
warning. During one cold `npm ci` and one Maven build on the demo, when
`todomvc-npm` was still a proxy project, the core logged:

```console
$ kubectl -n <harbor> logs deploy/harbor-core --since=20m | grep -c 'queue is full'
964
$ kubectl -n <harbor> logs deploy/harbor-core | grep 'queue is full' | head -1
[WARNING] [/server/registry/pkgfill/pkgfill.go:70]: pkgfill: queue is full, dropping cache fill npm:todomvc-npm/vue@3.5.41
```

The client still gets its file, streamed from upstream, so builds succeed. A
dropped fill only means the next request goes upstream again, which is why
repeat Maven builds stay slow ([timings](07-pipeline.md#timings)).

## Next

[3. npm](04-npm.md)
