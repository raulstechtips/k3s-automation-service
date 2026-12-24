# k3s-automation-service

Ansible automation that creates and extends the HomeLab K3s clusters. The
operator runs it from their own computer, with their own Infisical login. No
CI pipeline runs it.

The real inventories are in the private repository
`k3s-automation-inventory`. It holds this repository as a Git submodule,
pinned to a release tag, and the operator runs the playbooks from there.
`inventories/example` here is only for the lint and syntax checks.

| Operation | Playbook |
|---|---|
| Create a new cluster from 3 prepared server VMs and 3 worker VMs | `playbooks/bootstrap.yml` |
| Join one prepared worker VM to the cluster | `playbooks/add-worker.yml` |
| Remove K3s from all nodes and delete the cluster secrets in Infisical | `playbooks/uninstall.yml` |
| Set kubectl login through Keycloak (OIDC), and the ClusterRoles and ClusterRoleBindings of the Keycloak groups | `playbooks/oidc.yml` |
| Apply changed K3s settings (`server_config_yaml`, `agent_config_yaml`) to a running cluster: plan, `yes`, apply | `playbooks/update.yml` |

K3s upgrades are not done here: System Upgrade Controller does them from
`cluster-config` through Argo CD.

- How to run an operation: [docs/RUNBOOK.md](docs/RUNBOOK.md)
- Design and boundaries: [docs/K3S-AUTOMATION-GUIDE.md](docs/K3S-AUTOMATION-GUIDE.md)

## Layout

```
ansible.cfg                  collections and roles paths, SSH settings, lease_cleanup callback
pyproject.toml, uv.lock      Python packages, managed with uv (ansible-core, infisicalsdk, netaddr; dev: ansible-lint, yamllint)
Jenkinsfile                  release with releaseConfigurablePipeline() (tag X.Y.Z from CHANGELOG.md)
CHANGELOG.md                 changes per release (Keep a Changelog)
requirements.yml             Ansible collections: the k3s-ansible fork (pinned), infisical.vault
callback_plugins/
  lease_cleanup.py           deletes the leased SSH key and certificate at the end of every run
inventories/
  example/                   example values for the lint and syntax checks (real inventories: k3s-automation-inventory)
    hosts.yml                masters ("server") and workers ("agent")
    group_vars/all/main.yml  API virtual IP, MetalLB pool, DNS, versions, Infisical
    group_vars/all/oidc.yml  Keycloak issuer, client ID, ClusterRoleBindings
playbooks/
  group_vars/all.yml         shared settings: connection, networking, taint, resolver path, K3s settings of each node
  bootstrap.yml
  add-worker.yml
  uninstall.yml
  oidc.yml
  update.yml
roles/
  preflight/                 output checks, value checks, node readiness, plan and yes/no
  infisical_session/         Infisical login with the operator's CLI session
  ssh_lease/                 SSH certificate lease, renewal at stage boundaries, release
  cluster_secrets/           join tokens and admin kubeconfig in Infisical
  resolver/                  /etc/resolv.k3s.conf
  kube_vip/                  API virtual IP manifests on the first master
  metallb/                   MetalLB (plain manifest), address pool, Layer 2 advertisement
  admin_kubeconfig/          /root/.kube/config with the API virtual IP on each master
  cluster_checks/            read-only completion checks
  oidc/                      API server authentication configuration (Keycloak), one master at a time; ClusterRoles and ClusterRoleBindings
  config_update/             compare the K3s config file of each node with the settings, apply one node at a time
docs/
```

A setting is either shared (`playbooks/group_vars/all.yml`) or for one
environment (`inventories/<env>/group_vars/all/` in k3s-automation-inventory),
never both.

## Secrets

No secret is in this repository. The operator's Infisical session gives:

- the SSH certificate for the `automation` account (a 30-minute lease),
- the join tokens and the admin kubeconfig (`k3s-ntpo`, `prod`, `/admin/kubernetes`).

Every task that touches a secret has `no_log: true`. The playbooks stop when
`-v`, `--diff` or a log path is set. The admin kubeconfig never goes to the
operator's computer.

## Checks

`.github/workflows/lint.yml` runs yamllint, ansible-lint and a syntax check on
each pull request. It connects to no node.

## Release

Add each change to `## [Unreleased]` in `CHANGELOG.md`. To release, run the
Jenkins job of `main` with `RELEASE_VERSION` (`X.Y.Z`). It moves the
unreleased changes to that version and pushes the tag.
