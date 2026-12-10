# @todomvc/todo-ui

Vue 3 TodoMVC frontend, adapted from the [official TodoMVC Vue example](https://github.com/tastejs/todomvc/tree/master/examples/vue).
`localStorage` persistence is replaced by a REST backend, and `vue-router` by a
plain `hashchange` listener.

It exists as demo scaffolding for the 8gcr examples: it installs its npm
packages from the `todomvc` project, which looks in its linked npmjs proxy for
anything it does not hold, and is itself published to the same project.

## API contract

Base URL comes from `VITE_API_BASE` (build time), default `http://localhost:8080`.

| Method   | Path                          | Body                            | Response      |
| -------- | ----------------------------- | ------------------------------- | ------------- |
| `GET`    | `/api/todos`                  |                                 | `Todo[]`      |
| `POST`   | `/api/todos`                  | `{"title": "..."}`              | `Todo`        |
| `PATCH`  | `/api/todos/{id}`             | `{"title"?, "completed"?}`      | `Todo`        |
| `DELETE` | `/api/todos/{id}`             |                                 | `204`         |
| `DELETE` | `/api/todos?completed=true`   |                                 | `204`         |

`Todo` is `{"id": 1, "title": "buy milk", "completed": false}`.
All calls live in `src/api.js`.

## Develop

```sh
npm install
npm run dev      # http://localhost:5173
npm run build    # -> dist/
npm run preview  # proxies /api to http://localhost:8080
```

## Registry

The committed `.npmrc` points every package, including the `@todomvc` scope,
at the private `todomvc` project and reads the credential from `HARBOR_AUTH`
(base64 of `jwt:<token>`); see [docs/04-npm.md](../../docs/04-npm.md). The
lockfile's `resolved` URLs name `registry.npmjs.org`, and npm rewrites them to
the configured registry.

The API base URL comes from `VITE_API_BASE` at build time. Unset (`npm run dev`)
it is `http://localhost:8080`; `.env.production` sets it empty for
`npm run build`, so the bundle calls `/api` on its own origin and nginx in the
image forwards that to `API_UPSTREAM`. `npm run preview` forwards `/api` to
`http://localhost:8080` (`vite.config.js`).
