# Part 6: CI/CD Pipeline Review

## 🛑 Identified Problems in the Current Pipeline

The current pipeline violates fundamental DevOps principles by prioritizing raw speed over safety, security, and recoverability.

| Problem | Explanation | Impact |
|---------|-------------|--------|
| **No environment promotion** | Code goes straight to `main` and deploys directly to the server. There is no `dev` or `staging` environment. | Regressions hit real users immediately. No safe place to verify integration. |
| **Direct server mutation** | `rsync` overwrites live files in-place instead of creating immutable artifacts (like a Docker image). | Rollbacks are manual, slow, and error-prone. Server configuration drifts over time. |
| **No approval gates** | Any push to `main` instantly changes production. | Accidental commits can take down the platform. Compliance failures. |
| **Missing dependency caching** | `pip install` runs from scratch every time. | Pipeline is unnecessarily slow, delaying developer feedback. |
| **No security scanning** | Neither the application code (SAST) nor the dependencies (SCA) are checked for vulnerabilities. | High risk of shipping CVEs or exposed secrets. |
| **Insecure AWS auth** | `rsync` implies long-lived SSH keys or AWS credentials are stored in GitHub. | Key leakage compromises the entire infrastructure. |

## 🛠️ Proposed Production-Ready Pipeline

To elevate this to a production-ready standard, we need to implement a multi-stage workflow leveraging GitOps principles.

### Security Scanning Strategy

| Type | Tool | When |
|------|------|------|
| Secret scanning | Gitleaks / GitHub Advanced Security | Every PR and push |
| SAST | Bandit, CodeQL, or Semgrep | Every PR |
| Dependency scanning | pip-audit, Dependabot, or Snyk | Every PR + weekly schedule |
| Container scanning | Trivy or Grype | After image build |
| IaC scanning | Checkov or tfsec | When `.tf` files change |
| AWS auth | OIDC federation | Replace all long-lived keys |

### Rollback Strategy

The current pipeline has no rollback mechanism. I would introduce:

1. **Immutable artifacts**: Every deploy uses a versioned, SHA-tagged Docker image. Rolling back simply means redeploying the previous tag.
2. **Blue/green deployment**: The old version stays running until the new version passes health checks. If it fails, traffic stays on the old version (zero downtime).
3. **Automated rollback**: An `if: failure()` step triggers automatic revert if post-deploy smoke tests fail.
4. **Database compatibility**: Keep migrations backward-compatible so application rollback is always safe.

### Mentorship Approach

Because the job description emphasizes both platform engineering and mentorship, I would build this pipeline incrementally with the team:

1. **Week 1**: Add `lint` and `test` jobs with caching (low risk, immediate value). Pair with 2-3 mid-level engineers.
2. **Week 2**: Add security scanning and Docker build. Each PR to improve the pipeline becomes a teaching moment.
3. **Week 3**: Add environment promotion and approval gates. Document the patterns as reusable workflow templates.
4. **Week 4**: Add smoke tests, rollback, and OIDC auth. Publish shared workflow templates so all TechKraft projects follow the same safe path.

This turns the current pipeline from a risky direct deploy into a controlled release system that supports both speed and operational confidence.
