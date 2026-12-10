# Maven: deploy to a hosted project, resolve through a proxy

**Level:** artifact type · **Artifact types:** Maven · **Keyless:** no (robot secret)

[← Example catalogue](../../README.md)

Two projects with one job each: `maven-central`, a read-only proxy cache of
Maven Central, and `example-maven`, a hosted project for your own artifacts.
See [docs/concepts.md](../../docs/concepts.md) for why the two are separate.

## Prerequisites

- 8gcr 2.16.1 or later with *Package Repositories* (an opt-in commercial feature of 8gcr) enabled, admin credentials
- Maven 3.9 with a JDK 17+, or Docker with `maven:3.9-eclipse-temurin-21` (the commands below ran with Maven 3.9.16 on JDK 18), Python 3.10+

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
  ok endpoint maven-central id=7 maven -> https://repo1.maven.org/maven2
  ok project maven-central (proxy cache of maven-central, public=true)
  ok project example-maven (hosted, public)

==> Robot that may publish to the hosted project
  ok robot robot$example-maven id=6, secret rotated and written to .robot.env (mode 600)
    resolve -> https://demo.container-registry.com/pkg/maven/maven-central
    publish -> https://demo.container-registry.com/pkg/maven/example-maven

==> Done
```

The sample's [`.mvn/settings.xml`](sample/.mvn/settings.xml) mirrors everything
to `${env.HARBOR_URL}/pkg/maven/maven-central` (`mirrorOf *,!example-hosted`) and
reads the deploy credentials from `HARBOR_ROBOT_USER` and `HARBOR_ROBOT_SECRET`;
[`pom.xml`](sample/pom.xml) deploys to `${env.HARBOR_URL}/pkg/maven/example-maven`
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
[INFO] Uploaded to example-hosted: https://demo.container-registry.com/pkg/maven/example-maven/com/example/hello/0.1.20261209214953/hello-0.1.20261209214953.pom (896 B at 62 B/s)
[INFO] Uploaded to example-hosted: https://demo.container-registry.com/pkg/maven/example-maven/com/example/hello/0.1.20261209214953/hello-0.1.20261209214953.jar (2.4 kB at 268 B/s)
[INFO] Uploaded to example-hosted: https://demo.container-registry.com/pkg/maven/example-maven/com/example/hello/maven-metadata.xml (406 B at 4.2 kB/s)
[INFO] BUILD SUCCESS
[INFO] Total time:  01:07 min
$ grep -rhoE '>[a-z0-9-]+=' ~/.m2/repository --include=_remote.repositories | sort | uniq -c
 323 >example-proxy=
```

All 323 files the build needed, plugins included, came through the proxy.

Read it back with an empty local repository, naming the hosted project
explicitly (both projects are public, no credential needed):

```console
$ mvn -B -s .mvn/settings.xml dependency:get -Dtransitive=false \
    -DremoteRepositories=example-hosted::default::$HARBOR_URL/pkg/maven/example-maven \
    -Dartifact=com.example:hello:0.1.20261209214953
[INFO] Downloaded from example-hosted: https://demo.container-registry.com/pkg/maven/example-maven/com/example/hello/0.1.20261209214953/hello-0.1.20261209214953.jar (2.4 kB at 4.8 kB/s)
[INFO] BUILD SUCCESS
```

A project that depends on your artifacts adds the hosted project as a
`<repository>` with the same id instead.

## Cleanup

Delete the project `example-maven` and the robot `example-maven` in the portal,
and `.robot.env` locally. `maven-central` is shared with other examples.
