# Week 4 — Policy-as-Code & CI/CD Hardening: Findings

## What was built

A GitHub Actions workflow (`.github/workflows/ci.yaml`) with two parallel jobs,
running on every push and pull request:

1. **`trivy-scan`** — builds the `detector` image and scans it with Trivy,
   failing the build on any CRITICAL or HIGH severity CVE with an available
   fix (`--ignore-unfixed` so the pipeline isn't blocked by vulnerabilities
   nobody can patch yet).
2. **`opa-policy-check`** — validates every manifest under `detector/k8s/`
   against a set of OPA/Rego policies using `conftest`, failing the build on
   any policy violation.

## Policies written (`policies/*.rego`)

| Policy | Blocks |
|---|---|
| `no-privileged.rego` | Containers running with `privileged: true` |
| `require-resource-limits.rego` | Containers missing CPU/memory limits |
| `disallow-latest-tag.rego` | Images tagged `:latest` or left untagged |
| `require-non-root.rego` | Containers not explicitly set to `runAsNonRoot: true` |

## Verification methodology

Rather than relying only on a clean CI run (which proves policies don't
*false-positive* on good manifests, but not that they actually catch bad
ones), tested both directions:

1. **Real manifest, should pass:** ran `conftest test` against the actual
   `detector/k8s/deployment.yaml` — passed clean (it already had resource
   limits and `runAsNonRoot: true` set from earlier hardening).
2. **Deliberately broken manifest, should fail:** wrote
   `policies/testdata/bad-example.yaml` — a Deployment with `privileged:
   true`, an untagged `:latest` image, and no resource limits or security
   context. `conftest test` against it correctly failed on all 5 expected
   violations: missing CPU limit, missing memory limit, privileged
   container, `:latest` tag, missing `runAsNonRoot`.

This before/after pair is stronger proof than a clean run alone — it shows
the policies actually discriminate between compliant and non-compliant
manifests, not just that nothing bad happened to be present.

## Result

Pushed to GitHub, both CI jobs ran on real infrastructure and passed:
- `trivy-scan` 🟢 — no CRITICAL/HIGH CVEs with available fixes in the
  detector image
- `opa-policy-check` 🟢 — all manifests compliant

## Deliverable status

- [x] Trivy scan step added to GitHub Actions, fails build on critical CVEs
- [x] 4 OPA/Gatekeeper (conftest) policies written and documented
- [x] Wired into CI pipeline — verified running on real GitHub Actions infra
- [x] Verified policies both pass compliant manifests and catch
      non-compliant ones (positive + negative test case)
