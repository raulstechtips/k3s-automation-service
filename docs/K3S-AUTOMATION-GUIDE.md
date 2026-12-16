# K3s automation guide

This guide gives the design and the boundaries of the HomeLab K3s automation.
It replaces the Confluence page "K3s automation guide" (version 1) and adds the
decisions of DEVSECOPS-74. The steps to run an operation are in
[RUNBOOK.md](RUNBOOK.md).

## Overview

`k3s-automation-service` is a public repository. It holds the automation, the
shared configuration and this documentation. The inventories and the
environment values are in the private repository `k3s-automation-inventory`,
which holds this repository as a Git submodule at a release tag. No
credential is in Git.

- The operator runs the automation from their own computer, signed in to
  Infisical with their own account. No CI pipeline is necessary.
- Ansible creates the cluster (`bootstrap.yml`) and adds workers
  (`add-worker.yml`). `oidc.yml` sets kubectl login through Keycloak on a
  running cluster. `update.yml` applies changed K3s settings to a running
  cluster.
- System Upgrade Controller does the K3s version upgrades. Its Plans are in
  `cluster-config`, and Argo CD delivers them.
- Worker replacement, server replacement and recovery are later work.

## Responsibilities

| Component | Responsibility |
|---|---|
| Operator | Selects the operation, signs in to Infisical, reads the plan, types `yes` |
| k3s-automation-service | Playbooks, roles, shared configuration, documentation |
| k3s-automation-inventory (private) | Inventories, environment values, the pinned release of k3s-automation-service |
| Keycloak | OIDC issuer for kubectl login: the `kubernetes` client and the groups, set up by hand |
| raulstechtips/k3s-ansible | Fork of `k3s-io/k3s-ansible`: the K3s install roles (`prereq`, `k3s_server`, `k3s_agent`) |
| Infisical | SSH certificate lease, join tokens, admin kubeconfig, through the operator's permissions |
| Packer and Terraform | The `k3s-node-template` VM template and the VMs, with the host prerequisites |
| kube-vip | Kubernetes API virtual IP (ARP, leader election) |
| MetalLB | LoadBalancer addresses (Layer 2) |
| Argo CD and cluster-config | After bootstrap: Argo CD, cert-manager, certificates, Traefik, System Upgrade Controller |
| Proxmox console | Manual emergency access when Infisical is not available |

## Node readiness

The Packer module `k3s-node-template` (in `proxmox-packer-modules`) prepares
the host:

- Ubuntu 24.04, installed directly from the 24.04 ISO, with all updates.
- PAM users, the automation CA, the sshd lockdown (shared with the other templates).
- `ufw` disabled, as the K3s requirements recommend. The network firewall
  controls access to the nodes.
- No Docker, Ansible or Terraform. K3s has its own container runtime.

Terraform (`base-vm` module) sets the hostname, the static address, CPU,
memory and disk.

Preflight only checks these items. If one is missing, the run stops and names
it. The fix belongs in Packer or Terraform. The one exception is the K3s
resolver file, which the automation writes.

## Cluster networking

| Setting | Value |
|---|---|
| Pod network | Flannel, VXLAN, on `eth0` |
| Pod CIDR, service CIDR, cluster DNS | K3s defaults: `10.42.0.0/16`, `10.43.0.0/16`, `10.43.0.10` |
| API endpoint | kube-vip virtual IP, ARP, leader election |
| LoadBalancer services | MetalLB, Layer 2 |
| Built-in ServiceLB and Traefik | Disabled |
| Master taint | `node-role.kubernetes.io/master=true:NoSchedule` |
| Resolver | `/etc/resolv.k3s.conf`, K3s `resolv-conf` |

Workers join through the API virtual IP, never through one server address.

## Access and secrets

| Item | Where |
|---|---|
| SSH certificate for `automation` | Infisical lease of `vm-automation-prod` (`git-hub-ci-cd-sbs8`, `prod`, `/ssh`), 30 minutes |
| `K3S_TOKEN` (server token) | Infisical `k3s-ntpo`, `prod`, `/admin/kubernetes` |
| `K3S_AGENT_TOKEN` (agent token) | the same folder |
| `KUBECONFIG_ADMIN` (admin kubeconfig, API virtual IP) | the same folder |
| Node names and DNS names, VIP, pool, versions, OIDC issuer | private inventory (`k3s-automation-inventory`) |

Rules:

1. **The operator's Infisical permissions decide what the run can do.** The
   playbook reads the session token of the Infisical CLI
   (`infisical user get token`) and uses the `infisical.vault` collection with
   `token_auth`. Infisical documents that `token_auth` accepts a user token.
2. **The playbook creates the secrets.** If a join token does not exist, the
   playbook makes a random 64-character value and stores it in Infisical
   before K3s starts. If it exists, the playbook uses it. Workers get only the
   agent token, so a worker cannot join as a server.
3. **No secret in the output.** Every task that touches a secret has
   `no_log: true`. Preflight stops when `-v`, `--diff` or a log path is set.
4. **No secret file on the operator's computer, except the SSH certificate.**
   The key and the certificate are in `~/.k3s-automation/lease` (mode 0700).
   The `lease_cleanup` callback deletes the folder at the end of every run,
   also after a failure or Ctrl-C. At the end of a run the playbook deletes the
   leases in Infisical. A signed certificate stays valid until it expires.
5. **Certificate renewal.** Infisical cannot renew an SSH certificate. At each
   stage boundary, the playbook leases a new one when less than 10 minutes are
   left.
6. **Admin kubeconfig.** It is stored in Infisical and on each master as
   `/root/.kube/config` (server = API virtual IP). K3s rewrites
   `/etc/rancher/k3s/k3s.yaml` (server `127.0.0.1`) at every start, so the VIP
   copy is a separate file. The operator's computer never gets it. After
   kubelogin and RBAC accounts exist, it is a break-glass credential.
7. The K3s server config file is mode 0600, because it holds the tokens.

## How an operation runs

```
Check the output settings and the values
  -> Infisical session, read the cluster secrets, lease the SSH certificate
  -> Check the nodes (read only)
  -> Show the plan, ask "yes"
  -> Execute, with certificate renewal at the stage boundaries
  -> Read-only checks and report
  -> Delete the leases; the callback deletes the local files
```

## Bootstrap

| Stage | What happens | Result before the next stage |
|---|---|---|
| 1. Preflight and confirmation | Values, Infisical, certificate, node checks, plan, `yes` | The operator confirmed |
| 2. Tokens | Missing join tokens are created in Infisical | Both tokens exist |
| 3. Node preparation | `/etc/resolv.k3s.conf`, the fork's `prereq` role | All nodes prepared |
| 4. First master | kube-vip manifests in the K3s manifests folder, then K3s with `cluster-init` | The API answers on the virtual IP |
| 5. Other masters | Join through the virtual IP, one at a time | Each master is Ready |
| 6. Workers | K3s agent with the agent token, through the virtual IP | Workers joined |
| 7. MetalLB | Pinned `metallb-native.yaml` into the manifests folder, then the pool and the Layer 2 advertisement | MetalLB ready |
| 8. Kubeconfig | `/root/.kube/config` on each master | VIP kubeconfig on the masters |
| 9. Checks | All nodes Ready, `/readyz` through the VIP, CoreDNS, kube-vip, MetalLB, pool and advertisement | Checks pass |
| 10. Cleanup and report | Bootstrap manifests deleted, kubeconfig stored in Infisical, leases deleted | Report |

The first host in the `server` group initializes the cluster. Bootstrap stops
when that host already holds a K3s datastore. To start again after a failed
bootstrap, run `uninstall.yml`: it removes K3s and the bootstrap files from
all nodes, removes the API virtual IP, and deletes the three cluster secrets
in Infisical (the folder stays). The secrets are deleted last, so a failed
node keeps them.

Each node's K3s config sets `node-ip` to the node's own `eth0` address. When
kube-vip holds the virtual IP, `eth0` has two addresses, and K3s does not
start without `node-ip`.

**The bootstrap manifests are deleted at the end.** K3s applies every file in
`/var/lib/rancher/k3s/server/manifests` at each start. If the files stayed, a
restart of the first master would apply the bootstrap versions of kube-vip and
MetalLB again. The cluster keeps the resources. If Argo CD takes over kube-vip
and MetalLB later, it applies the same plain manifests from `cluster-config`;
no uninstall is necessary.

## Add a worker

The new worker is in the `agent` group of the inventory. Preflight reads the
K3s version that each master reports. If the versions are different, an
upgrade is in progress and the run stops. Otherwise the worker gets that
version. A worker that joins with an older version after a Plan change is
upgraded later by the worker Plan.

## Upgrades

The System Upgrade Controller Plan in `cluster-config` is the only place where
the K3s version of a running cluster changes. The Argo CD application of the
Plans does not sync automatically: the manual sync is the approval. The first
Plan of a new cluster must use `k3s_bootstrap_version`.

## The k3s-ansible fork

`raulstechtips/k3s-ansible` is a fork of `k3s-io/k3s-ansible`. Each change in
the fork is a variable whose default is the upstream behavior (see `FORK.md`
in the fork):

| Variable | HomeLab value | Why |
|---|---|---|
| `k3s_server_kubeconfig_fetch` | `false` | Upstream copies the admin kubeconfig to the control node |
| `agent_token` | from Infisical | Upstream uses one token for servers and agents |
| `no_log` on token tasks | always | Upstream shows the token with `-v` |
| `k3s_server_config_mode` (upstream) | `"0600"` | Upstream default is 0644 |

The playbooks run the fork's `k3s_server` role first on `server[0]` (init) and
then on `server[1:]` (join), so kube-vip can come up between them. The fork is
pinned by release tag in `requirements.yml`. The fork's Jenkins job
(`releaseConfigurablePipeline()`) makes its releases.

## kubectl login through Keycloak

`oidc.yml` runs on a running cluster, on its own. `bootstrap.yml` does not run it.

- Each master gets `/etc/rancher/k3s/authentication-config.yaml`
  (`AuthenticationConfiguration`, JWT authenticator: issuer, client ID as the
  audience, `preferred_username` and `groups` claims, prefix `oidc:`), and the
  drop-in `/etc/rancher/k3s/config.yaml.d/50-oidc.yaml` with
  `kube-apiserver-arg+: authentication-config=...`.
- A new drop-in file restarts K3s, one master at a time, and the run waits
  until the API server of that master is ready. The API server reads a
  changed authentication file without a restart, so a new issuer URL (for
  example after Keycloak moves to PROD) needs no restart.
- The playbook creates each ClusterRoleBinding of
  `k3s_oidc_cluster_role_bindings` only when no binding with that name
  exists. It never changes an existing binding, so Argo CD can take them over
  later with the same names.
- The Keycloak client is public (PKCE) and has no secret. The masters must
  reach the issuer over HTTPS; preflight checks this from each master.
- `k3s-uninstall.sh` removes `/etc/rancher/k3s`, so `uninstall.yml` also
  removes both files.
- The admin kubeconfig stays the break-glass credential when Keycloak is not
  available.

## Update the K3s settings

`server_config_yaml` and `agent_config_yaml` in `playbooks/group_vars/all.yml`
are the one list of K3s settings. The bootstrap and add-worker write them at
install time. `update.yml` applies a change to a running cluster, the same way
as a Terraform plan and apply:

- It reads `/etc/rancher/k3s/config.yaml` on each node and compares it with
  the settings key by key. The keys that the fork adds to the server file
  itself (`k3s_update_fork_keys`: the join tokens, `server`, `cluster-init`,
  `tls-san`) stay as they are and are not compared. The file content is never
  in the output, because it holds the tokens.
- The plan shows each setting to add, change or remove, per node. A setting
  that is removed from the list is removed from the nodes.
- It stops when a node's K3s version is not `k3s_bootstrap_version`, so a
  setting is never applied to a version that does not know it. The version
  of a running cluster still changes only through the System Upgrade
  Controller.
- It stops when a setting of `k3s_update_create_only_keys` (`cluster-cidr`,
  `service-cidr`, `cluster-dns`, `cluster-init`, `datastore-endpoint`,
  `flannel-backend`, `node-ip`) is different. K3s uses these only when the
  cluster or the node is created.
- After `yes`, it changes only the different nodes, masters first, one node at
  a time. Each node restarts `k3s` or `k3s-agent` and must be Ready (and a
  master must answer `/readyz`) before the next node.
- It does not touch the OIDC drop-in of `oidc.yml`.

The settings turn off the beta feature gate `ExtendWebSocketsToKubelet` on the
API servers and on all kubelets. With the gate on (K3s 1.37), a long
`kubectl exec` stream over a slow link, for example a database dump through
Tailscale, stops after 61 seconds: the heartbeat answer waits behind the
stream data (kubernetes/kubernetes#144260).

## Configuration layers

| Layer | File | Contents |
|---|---|---|
| Shared | `playbooks/group_vars/all.yml` | Connection, Flannel interface, resolver path, taint, fork variables, K3s settings of each node, OIDC paths, claims and prefix |
| Environment | `inventories/<env>/group_vars/all/main.yml` | API virtual IP, MetalLB pool, upstream DNS, versions, Infisical names |
| Environment (OIDC) | `inventories/<env>/group_vars/all/oidc.yml` | Keycloak issuer URL, client ID, ClusterRoleBindings |
| Nodes | `inventories/<env>/hosts.yml` | Masters (`server`), workers (`agent`), DNS names (Pi-hole records) |

The environment and node layers are in `k3s-automation-inventory`.

A setting is in one layer only. When a name is in both group_vars files, the
playbook layer wins.

## Infisical during the PROD transition

The first PROD bootstrap uses the Infisical in DEV. After PROD works, Infisical
moves to PROD and `infisical_url` changes. If PROD Infisical is not available
later, the recovery route is the Proxmox console and a break-glass account.
