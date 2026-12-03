# 4. Images

[← 3. npm](04-npm.md) · [5. Helm chart →](06-helm-chart.md)

Both apps are packaged into container images. Their base images come through
`todomvc` from its linked `dockerhub` proxy, and the app images are pushed
into `todomvc`.

## Base images through the linked proxy

Both Dockerfiles take the base image registry from a build argument:

```dockerfile
ARG BASE_REGISTRY=docker.io/library
FROM ${BASE_REGISTRY}/eclipse-temurin:21-jre-alpine
```

CI sets `BASE_REGISTRY=demo.container-registry.com/todomvc/library`. A pull of
`todomvc/library/eclipse-temurin` misses in `todomvc` itself and is served by
the linked `dockerhub` proxy from Docker Hub. The default stays
`docker.io/library` so that a plain `docker build` works for someone without a
token: `todomvc` is private.

A pull through `todomvc` with a token that has a grant on `todomvc` only (here
the cluster's ServiceAccount token, see [7. Flux deploy](08-flux-deploy.md)),
and the same image straight from the private proxy with the same token:

```console
$ kubectl -n todomvc create token todomvc --audience $HOST \
    | crane auth login $HOST -u jwt --password-stdin
$ crane digest $HOST/todomvc/library/nginx:alpine
sha256:7fc0fb4af7bf006aeb31aea88069976060f8f0a0a86b667126742cc17f4e31ae
$ crane digest $HOST/dockerhub/library/nginx:alpine
Error: GET https://harbor.example.com/v2/dockerhub/library/nginx/manifests/alpine: UNAUTHORIZED: unauthorized to access repository: dockerhub/library/nginx, action: pull ...
```

The link is what grants access to Docker Hub content, and only through
`todomvc`.

## Build and push

The Dockerfiles package what the Maven and npm jobs built:

```dockerfile
# apps/todo-api/Dockerfile
FROM ${BASE_REGISTRY}/eclipse-temurin:21-jre-alpine
...
COPY target/todo-api-*.jar app.jar

# apps/todo-ui/Dockerfile
FROM ${BASE_REGISTRY}/nginx:alpine
...
COPY dist /usr/share/nginx/html
```

Dependencies resolve once, in the Maven and npm jobs, each with its own
token. `docker build` gets no credential beyond the `docker login` for base
images, and it never resolves a package. That also keeps each token's use
inside its 300 seconds: a Maven build inside `docker build` would hold one
token for the whole build.

The `images` job of [`_e2e-todomvc-pipeline.yml`](../../../.github/workflows/_e2e-todomvc-pipeline.yml),
shortened. It downloads the jar or `dist/` from the job that built it, logs in
before the build because the build pulls base images from the private
`todomvc`, and mints a fresh token for the push:

```yaml
- uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
  with:
    name: ${{ matrix.artifact }}          # todo-api-jar or todo-ui-dist
    path: end-to-end/todomvc-keyless-flux/apps/${{ matrix.app }}/${{ matrix.path }}
- id: auth
  uses: ./.github/actions/8gcr-token
  with:
    audience: ${{ env.REGISTRY }}
- name: Log in to the registry
  env:
    HARBOR_USERNAME: ${{ steps.auth.outputs.username }}
    HARBOR_PASSWORD: ${{ steps.auth.outputs.password }}
  run: printf '%s' "$HARBOR_PASSWORD" | docker login "$REGISTRY" -u "$HARBOR_USERNAME" --password-stdin
- uses: docker/setup-buildx-action@8d2750c68a42422c14e847fe6c8ac0403b4cbd6f # v3.12.0
- uses: docker/build-push-action@10e90e3645eae34f1e60eeb005ba3a3d33f178e8 # v6.19.2
  with:
    context: end-to-end/todomvc-keyless-flux/apps/${{ matrix.app }}
    load: true
    build-args: |
      BASE_REGISTRY=${{ env.OCI_PROJECT }}/library
    tags: |
      ${{ env.OCI_PROJECT }}/${{ matrix.app }}:${{ github.sha }}
      ${{ env.OCI_PROJECT }}/${{ matrix.app }}:${{ steps.version.outputs.version }}
- id: auth-publish
  uses: ./.github/actions/8gcr-token
  with:
    audience: ${{ env.REGISTRY }}
- name: Push
  if: inputs.publish
  env:
    HARBOR_PASSWORD: ${{ steps.auth-publish.outputs.password }}
    IMAGE: ${{ env.OCI_PROJECT }}/${{ matrix.app }}
  run: |
    printf '%s' "$HARBOR_PASSWORD" | docker login "$REGISTRY" -u jwt --password-stdin
    docker push --all-tags "$IMAGE"
```

The same build from a workstation, after `mvn clean package` (the `COPY`
glob expects one jar in `target/`) and `npm run build`,
with `docker login` done for a user that may push to `todomvc`:

```console
$ docker build -q --build-arg BASE_REGISTRY=$HOST/todomvc/library -t $HOST/todomvc/todo-api:0.0.1-local apps/todo-api
sha256:49449c6082d414c55ac12117281d693fc8883b5807afe88f62cc6c91d27f6c67
$ docker push $HOST/todomvc/todo-api:0.0.1-local
...
0.0.1-local: digest: sha256:49449c6082d414c55ac12117281d693fc8883b5807afe88f62cc6c91d27f6c67 size: 1812
```

## A note on misses

A pull that misses `todomvc`'s own content asks the linked proxies in lookup
order. That includes the existence check `docker push` makes before
uploading a new tag. Pushing `todomvc/todo-api:0.0.1-local` made core ask each
linked proxy, visible in its debug log:

```console
linked projects: proxy maven-central answered 404 for todomvc/todo-api, moving on
linked projects: proxy npmjs answered 404 for todomvc/todo-api, moving on
linked projects: proxy dockerhub answered 404 for todomvc/todo-api, moving on
```

Image names pushed to `todomvc` are therefore sent to Docker Hub once, as
`library/<name>`.

## Next

[5. Helm chart](06-helm-chart.md)
