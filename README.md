# AccuKnox QA Trainee – Wisecow practical assessment

This repository implements the Wisecow container/Kubernetes assignment and two Python objectives: Linux system health monitoring and HTTP(S) application health checking. The upstream application is [nyrahul/wisecow](https://github.com/nyrahul/wisecow), licensed under Apache-2.0. See `upstream/wisecow.sh` and `LICENSE`.

## Architecture and design decisions

```mermaid
flowchart LR
    User[Browser or health checker] -->|HTTPS 443| Service[Kubernetes ClusterIP Service]
    Service -->|TLS 8443| Pod1[Wisecow replica 1]
    Service -->|TLS 8443| Pod2[Wisecow replica 2]
    Secret[TLS Secret] --> Pod1
    Secret --> Pod2
    Git[Git push] --> CI[Unit tests and Docker build]
    CI --> Kind[Temporary kind cluster and TLS smoke tests]
    Kind --> GHCR[GHCR image by commit and digest]
    GHCR -->|Opt-in CD on main| K8s[Persistent Kubernetes cluster]
```

The original Bash script uses netcat and a FIFO. The container runs `app/server.py`, an explicitly modified transport layer that keeps the original `fortune` and `cowsay` behavior, returns valid HTTP responses, provides concurrent request handling, and exposes `/healthz` and `/readyz`. The upstream source is retained for attribution. Native TLS terminates at each application pod (no ingress controller required). The service is internal by default and can be accessed with port forwarding; a public production endpoint needs an external load balancer or ingress, DNS and a trusted certificate. For local QA, a short-lived self-signed certificate is generated on demand and explicitly trusted by the test client. No keys or credentials are tracked. The app runs as a non-root user, with a read-only container filesystem, dropped capabilities, resource requests/limits and readiness/liveness probes. The deployment uses two replicas and rolling updates.

## 1. Run locally with Docker

Prerequisites: Docker Engine/Desktop, Bash (Windows users: WSL2 Ubuntu or Git Bash with Docker access), curl, OpenSSL, Python 3.10+.

```bash
docker build -t wisecow:local .
docker run --rm -p 4499:4499 wisecow:local
```

In another terminal, run `curl --fail http://localhost:4499/` or open the URL in a browser. Stop the container with Ctrl+C. This is the local HTTP development mode only; Kubernetes always uses TLS.

## 2. Deploy locally to Kubernetes with TLS

Install `kubectl` and [kind](https://kind.sigs.k8s.io/docs/user/quick-start/). Docker must be running. From the repository root:

```bash
kind create cluster --name wisecow
kubectl config use-context kind-wisecow
docker build -t wisecow:local .
kind load docker-image wisecow:local --name wisecow
bash scripts/create_tls.sh
kubectl create namespace wisecow
kubectl -n wisecow create secret tls wisecow-tls --cert=.tls/tls.crt --key=.tls/tls.key
bash scripts/deploy.sh wisecow:local
kubectl -n wisecow get pods,svc
kubectl -n wisecow port-forward svc/wisecow 8443:443
```

Keep the port-forward terminal open. In a second terminal:

```bash
bash scripts/smoke_test.sh https://localhost:8443 .tls/tls.crt
python3 scripts/app_health.py https://localhost:8443/ --ca .tls/tls.crt --count 3 --interval 2
curl --cacert .tls/tls.crt https://localhost:8443/
```

The smoke test checks trusted TLS, liveness/readiness, rendered cow HTML, an invalid route (404), and rejection of plaintext HTTP on the TLS port. A browser may show a trust warning for the self-signed certificate. Use the verified curl command rather than disabling verification. For a real public endpoint, use a certificate from a trusted issuer for its DNS name, store it as `wisecow-tls`, and configure external routing. Rotate certificates before expiry and restart pods to reload updated certificates (`kubectl -n wisecow rollout restart deployment/wisecow`).

To clean up the local cluster: `kind delete cluster --name wisecow`.

## 3. GitHub Actions CI/CD

`.github/workflows/ci-cd.yml` runs on pushes, pull requests and manual runs. It runs Python tests, builds the image, deploys it into a temporary kind cluster, verifies TLS and app behavior, then pushes the tested image to GitHub Container Registry (GHCR) on non-PR events. It tags the image with the commit SHA and records the registry digest. This temporary cluster is deleted with the runner; it is integration-test evidence, not a persistent deployment.

### Publish and enable persistent continuous deployment

1. Create a **public** GitHub repository (the assessment's final access-control instruction says public, though an earlier line says private; confirm with the recruiter if necessary). Upload the project contents, including hidden `.github` files. Do not upload `.tls`, private keys, kubeconfigs or credentials.
2. In repository Settings → Actions, ensure workflows are enabled and the repository policy permits package writes. The workflow uses the built-in `GITHUB_TOKEN`; no personal token is needed for GHCR publishing. On the first successful run, visit the GHCR package settings and set the package visibility to public so the persistent cluster can pull it without a registry secret. If the package must remain private, configure a read-only registry pull secret separately.
3. For the optional persistent CD challenge, prepare a Kubernetes cluster reachable from GitHub-hosted runners (e.g., a managed cluster you control). A kind cluster running on your laptop is not directly reachable. Configure its `wisecow` namespace, a `wisecow-tls` secret with the appropriate certificate, and a dedicated namespace-scoped deployment identity. For a managed provider prefer short-lived OIDC credentials where supported. Do not use a cluster-admin kubeconfig. An administrator can apply `kubectl -n wisecow apply -f k8s/cd-role.yaml` and bind the role to the actual deployment identity using a namespace RoleBinding. The identity needs get on the named TLS secret and get/list/watch/create/patch on services and deployments, plus get/list/watch on pods and replicasets for rollout and diagnostics as appropriate.
4. Configure a GitHub environment named `production` with secret `KUBE_CONFIG_B64`, containing the base64-encoded restricted kubeconfig (with embedded CA and supported authentication). On Linux/WSL: `base64 -w0 path/to/restricted-kubeconfig` (copy directly into the secret, never into code or logs). Set repository Actions variable `ENABLE_CD` to `true`. Protect the main branch and restrict the production environment to main; consider required approval for deployments.
5. Push to `main` or run the workflow manually on `main`. The `deploy` job applies the service and updates the deployment with the exact tested image digest, then waits for rollout success. A persistent cluster with valid credentials is required; without opt-in the job is intentionally skipped.

If rollout fails, inspect `kubectl -n wisecow describe deployment wisecow`, `kubectl -n wisecow get events` and `kubectl -n wisecow logs -l app=wisecow`. After investigating, a cluster operator can use `kubectl -n wisecow rollout undo deployment/wisecow` if a previous revision exists.

## 4. Problem statement 2 – selected objectives

### Objective 1: System Health Monitoring

```bash
python3 scripts/system_health.py --cpu 80 --memory 80 --disk 80 --processes 500 --zombies 0 --log health.log
```

Samples CPU counters over an interval, computes memory utilization from MemAvailable, checks a chosen filesystem (default `/`), and reports visible process totals, running processes and zombies. Threshold violations log alerts; the process-count limit is configurable for the host. Run on Linux, not native Windows. Exit codes: 0 healthy, 1 threshold violation, 2 monitoring error. A scheduler such as cron may run this periodically. Example intentional alert: `python3 scripts/system_health.py --processes 0`.

### Objective 4: Application Health Checker

```bash
python3 scripts/app_health.py https://localhost:8443/ --ca .tls/tls.crt --count 5 --interval 2
python3 scripts/app_health.py https://localhost:8443/not-found --ca .tls/tls.crt
```

Reports UP for HTTP 2xx; redirects, 4xx/5xx, TLS errors, connection errors and timeouts are DOWN. It does not automatically follow redirects or disable TLS verification. It reports latency and sampled availability, not a guarantee of historical uptime. Exit 0 when all checks succeed, 1 if any check fails, 2 for invalid CLI input.

## 5. Tests and verification

```bash
python3 -m unittest discover -s tests -v
```

See [QA test plan](docs/QA_TEST_PLAN.md) and `docs/local-test-results.txt`. Local unit tests use a real loopback HTTP and TLS server, mock the fortune/cowsay commands where needed, and test system metric parsing. Docker/kind and persistent CD have not been executed in the preparation environment; the workflow and manual steps are supplied for you to execute and capture genuine evidence.

## 6. Submission

See [SUBMISSION_GUIDE.md](docs/SUBMISSION_GUIDE.md). Review the source, execute the workflow, verify the deployment, and submit your own public repository link. Follow any assessment rules on AI assistance and be ready to explain and demonstrate the implementation. No hiring result is guaranteed.
