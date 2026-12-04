# 5. Helm chart

[← 4. Images](05-images.md) · [6. Pipeline →](07-pipeline.md)

[`chart/todomvc`](../chart/todomvc) deploys both images: the API
and the UI, whose nginx forwards `/api` to the API service, so the browser
needs only the UI. Pods run as the ServiceAccount `todomvc`, whose token is
what pulls the images in [7. Flux deploy](08-flux-deploy.md).

## Version and appVersion

CI packages the chart with the run's version and the commit as `appVersion`.
The image tag defaults to `appVersion`, so a chart always deploys the images
built from the same commit:

```bash
VERSION=0.1.13      # CI: 0.1.<run_number>, see 6. Pipeline
helm package chart/todomvc --version "$VERSION" --app-version "$GITHUB_SHA"
```

The committed `appVersion` is `unset`, and rendering without a tag fails
instead of producing an image reference that does not exist:

```console
$ helm template t chart/todomvc
Error: execution error at (todomvc/templates/ui.yaml:18:20): no image tag: set image.tag, or package the chart with --app-version <commit>
```

## Push as OCI

The chart goes into the same project as the images:

```bash
printf '%s' "$TOKEN" | helm registry login $HOST -u jwt --password-stdin
helm push "todomvc-$VERSION.tgz" "oci://$HOST/todomvc/charts"
```

With the `publisher` token of [2. Maven](03-maven.md#build-and-deploy-keyless),
for `VERSION=0.1.3`:

```console
$ helm push todomvc-0.1.3.tgz oci://$HOST/todomvc/charts
Pushed: harbor.example.com/todomvc/charts/todomvc:0.1.3
```

The chart is `todomvc`'s own content, so `tags/list` returns its versions and
Flux can follow a `semver` range ([Concepts](01-concepts.md#tags-and-version-ranges)).

## Next

[6. Pipeline](07-pipeline.md)
