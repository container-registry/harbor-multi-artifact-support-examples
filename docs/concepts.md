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

*Linked Projects* is not a third kind. Any project can link other projects,
and a pull from it then also looks in them.

### Hosted

A plain project. The same project serves OCI images, Helm charts, npm and
Maven; no package-type setting is needed.

### Proxy cache

Bound at creation to a registry endpoint. A miss is fetched from upstream,
streamed to the client and stored. The binding cannot be changed later.

Keep proxy caches read-only and publish to a hosted project. v2.16.0 still
accepts `proxy_cache_allow_push: "true"` to publish into a proxy project; 8gcr
change #658 removes it in the next release.

### Linked projects

An opt-in commercial feature of 8gcr, available from 2.16.1. A project links other projects in a
*lookup order* that its admin sets. A pull from the project resolves in this
order:

1. the project's own content,
2. each linked project in lookup order, and for a proxy cache also its upstream.

This holds for OCI images and Helm charts, and for npm and Maven: one project
URL serves what you publish and, through linked proxies, everything you depend
on. When a version exists in two projects, the lookup order decides.

- **Pushes stay in the project.** A push or publish never lands in a linked
  project, and nothing pushed to the project may point at linked content.
- **One grant.** Pull on the project is enough to pull linked content through
  it, also from a private linked project. A private project can link a public
  one; a public project cannot link a private one.
- **`tags/list` merges own and cached tags.** It lists the project's own tags
  plus the tags its linked projects hold; a linked proxy contributes only what
  it has cached and is never asked upstream for a tag list. A version range
  (Flux `semver`, `crane ls`) therefore sees everything you push to the
  project, but not tags that exist only upstream.
- **A miss asks the linked proxies' upstreams**, in lookup order, including the
  existence check `docker push` makes before uploading a new tag.
- Proxy cache projects cannot link other projects. A project with links in or
  out cannot be deleted; unlink first.
- A lookup walks at most 25 projects and follows at most 3 links. Both limits
  are System Settings: `linked_projects_max_lookup` and
  `linked_projects_max_depth`.

The API is `/api/v2.0/projects/{project}/linked-projects` (list, link, reorder,
unlink) and `.../linked-projects/lookup` (the resolved order). In the portal
it is the **Linked Projects** tab of a project.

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
`/homebrew/<project>/`. 2.16.1 and later serve them under
`/pkg/<format>/<project>/` and answer 404 on the old prefixes. 2.16.1 also
renames the feature from *Multi-Format Artifacts*
(`enable_commercial_multi_format_artifacts`) to *Package Repositories*
(`enable_commercial_package_repositories`).
