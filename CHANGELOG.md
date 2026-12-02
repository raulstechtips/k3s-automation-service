# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

### Changed

### Fixed

- `docs/RUNBOOK.md` section 7.3: add `--exec-interactive-mode=IfAvailable` to `kubectl config set-credentials`. Without it, kubectl stops with "interactiveMode must be specified ... to use exec authentication plugin"

## [1.1.0] - 2026-12-02

### Added

- Add `playbooks/oidc.yml` and the `oidc` role: kubectl login through Keycloak (OIDC) with the API server `AuthenticationConfiguration`, one master at a time, and the ClusterRoleBindings of the Keycloak groups (created only when missing) ([DEVSECOPS-221](https://raulstechtips.atlassian.net/browse/DEVSECOPS-221))
- Add `inventories/example` for the lint and syntax checks ([DEVSECOPS-221](https://raulstechtips.atlassian.net/browse/DEVSECOPS-221))

### Changed

- Move the PROD inventory to the private repository `k3s-automation-inventory`, which runs the playbooks from this repository as a Git submodule at a release tag ([DEVSECOPS-221](https://raulstechtips.atlassian.net/browse/DEVSECOPS-221))
- Environment values are in `inventories/<env>/group_vars/all/` (`main.yml`, `oidc.yml`) ([DEVSECOPS-221](https://raulstechtips.atlassian.net/browse/DEVSECOPS-221))

## [1.0.0] - 2026-12-02

### Added

- Add `playbooks/bootstrap.yml`: create a PROD K3s cluster from 3 server VMs and 3 worker VMs, with preflight (output, value and node readiness checks, plan, yes/no), the Infisical session of the operator, a 30-minute SSH certificate lease with renewal and cleanup, the join tokens and the admin kubeconfig in Infisical, kube-vip, MetalLB and the completion checks ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Add `playbooks/add-worker.yml`: join one prepared worker VM with the K3s version of the masters ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Add `playbooks/uninstall.yml`: remove K3s and the bootstrap files and settings from all nodes, remove the API virtual IP from the masters, and delete the cluster secrets in Infisical (the folder stays) ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Pin the k3s-ansible fork (`k3s.orchestration`) to release 1.0.0 in `requirements.yml` ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Add the PROD inventory and values: API virtual IP, MetalLB pool, DNS names of the nodes ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Add `docs/RUNBOOK.md` and `docs/K3S-AUTOMATION-GUIDE.md` ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Manage the Python environment and packages with `uv` (`pyproject.toml`, `uv.lock`) ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Release this repository with the Jenkins `releaseConfigurablePipeline()` (`Jenkinsfile`) ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))
- Add the lint workflow: yamllint, ansible-lint and a syntax check on each pull request ([DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74))

[Unreleased]: https://github.com/raulstechtips/k3s-automation-service/compare/1.1.0...HEAD
[1.1.0]: https://github.com/raulstechtips/k3s-automation-service/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/raulstechtips/k3s-automation-service/releases/tag/1.0.0
