# Troubleshooting

## Local

| Symptom | Cause | Fix |
|---|---|---|
| `Virtualenv missing` | `.venv` not created | `scripts/local-setup.sh` |
| Tests fail after `apply-scenario.sh build-failure` | Expected. The seeded defect is in `app/pricing.py`. | `scripts/reset-scenario.sh` |
| `Refusing: working tree has uncommitted changes` | Scripts need a clean tree | Commit or stash your changes |
| `Refusing: branch ... already exists` | Earlier scenario branch still present | `scripts/reset-scenario.sh` |
| `KEPT demo/...` from reset | The branch has commits beyond the seeded one | Review the branch by hand. The script does not delete work it did not create. |
| `docker: command not found` | Docker missing | `scripts/local-build.sh` exits 2. Use CI or install Docker. |
| Uvicorn startup lines are plain text | uvicorn prints its own startup lines | Request logs are JSON. Startup lines are not. |

## Manifests

| Symptom | Cause | Fix |
|---|---|---|
| `FAIL: missing: path: /ready` | Readiness probe path changed, usually by the deployment-failure scenario | Restore `/ready`. Do not disable the probe. |
| `FAIL: namespace not in allowlist` | Overlay targets a namespace outside the two demo namespaces | Fix the overlay |
| `install-demo-namespace.sh` refuses | Missing `--context`, bad namespace, or a production-looking context | Pass the explicit demo context and one allowed namespace |

## Harness

| Symptom | Cause | Fix |
|---|---|---|
| `Please ensure that the api access credentials are correct` on a Git connector | Token expired or revoked | Replace the token in the Harness secret, then run the connector test |
| `Invalid Docker Registry credentials` | Registry password (the Git token) rejected | Replace the secret, then run the connector test |
| Connector test passes but the pipeline cannot clone | Repo not in the connector scope, or the delegate cannot reach GitHub | Check the repo name and delegate network path |
