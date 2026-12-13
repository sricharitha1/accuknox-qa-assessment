# QA test plan

Scope: Wisecow functionality, secure transport, service and rollout, and two monitoring scripts. The local tests validate code paths; the Docker/Kubernetes tests must run in an actual cluster.

| ID | Scenario | Expected | Evidence/status at preparation |
|---|---|---|---|
| SYS-01 | CPU delta and guest accounting | Correct percent; no double count | Local unit pass |
| SYS-02 | Invalid sample | Error | Local unit pass |
| SYS-03 | Memory fixture | 75% used | Local unit pass |
| SYS-04 | Process states | Count total/running/zombie | Local unit pass |
| SYS-05 | Threshold boundary and exceedance | Equality no alert; greater alert | Local unit pass |
| APP-01 | 200/204 response | UP | Local HTTP pass |
| APP-02 | 302/404/500 | DOWN, actual status | Local HTTP pass |
| APP-03 | Unavailable TCP endpoint | DOWN | Local HTTP pass |
| APP-04 | Slow HTTP response | DOWN on timeout | Local HTTP pass |
| WEB-01 | HTML-sensitive cow text | Safely escaped | Local unit pass (mock) |
| TLS-01 | Untrusted certificate | DOWN | Local TLS pass |
| TLS-02 | Trusted certificate and valid routes | UP | Local TLS pass (render mocked) |
| TLS-03 | Invalid route and unavailable dependency | 404 and 503 | Local TLS pass |
| K8S-01 | Docker build with real fortune/cowsay | Image built | Pending CI |
| K8S-02 | Two replicas and Service | Rollout succeeds and ready | Pending CI |
| K8S-03 | Real HTTPS app through Service | Cow HTML, readiness and liveness | Pending CI |
| K8S-04 | Plaintext to TLS port | Rejected | Pending CI |
| CI-01 | Push a commit | Tests, build, image push | Pending GitHub run |
| CD-01 | Main push with CD enabled | Tested digest deployed, rollout ready | Pending persistent cluster |

Additional exploratory checks: temporarily stop the port-forward to verify DOWN; delete a pod and observe its replacement; compare image digest in registry and deployment; try an expired or wrong-host certificate in a separate test cluster. Performance testing is not required by this problem statement, but you may add a controlled load test to your own local deployment and report measured latency/error rate. Do not claim performance results without executing them.
