# Concepts

[← Example catalogue](../README.md)

The ideas every example builds on. Measurements and the full reasoning for one
concrete layout are in the end-to-end example's
[concepts page](../end-to-end/todomvc-keyless-flux/docs/01-concepts.md).

## Hosted, proxy cache, linked projects

| Kind | Created with | Holds | Publishing |
|---|---|---|---|
| Hosted | a plain project | what you push | yes |
| Proxy cache | `registry_id` of a registry endpoint (npmjs.org, Maven Central, Docker Hub, Homebrew, ...) | what clients pulled from upstream | no |

Any project can also link other projects; see [Linked projects](#linked-projects).

### Hosted

A plain project. With *Package Repositories* enabled the same project serves
OCI images, Helm charts, npm and Maven; no package-type setting is needed.

### Proxy cache

Bound at creation to a registry endpoint. A miss is fetched from upstream,
streamed to the client and stored. The binding cannot be changed later.

Keep proxy caches read-only. v2.16.0 still accepts
`proxy_cache_allow_push: "true"` to publish into a proxy project, but 8gcr
change #658 removes it in the next release. Publish to a hosted project and
point clients at both:

| Client | Resolve from the proxy | Publish to the hosted project |
|---|---|---|
| npm | `registry=` | a scope, `@scope:registry=` |
| Maven | `<mirror>` with `mirrorOf *,!<hosted id>` | `distributionManagement` |

### Linked projects

Beta, part of *Linked Projects*, an opt-in commercial feature of 8gcr 2.17. A
project links other projects in rank order with
`POST /api/v2.0/projects/<project>/linked-projects`
(`{"linked_project_name": "dockerhub", "rank": 1}`). A pull resolves in this
order:

1. the project's own content,
2. its linked projects by rank, and for a linked proxy cache also its upstream.

Lookups also follow the links of linked projects. Two limits under
*Administration -> Configuration -> System Settings* bound them: the lookup limit (projects one
lookup may walk, default 25) and the depth limit (links one lookup may follow).
`GET /api/v2.0/projects/<project>/linked-projects/lookup` shows the resulting
order.

Pushes land in the project itself. Authorization is checked against the
project named in the pull, so one pull grant covers everything it links.
Creating a link needs the linked-project permission on both projects, so the
linked project's admin agrees to every link.

Limits:

- **OCI only.** Lookup is wired into the `/v2/` manifest, blob and tag routes.
  npm and Maven requests do not consult linked projects, even though the API
  accepts a package proxy as a link.
- **`tags/list` shows stored tags only.** It includes tags held in linked
  projects, but for a linked proxy cache only those already cached, so a
  version range (Flux `semver`, `crane ls`) does not see upstream tags nobody
  pulled yet. Pulling such content by tag still works.

## Keyless: trusted issuers and secretless robots

A *trusted issuer* tells Harbor to accept JWTs from an OIDC issuer for one
audience. Use the registry host as the audience, so a token minted for anything
else is useless here.

- **Online:** Harbor fetches the discovery document and follows key rotation.
  For issuers it can reach, such as GitHub Actions.
- **Offline:** the issuer URL and the JWKS are stored in Harbor. For issuers
  it cannot reach, such as a Kubernetes API server.

A *federated robot* is linked to a trusted issuer and has no secret. *Claim
rules* map a token to it: every rule must match a claim in the token, and the
robot with the most matching rules wins. A token that matches none is
anonymous.

Clients send the token as the HTTP Basic password; the username is ignored
(`jwt` by convention). That works unchanged for docker, helm, npm (`_auth`),
Maven (`<server>`), Flux (ServiceAccount token auth) and the kubelet (a KEP-4412
credential provider).

The [end-to-end example](../end-to-end/todomvc-keyless-flux/README.md) uses this
for GitHub Actions and for a Kubernetes cluster. The artifact-type examples use
robot secrets to stay self-contained.

## Package paths

v2.16.0 serves packages under `/npm/<project>/`, `/maven/<project>/` and
`/homebrew/<project>/`. Later builds move them to `/pkg/<format>/<project>/`
and answer 404 on the old prefixes.
