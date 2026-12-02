# 1. Setup

[← Concepts](01-concepts.md) · [2. Maven →](03-maven.md)

[`setup.py`](../setup.py) is the only provisioning
step. It is idempotent and checks every existing object against what it would
create, so it is safe to rerun.

## Requirements

Transcripts and `HOST` are explained under [Run the setup script](#run-the-setup-script).

8gcr 2.17 with *Package Repositories*, *Linked Projects* and *Federated Robot
Accounts* enabled, all opt-in commercial features of 8gcr:

```console
$ curl -s -u "admin:$HARBOR_PASS" $HARBOR_URL/api/v2.0/features \
    | jq -r '.features[] | select(.section=="commercial" and .enabled) | .key'
enable_commercial_federated_robot_accounts
enable_commercial_linked_projects
enable_commercial_package_repositories
```

## Run the setup script

Run it against your own instance. On a shared one it would rewrite the claim
rules of `todomvc-ci` and `todomvc-ci-pr` to your repository. The transcripts
on these pages ran against the [shared demo](../../../docs/shared-demo.md),
`https://demo.container-registry.com`; with your own instance the host in the
output is yours. Commands use `HARBOR_URL` and `HOST=${HARBOR_URL#https://}`.

```console
$ export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your instance
$ HOST=${HARBOR_URL#https://}
$ export API=$HARBOR_URL/api/v2.0      # used by the curl examples below
$ ./setup.py

==> Target: http://localhost:8836 (audience: localhost:8836)
  ok authenticated

==> Registry endpoints (upstreams to cache from)
  ok endpoint npmjs id=91 npm -> https://registry.npmjs.org
  ok endpoint maven-central id=92 maven -> https://repo1.maven.org/maven2
  ok endpoint dockerhub id=94 docker-hub -> https://hub.docker.com

==> Proxy-cache projects (read-only)
  ok project npmjs (proxy cache of npmjs, public=true)
  ok project maven-central (proxy cache of maven-central, public=true)
  ok project dockerhub (proxy cache of dockerhub, public=false)

==> Hosted projects and their links
  ok project todomvc-npm (hosted, public)
  ok todomvc-npm links npmjs at rank 1
  ok todomvc-npm lookup order: todomvc-npm -> npmjs
  ok project todomvc-maven (hosted, public)
  ok todomvc-maven links maven-central at rank 1
  ok todomvc-maven lookup order: todomvc-maven -> maven-central
  ok project todomvc (hosted, private)
  ok todomvc links dockerhub at rank 1
  ok todomvc lookup order: todomvc -> dockerhub

==> Trusted issuer: GitHub Actions OIDC
  ok trusted issuer github-actions id=1 https://token.actions.githubusercontent.com, audience localhost:8836, online (follows key rotation)

==> Secretless robots for CI
  ok robot robot$todomvc-ci id=244 <- repository = container-registry/harbor-multi-artifact-support-examples, ref = refs/heads/main
  ok robot robot$todomvc-ci-pr id=245 <- repository = container-registry/harbor-multi-artifact-support-examples, event_name = pull_request

==> Done
    images, chart -> localhost:8836/todomvc/{todo-api,todo-ui,charts/todomvc}
    base images   -> localhost:8836/todomvc/library/<image> (linked dockerhub)
    npm           -> http://localhost:8836/pkg/npm/todomvc-npm/ (linked npmjs)
    Maven         -> http://localhost:8836/pkg/maven/todomvc-maven (linked maven-central)
    CI auth       -> GitHub OIDC token, audience localhost:8836, repository container-registry/harbor-multi-artifact-support-examples
```

This ran against a local 2.17 build; the demo still runs 2.16. For your own
fork, set `GITHUB_REPO=<owner>/<repo>` first. A rerun reconciles links, robot
permissions and claim rules.

![Projects](images/portal-projects.png)

## What the script does, as API calls

The script is the reference; these are the calls it makes, for reading.

### Endpoints and proxy-cache projects

`registry_id` can only be set when the project is created.

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/registries" \
  -d '{"name":"npmjs","type":"npm","url":"https://registry.npmjs.org"}'
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects" \
  -d '{"project_name":"npmjs","registry_id":1,"metadata":{"public":"true"}}'
```

The endpoint type list in the portal (**Administration → Registries → New
Endpoint**) does not offer npm or Maven on the demo, because it comes from
`GET /replication/adapters`, which is filtered for replication. `POST
/registries` accepts `npm`, `maven` and the other package types regardless.

### Hosted projects

A plain project. npm and Maven publishing into it works without any
package-type setting.

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects" \
  -d '{"project_name":"todomvc-npm","metadata":{"public":"true"}}'
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects/todomvc-npm/linked-projects" \
  -d '{"linked_project_name":"npmjs","rank":1}'
```

`todomvc-maven` is the same with `maven-central`. The link is what lets one
URL serve your own packages and the upstream's; the next section has the API.

### The linked project

`todomvc` is a plain private project. Links are added by project name, with a
rank; an omitted rank appends. Linking needs the linked-project permission on
both projects:

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects" \
  -d '{"project_name":"todomvc","metadata":{"public":"false"}}'
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects/todomvc/linked-projects" \
  -d '{"linked_project_name":"dockerhub","rank":1}'
```

```console
$ curl -s -u "admin:$HARBOR_PASS" "$API/projects/todomvc/linked-projects" | jq -c '.[]'
{"linked_project_id":184,"linked_project_name":"dockerhub","project_id":189,"project_name":"todomvc","proxy":true,"rank":1,...}
$ curl -s -u "admin:$HARBOR_PASS" "$API/projects/todomvc/linked-projects/lookup" | jq -c '[.[].project_name]'
["todomvc","dockerhub"]
```

The portal shows the same under **Projects → todomvc → Linked Projects**.

### Trusted issuer

`audience` is required and immutable; issuer plus audience identifies the
trusted issuer. Online validation fetches GitHub's discovery document and
follows its key rotation.

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/trusted-issuers" \
  -d "{\"name\":\"github-actions\",\"audience\":\"$HOST\",\"offline_validation\":false,
       \"openid_config_url\":\"https://token.actions.githubusercontent.com/.well-known/openid-configuration\"}"
```

The Kubernetes trusted issuer is created by `setup.py kind`, see
[7. Flux deploy](08-flux-deploy.md#trust-the-cluster-in-harbor).

### Secretless robots and claim rules

A robot created with `trusted_issuer_id` has no secret. A token becomes the
robot whose claim rules it satisfies; when several match, the robot with the
most matching rules wins. Here the two CI robots never overlap:

| Robot | Claim rules | Token from a pull request | Token from `main` | Token from any other branch |
|---|---|---|---|---|
| `todomvc-ci` (push) | `repository`, `ref = refs/heads/main` | no match (`ref` is `refs/pull/<n>/merge`) | match | no match |
| `todomvc-ci-pr` (pull) | `repository`, `event_name = pull_request` | match | no match | no match |

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/trusted-issuers/1/claims" \
  -d '{"rules":[{"robot_id":2,"claim_path":"repository","value":"container-registry/harbor-multi-artifact-support-examples"},
                {"robot_id":2,"claim_path":"event_name","value":"pull_request"}]}'
```

Two robots on one trusted issuer cannot have identical claim sets, and `aud`
and `iss` are rejected as claim rules because they belong to the issuer.

![Robot accounts](images/portal-robots.png)

## Check it

```console
$ curl -s -o /dev/null -w '%{http_code} %{content_type}\n' $HARBOR_URL/pkg/npm/todomvc-npm/vue
200 application/json
$ curl -s -o /dev/null -w '%{http_code} %{content_type}\n' \
    $HARBOR_URL/pkg/maven/todomvc-maven/junit/junit/4.13.2/junit-4.13.2.pom
200 text/xml
$ crane manifest $HOST/todomvc/library/nginx:alpine
Error: fetching manifest ...: UNAUTHORIZED: unauthorized to access repository: todomvc/library/nginx, action: pull
```

The last one is correct: `todomvc` is private. A JSON or XML answer is the
success signal for the package URLs; an HTML answer means the path did not
reach the package handler.

## Next

[2. Maven](03-maven.md)
