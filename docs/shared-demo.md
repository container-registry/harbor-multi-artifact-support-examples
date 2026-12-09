# The shared demo

`https://demo.container-registry.com` runs 8gcr 2.16.1 with Package
Repositories, Linked Projects and Federated Robot Accounts enabled. The
screenshots and transcripts of the npm, Maven, Helm and Homebrew examples were
taken there, and for those examples you can log in and look at the projects
they create. The transcripts of the OCI images and end-to-end examples come
from another 8gcr build and show the host as `harbor.example.com`.

It is a shared public instance: every account is an admin, so anyone can
change or delete its projects, trusted issuers and robots. Run the examples
against your own 8gcr instance; every setup script takes `HARBOR_URL`.

The demo is reset every Sunday at 03:17 UTC, which deletes every project,
trusted issuer and robot. This repository's CI reads from the demo: the
artifact-type checks use the public `npmjs` and `maven-central` proxy projects,
and the end-to-end pipeline uses `todomvc` and the `todomvc-ci` and
`todomvc-ci-pr` robots. After a reset, run the end-to-end example's `setup.py`
against the demo once; it creates all of them.
