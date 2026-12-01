# syntax=docker/dockerfile:1

# CI sets this to the todomvc project, so base images come through its linked
# dockerhub proxy under the same URL as the app images.
ARG BASE_REGISTRY=docker.io/library

FROM ${BASE_REGISTRY}/eclipse-temurin:21-jre-alpine
RUN addgroup -S app && adduser -S -G app app
USER app
WORKDIR /app
# The jar from `mvn package`. Dependencies resolve once, in the Maven build with
# its registry token, so the image build needs no credential for packages.
COPY target/todo-api-*.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
