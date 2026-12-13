# Submission guide (Windows laptop / WSL2)

1. Install Docker Desktop with WSL2 integration, Git, Python, kubectl and kind. Enable WSL2 Ubuntu if needed. Use the Ubuntu shell for the commands in README; open the project folder there.
2. Run the unit tests and the local Docker/Kubernetes setup from README. Keep the port-forward active and run the TLS smoke test. Capture genuine terminal screenshots of the outputs.
3. Create an empty public GitHub repository (suggested name `accuknox-qa-assessment`). If recruiter resolves the privacy contradiction in favor of private, grant the reviewer the requested access instead. Use GitHub's authenticated sign-in or credential helper, not a token pasted in code.
4. In the extracted project directory run:

```bash
git init -b main
git add .
git commit -m "Implement Wisecow Kubernetes TLS deployment and QA scripts"
git remote add origin https://github.com/YOUR_USERNAME/accuknox-qa-assessment.git
git push -u origin main
```

5. Open your repository → Actions → Wisecow CI-CD. Confirm test, build, cluster smoke test and GHCR publish are green. Fix any environment failures before submission. For real continuous deployment, follow the persistent cluster configuration in README; otherwise explicitly state it is configured but not executed.
6. Save actual evidence if desired under `docs/evidence/` (do not include credentials). Recommended: successful Actions run, `kubectl get pods,svc`, `curl --cacert ...` response, monitoring healthy and deliberate threshold alert, app health UP and DOWN, and persistent rollout if performed.
7. Submit your repository URL to the recruiter. Do not submit this zip as a replacement for the GitHub URL if a repository is required. Disclose AI assistance where required.

## Interview preparation

- Why replace the netcat/FIFO transport? Valid HTTP framing, concurrent clients, reliable health probes and native TLS while preserving fortune/cowsay behavior.
- How does traffic reach a pod? A Service selects pods by label and maps TCP 443 to the named HTTPS container port 8443.
- What is the difference between readiness and liveness? Readiness controls service endpoint membership; liveness detects a stuck or dead process and allows restart.
- How does TLS work? The certificate/key are mounted from a Kubernetes TLS Secret, the server encrypts traffic and the client verifies certificate trust and hostname. Self-signed is suitable only for explicit local trust, not general public browser trust.
- Why use an image digest? The deployment references the exact image tested and pushed, avoiding mutable tags.
- How is CI different from CD? CI tests/builds/pushes and validates in a temporary cluster; CD deploys the tested artifact to a persistent cluster after successful CI.
- How does CPU utilization work? Difference of active versus total ticks across two /proc/stat snapshots.
- Why use MemAvailable? It estimates memory available to new processes, avoiding treating reclaimable caches as fully occupied.
- What does the health checker report? HTTP 2xx is up; other statuses, timeouts, connection and TLS failures are down. It measures sampled availability over its run.
