# The shared demo

`https://demo.container-registry.com` runs 8gcr 2.16. The screenshots and
transcripts of the npm, Maven, Helm and Homebrew examples were taken there, and
for those examples you can log in and look at the projects they create. The
OCI images and end-to-end examples use Linked Projects, which the demo does
not run; their transcripts come from an 8gcr build with Linked Projects and
show the host as `harbor.example.com`.

It is a shared public instance: every account is an admin, so anyone can
change or delete its projects, trusted issuers and robots. Run the examples
against your own 8gcr instance; every setup script takes `HARBOR_URL`.
