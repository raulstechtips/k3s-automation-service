# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

### Changed

- Dependency updates
  - Upgrade `ansible-core` from `>=2.18,<2.21` to `>=2.22,<2.23`.
  - Upgrade the `python` image from `3.13` to `3.15`.

### Fixed

## [1.3.0] - 2026-12-24

Add custom read only cluster role

### Added

- [AEP-7](https://raulstechtips.atlassian.net/browse/AEP-7)
  - Add the ClusterRole `read` (`k3s_oidc_cluster_roles`): `get`, `list` and `watch` on the whole cluster without Secrets, `exec`, `attach`, `port-forward`, proxies and service account tokens. `playbooks/oidc.yml` creates it, keeps it equal to the settings, and takes its custom resource groups from the CRDs in the cluster.

### Changed

- [AEP-7](https://raulstechtips.atlassian.net/browse/AEP-7)
  - `playbooks/oidc.yml` compares the files on each master, the ClusterRoles and the ClusterRoleBindings with the settings, shows only the differences and applies only them. It skips a master without a difference, and asks nothing when there is no difference.
  - `playbooks/oidc.yml` changes an existing ClusterRoleBinding when its role or group is different from the settings. Before, it only created a missing one.

## [1.2.0] - 2026-12-16

Turn off the ExtendWebSocketsToKubelet feature gate which stops kubectl exec stream over a slow link after 61 seconds

### Added

- [DEVSECOPS-220](https://raulstechtips.atlassian.net/browse/DEVSECOPS-220)
  - Add `playbooks/update.yml` and the `config_update` role: apply the K3s settings of `server_config_yaml` and `agent_config_yaml` to a running cluster. It compares each node key by key, shows the settings to add, change and remove per node, asks, then changes and restarts only the different nodes, masters first, one node at a time, each until it is Ready. It stops when a node's K3s version is not `k3s_bootstrap_version`, or when a setting that K3s uses only at creation (`k3s_update_create_only_keys`) is different.

### Changed

- [DEVSECOPS-220](https://raulstechtips.atlassian.net/browse/DEVSECOPS-220)
  - Turn off the `ExtendWebSocketsToKubelet` feature gate on the API servers and on all kubelets. With the gate on, a long `kubectl exec` stream over a slow link stops after 61 seconds (kubernetes/kubernetes#144260).

### Fixed

- Hotfix: `docs/RUNBOOK.md` section 7.3: add `--exec-interactive-mode=IfAvailable` to `kubectl config set-credentials`. Without it, kubectl stops with "interactiveMode must be specified ... to use exec authentication plugin"

## [1.1.0] - 2026-12-02

### Added

- [DEVSECOPS-221](https://raulstechtips.atlassian.net/browse/DEVSECOPS-221)
  - Add `playbooks/oidc.yml` and the `oidc` role: kubectl login through Keycloak (OIDC) with the API server `AuthenticationConfiguration`, one master at a time, and the ClusterRoleBindings of the Keycloak groups (created only when missing)
  - Add `inventories/example` for the lint and syntax checks

### Changed

- [DEVSECOPS-221](https://raulstechtips.atlassian.net/browse/DEVSECOPS-221)
  - Move the PROD inventory to the private repository `k3s-automation-inventory`, which runs the playbooks from this repository as a Git submodule at a release tag.
  - Environment values are in `inventories/<env>/group_vars/all/` (`main.yml`, `oidc.yml`).

## [1.0.0] - 2026-12-02

### Added

- [DEVSECOPS-74](https://raulstechtips.atlassian.net/browse/DEVSECOPS-74)
  - Add `playbooks/bootstrap.yml`: create a PROD K3s cluster from 3 server VMs and 3 worker VMs, with preflight (output, value and node readiness checks, plan, yes/no), the Infisical session of the operator, a 30-minute SSH certificate lease with renewal and cleanup, the join tokens and the admin kubeconfig in Infisical, kube-vip, MetalLB and the completion checks.
  - Add `playbooks/add-worker.yml`: join one prepared worker VM with the K3s version of the masters.
  - Add `playbooks/uninstall.yml`: remove K3s and the bootstrap files and settings from all nodes, remove the API virtual IP from the masters, and delete the cluster secrets in Infisical (the folder stays).
  - Pin the k3s-ansible fork (`k3s.orchestration`) to release 1.0.0 in `requirements.yml`.
  - Add the PROD inventory and values: API virtual IP, MetalLB pool, DNS names of the nodes.
  - Add `docs/RUNBOOK.md` and `docs/K3S-AUTOMATION-GUIDE.md`.
  - Manage the Python environment and packages with `uv` (`pyproject.toml`, `uv.lock`).
  - Release this repository with the Jenkins `releaseConfigurablePipeline()` (`Jenkinsfile`).
  - Add the lint workflow: yamllint, ansible-lint and a syntax check on each pull request.

[Unreleased]: https://github.com/raulstechtips/k3s-automation-service/compare/1.3.0...HEAD
[1.3.0]: https://github.com/raulstechtips/k3s-automation-service/compare/1.2.0...1.3.0
[1.2.0]: https://github.com/raulstechtips/k3s-automation-service/compare/1.1.0...1.2.0
[1.1.0]: https://github.com/raulstechtips/k3s-automation-service/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/raulstechtips/k3s-automation-service/releases/tag/1.0.0
