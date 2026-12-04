# 1. Setup

[← Concepts](01-concepts.md) · [2. Maven →](03-maven.md)

[`setup.py`](../setup.py) is the only provisioning
step. It is idempotent and checks every existing object against what it would
create, so it is safe to rerun.

## Requirements

8gcr 2.16.1 or later with *Linked Projects*, *Package Repositories* and
*Federated Robot Accounts* enabled, all opt-in commercial features of 8gcr.
`setup.py` checks them first:

```console
$ curl -s -u "admin:$HARBOR_PASS" $HARBOR_URL/api/v2.0/features \
    | jq -r '.features[] | select(.section=="commercial" and .enabled) | .key' \
    | grep -E 'linked|package|federated'
enable_commercial_federated_robot_accounts
enable_commercial_linked_projects
enable_commercial_package_repositories
```

## Run the setup script

Run it against your own instance. On a shared one it would rewrite the claim
rules of `todomvc-ci` and `todomvc-ci-pr` to your repository. The transcripts
on these pages ran against an 8gcr build with Linked Projects; the host is
shown as `harbor.example.com`. Commands use `HARBOR_URL` and
`HOST=${HARBOR_URL#https://}`.

```console
$ export HARBOR_URL=https://harbor.example.com HARBOR_PASS=...   # your instance
$ HOST=${HARBOR_URL#https://}
$ export API=$HARBOR_URL/api/v2.0      # used by the curl examples below
$ ./setup.py

==> Target: https://harbor.example.com (audience: harbor.example.com)
  ok authenticated

==> Features
  ok features enabled: enable_commercial_linked_projects, enable_commercial_package_repositories, enable_commercial_federated_robot_accounts

==> Registry endpoints (upstreams to cache from)
  ok endpoint maven-central id=2 maven -> https://repo1.maven.org/maven2
  ok endpoint npmjs id=1 npm -> https://registry.npmjs.org
  ok endpoint dockerhub id=3 docker-hub -> https://hub.docker.com

==> Proxy-cache projects (read-only)
  ok project maven-central (proxy cache of maven-central, public=true)
  ok project npmjs (proxy cache of npmjs, public=true)
  ok project dockerhub (proxy cache of dockerhub, public=false)

==> The project and its linked projects
  ok project todomvc (hosted, private)
  ok todomvc lookup order: todomvc -> maven-central -> npmjs -> dockerhub

==> Trusted issuer: GitHub Actions OIDC
  ok trusted issuer github-actions id=1 https://token.actions.githubusercontent.com, audience harbor.example.com, online (follows key rotation)

==> Secretless robots for CI
  ok robot robot$todomvc-ci id=1 <- repository = container-registry/harbor-multi-artifact-support-examples, ref = refs/heads/main
  ok robot robot$todomvc-ci-pr id=2 <- repository = container-registry/harbor-multi-artifact-support-examples, event_name = pull_request

==> Done
    Maven         -> https://harbor.example.com/pkg/maven/todomvc (mirror and deploy)
    npm           -> https://harbor.example.com/pkg/npm/todomvc/ (registry and publish)
    images, chart -> harbor.example.com/todomvc/{todo-api,todo-ui,charts/todomvc}
    base images   -> harbor.example.com/todomvc/library/<image>
    CI auth       -> GitHub OIDC token, audience harbor.example.com, repository container-registry/harbor-multi-artifact-support-examples
```

A first run took 9 s, a rerun 6 s. For your own fork, set
`GITHUB_REPO=<owner>/<repo>` first. A rerun reconciles the lookup order, robot
permissions and claim rules, and stops if `todomvc` links anything else.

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
Endpoint**) comes from `GET /replication/adapters`, which is filtered for
replication, so it may not offer npm or Maven. `POST /registries` accepts
`npm`, `maven` and the other package types regardless.

### The project and its linked projects

`todomvc` is a plain private project. Links are added by name, with the rank
that sets the lookup order:

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects" \
  -d '{"project_name":"todomvc","metadata":{"public":"false"}}'
for p in maven-central npmjs dockerhub; do
  curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects/todomvc/linked-projects" \
    -d "{\"linked_project_name\":\"$p\"}"     # an omitted rank appends
done
```

```console
$ curl -s -u "admin:$HARBOR_PASS" "$API/projects/todomvc/linked-projects" | jq -c '.[] | {rank, linked_project_name, proxy}'
{"rank":1,"linked_project_name":"maven-central","proxy":true}
{"rank":2,"linked_project_name":"npmjs","proxy":true}
{"rank":3,"linked_project_name":"dockerhub","proxy":true}
$ curl -s -u "admin:$HARBOR_PASS" "$API/projects/todomvc/linked-projects/lookup" | jq -c '.[] | .path'
["todomvc"]
["todomvc","maven-central"]
["todomvc","npmjs"]
["todomvc","dockerhub"]
```

`PUT .../linked-projects/<linked project id>` with `{"rank": n}` moves a link;
the others shift. Linking the private `dockerhub` needs project admin on both
projects; the admin account has it. A proxy cache cannot link anything itself:

```console
$ curl -s -u "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/projects/npmjs/linked-projects" \
    -d '{"linked_project_name":"dockerhub"}'
{"errors":[{"code":"BAD_REQUEST","message":"proxy cache project npmjs cannot link other projects"}]}
```

### Trusted issuer

`audience` is required and immutable; issuer plus audience identifies the
trusted issuer. The issuer must equal the token's `iss` claim exactly. Online
validation fetches the discovery document under the issuer URL and follows
GitHub's key rotation. `POST $API/trusted-issuers/validate` runs the same
checks without saving.

```bash
curl -su "admin:$HARBOR_PASS" -H 'Content-Type: application/json' -X POST "$API/trusted-issuers" \
  -d "{\"name\":\"github-actions\",\"audience\":\"$HOST\",\"offline_validation\":false,
       \"issuer\":\"https://token.actions.githubusercontent.com\"}"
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

`todomvc` is private, so without a credential every path answers 401:

```console
$ curl -s -o /dev/null -w '%{http_code} %{content_type}\n' $HARBOR_URL/pkg/npm/todomvc/vue
401 application/json; charset=utf-8
$ curl -s -o /dev/null -w '%{http_code} %{content_type}\n' \
    $HARBOR_URL/pkg/maven/todomvc/junit/junit/4.13.2/junit-4.13.2.pom
401 application/json; charset=utf-8
$ crane manifest $HOST/todomvc/library/nginx:alpine
Error: fetching manifest ...: UNAUTHORIZED: unauthorized to access repository: todomvc/library/nginx, action: pull
```

With `-u "admin:$HARBOR_PASS"` the first two answer `200 application/json`
and `200 text/xml`, served from the linked `npmjs` and `maven-central`
proxies. Success is a 200 with a JSON or XML body; a 401 means the credential
is missing, and an HTML answer means the path did not reach the package
handler.

## Next

[2. Maven](03-maven.md)
