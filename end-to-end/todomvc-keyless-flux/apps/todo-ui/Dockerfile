# syntax=docker/dockerfile:1

# CI sets this to the todomvc project, so base images come through its linked
# dockerhub proxy under the same URL as the app images.
ARG BASE_REGISTRY=docker.io/library

FROM ${BASE_REGISTRY}/nginx:alpine
# The nginx image renders /etc/nginx/templates/*.template with envsubst at start.
ENV API_UPSTREAM=http://todo-api:8080
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
# dist/ from `npm ci && npm run build`. Packages resolve once, in the npm build
# with its registry token, so the image build needs no credential for packages.
COPY dist /usr/share/nginx/html
EXPOSE 80
