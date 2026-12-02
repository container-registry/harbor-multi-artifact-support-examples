# Maven: deploy to a hosted project, resolve through a proxy

**Level:** artifact type · **Artifact types:** Maven · **Keyless:** no (robot secret)

[← Example catalogue](../../README.md)

Two projects with one job each: `maven-central`, a read-only proxy cache of
Maven Central, and `example-maven`, a hosted project for your own artifacts.
See [docs/concepts.md](../../docs/concepts.md) for why the two are separate.

## Prerequisites

- 8gcr 2.16 with *Package Repositories* (an opt-in commercial feature of 8gcr) enabled, admin credentials
- Maven 3.9 with a JDK 17+, or Docker (the commands below ran in `maven:3.9-eclipse-temurin-21`), Python 3.10+
- On 8gcr builds newer than v2.16.0, package paths are `/pkg/maven/` instead of `/maven/`: edit `settings.xml` and `pom.xml`, and run `setup.py` with `PKG_ROOT=/pkg`.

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
  ok endpoint maven-central id=2 maven -> https://repo1.maven.org/maven2
  ok project maven-central (proxy cache of maven-central, public=true)
  ok project example-maven (hosted, public)

==> Robot that may publish to the hosted project
  ok robot robot$example-maven id=8, secret rotated and written to .robot.env (mode 600)
    resolve -> https://demo.container-registry.com/maven/maven-central
    publish -> https://demo.container-registry.com/maven/example-maven

==> Done
```

The sample's [`.mvn/settings.xml`](sample/.mvn/settings.xml) mirrors everything
to `${env.HARBOR_URL}/maven/maven-central` (`mirrorOf *,!example-hosted`) and
reads the deploy credentials from `HARBOR_ROBOT_USER` and `HARBOR_ROBOT_SECRET`;
[`pom.xml`](sample/pom.xml) deploys to `${env.HARBOR_URL}/maven/example-maven`
under the id `example-hosted`. `mirrorOf *` rather than `central` also catches repositories
that third-party POMs declare. The hosted project is deliberately not a
resolution source: a build that does not consume your own artifacts would ask
it first for every dependency and get a 404 each time.

## Run

Deploy, from `sample/`, with a cold local repository. Release versions are
immutable, so each run sets a new one; `versions:set` edits `pom.xml`, so
restore it afterwards with `git checkout -- pom.xml`:

```console
$ set -a; . ../.robot.env; set +a
$ mvn -B -q -s .mvn/settings.xml versions:set -DnewVersion="0.1.$(date +%Y%m%d%H%M%S)" -DgenerateBackupPoms=false
$ mvn -B -s .mvn/settings.xml deploy
...
[INFO] Uploaded to example-hosted: https://demo.container-registry.com/maven/example-maven/com/example/hello/0.1.20261120161140/hello-0.1.20261120161140.pom (892 B at 87 B/s)
[INFO] Uploaded to example-hosted: https://demo.container-registry.com/maven/example-maven/com/example/hello/0.1.20261120161140/hello-0.1.20261120161140.jar (2.4 kB at 245 B/s)
[INFO] Uploaded to example-hosted: https://demo.container-registry.com/maven/example-maven/com/example/hello/maven-metadata.xml (406 B at 5.6 kB/s)
[INFO] BUILD SUCCESS
[INFO] Total time:  01:00 min
$ grep -rhoE '>[a-z0-9-]+=' ~/.m2/repository --include=_remote.repositories | sort | uniq -c
 321 >example-proxy=
```

All 321 files the build needed, plugins included, came through the proxy.

Read it back with an empty local repository, naming the hosted project
explicitly (both projects are public, no credential needed):

```console
$ mvn -B -s .mvn/settings.xml dependency:get -Dtransitive=false \
    -DremoteRepositories=example-hosted::default::$HARBOR_URL/maven/example-maven \
    -Dartifact=com.example:hello:0.1.20261120161140
[INFO] Downloaded from example-hosted: https://demo.container-registry.com/maven/example-maven/com/example/hello/0.1.20261120161140/hello-0.1.20261120161140.pom (892 B at 2.0 kB/s)
[INFO] Downloaded from example-hosted: https://demo.container-registry.com/maven/example-maven/com/example/hello/0.1.20261120161140/hello-0.1.20261120161140.jar (2.4 kB at 3.8 kB/s)
[INFO] BUILD SUCCESS
```

A project that depends on your artifacts adds the hosted project as a
`<repository>` with the same id instead.

## One URL through a linked project (8gcr 2.17)

With *Linked Projects* on, `setup.py` also makes `example-maven` link
`maven-central`, and a read of `example-maven` falls through to the proxy for
anything the project does not hold. One URL then serves resolution, deployment
and read-back: the mirror reads from it, and `distributionManagement` in
`pom.xml` deploys to it.

```console
$ ./setup.py
...
  ok project example-maven (hosted, public)
  ok example-maven links maven-central at rank 1
  ok example-maven lookup order: example-maven -> maven-central
...
    resolve and publish -> https://harbor.example.com/pkg/maven/example-maven
```

In `.mvn/settings.xml`, give the mirror the id `example-hosted`, `mirrorOf`
`*`, and the `example-maven` URL, and point `distributionManagement` at the
same URL. Maven sends the server entry's credentials on reads only when
challenged, so public reads stay anonymous.
Measured on a local 2.17 build, with a cold local repository:

```console
$ mvn -B -s .mvn/settings.xml deploy
[INFO] Uploaded to example-hosted: http://localhost:8836/pkg/maven/example-maven/com/example/hello/0.1.20261202143457/hello-0.1.20261202143457.jar (2.4 kB at 3.5 kB/s)
[INFO] BUILD SUCCESS
$ grep -rhoE '>[a-z0-9-]+=' ~/.m2/repository --include=_remote.repositories | cut -d- -f1-2 | sort | uniq -c
    295 >example-hosted
$ mvn -B -s .mvn/settings.xml dependency:get -Dtransitive=false -Dartifact=com.example:hello:0.1.20261202143457   # empty local repository
[INFO] Downloaded from example-hosted: http://localhost:8836/pkg/maven/example-maven/com/example/hello/0.1.20261202143457/hello-0.1.20261202143457.jar (2.4 kB at 22 kB/s)
[INFO] BUILD SUCCESS
```

All 295 files the build needed came through `example-maven`, and the
read-back needs no `-DremoteRepositories`.

## Cleanup

Delete the project `example-maven` and the robot `example-maven` in the portal,
and `.robot.env` locally. `maven-central` is shared with other examples.
