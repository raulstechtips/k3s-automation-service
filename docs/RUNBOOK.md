# K3s automation runbook

This runbook tells you how to run the K3s operations from your computer. Do
the steps in the given order.

You run every command in a clone of the private repository
`k3s-automation-inventory`. It holds the inventories and this repository as
the submodule `k3s-automation-service`, at a release tag.

## 1. Prerequisites

| Item | Required state |
|---|---|
| VMs | Built from the `k3s-node-template` Packer template and applied with Terraform. Each VM has its hostname, its static address and `ufw` inactive. |
| Access | You can clone the private repository `raulstechtips/k3s-automation-inventory`. |
| DNS | Each `ansible_host` in `inventories/prod/hosts.yml` (for example `prod-k3s-master-1.raulstechtips.dev`) has a Pi-hole record to the VM address. |
| Network | Your computer can reach each VM on TCP 22. |
| Infisical CLI | Installed. You signed in with `infisical login --domain https://infisical.dev.raulstechtips.dev`. |
| Infisical access | You can lease `vm-automation-prod` (`git-hub-ci-cd-sbs8`, `prod`, `/ssh`), and read and write `/admin/kubernetes` in `k3s-ntpo` (`prod`). |
| Python | Python 3.12 or later (ansible-core 2.20 needs it on the computer that runs it). |

## 2. Prepare the repository (one time, and after each change of the requirements files)

1. Clone the inventory repository with its submodule and go into it:

   ```
   git clone --recurse-submodules git@github.com:raulstechtips/k3s-automation-inventory.git
   cd k3s-automation-inventory
   ```

   In an existing clone, after a pull: `git submodule update --init`.

2. Install [uv](https://docs.astral.sh/uv/). Then make the Python environment
   (`k3s-automation-service/.venv`) from the submodule's `uv.lock` and
   activate it:

   ```
   uv sync --locked --project k3s-automation-service
   . k3s-automation-service/.venv/bin/activate
   ```

3. Install the Ansible collections into `./collections`:

   ```
   ansible-galaxy collection install -r k3s-automation-service/requirements.yml -p ./collections --force
   ```

Result: `ansible --version` shows the `k3s-automation-service/.venv` path and
the config file `k3s-automation-inventory/ansible.cfg`, and `./collections`
holds `k3s/orchestration` and `infisical/vault`.

## 3. Check the values

Open `inventories/prod/hosts.yml` and the files in
`inventories/prod/group_vars/all/`. Each value must be set. Preflight stops on
an empty value and names it.

## 4. Bootstrap a new cluster

1. Update and activate the environment: `uv sync --locked`, then `. .venv/bin/activate`.
2. Make sure that your Infisical session is valid: `infisical login` if it expired.
3. Run the playbook. **Do not add `-v` or `--diff`, and do not set
   `ANSIBLE_LOG_PATH`**: the playbook stops if you do, because the output could
   show secrets.

   ```
   ansible-playbook -i inventories/prod k3s-automation-service/playbooks/bootstrap.yml
   ```

4. Preflight runs. It changes nothing:
   - it checks the output settings and the values,
   - it reads the cluster secrets folder in Infisical and leases an SSH certificate,
   - it connects to the 6 VMs and checks sudo, Ubuntu 24.04, the hostname, that the DNS name resolves to an address of the VM, `eth0`, `ufw`, CPU and memory,
   - it stops if the first master already holds a K3s datastore.
5. Read the plan. It shows the nodes, the versions, the API virtual IP, the
   MetalLB pool and the Infisical secrets that it creates or uses.
6. Type `yes` to continue. Any other answer stops the run, and nothing changes.
7. The playbook then:
   1. creates the missing join tokens in Infisical,
   2. writes `/etc/resolv.k3s.conf` and the K3s prerequisites on all nodes,
   3. writes the kube-vip manifests and starts K3s on the first master, then waits for the API on the virtual IP,
   4. joins master 2 and master 3 one at a time, each until it is Ready,
   5. joins the 3 workers,
   6. installs MetalLB and applies the address pool and the Layer 2 advertisement,
   7. writes `/root/.kube/config` (API virtual IP) on each master,
   8. checks the nodes, the API through the virtual IP, CoreDNS, kube-vip and MetalLB,
   9. deletes the bootstrap manifests from the first master,
   10. stores the admin kubeconfig in Infisical as `KUBECONFIG_ADMIN`,
   11. deletes the SSH leases in Infisical.

   Before steps 3, 4, 5 and 6 it leases a new SSH certificate if less than 10
   minutes of the current one are left.
8. Result: the last task prints "Bootstrap of prod complete" and the line
   "Deleted the local SSH certificate files" follows.

If the run stops with an error, read the failed task. The local certificate
files are deleted also after a failure. Fix the cause, then run the playbook
again. If the first master already holds a datastore, the run stops: run
`playbooks/uninstall.yml` (section 6), then run the bootstrap again.

## 5. Add a worker

1. Add the new VM to the `agent` group in `inventories/prod/hosts.yml`, with its
   `ansible_host` (its DNS name) in `k3s-automation-inventory`, and merge that
   change. Add the Pi-hole record of the name first.
2. Run:

   ```
   ansible-playbook -i inventories/prod k3s-automation-service/playbooks/add-worker.yml -e k3s_new_worker=<name>
   ```

3. Preflight checks the new VM and the masters, and reads the K3s version of
   each master. If the masters report different versions, an upgrade is in
   progress and the run stops.
4. Read the plan and type `yes`.
5. Result: "<name> joined prod with K3s <version> and is Ready."

## 6. Uninstall the cluster

**This deletes the cluster and all its workloads.** Use it to start again
after a bootstrap that stopped with an error.

1. Run (the same output rules as for the bootstrap):

   ```
   ansible-playbook -i inventories/prod k3s-automation-service/playbooks/uninstall.yml
   ```

2. Preflight connects to the 6 VMs. It changes nothing.
3. Read the plan. It shows the nodes with K3s and the Infisical secrets that it deletes.
4. Type `yes` to continue. Any other answer stops the run, and nothing changes.
5. The playbook then:
   1. runs `k3s-agent-uninstall.sh` on the workers,
   2. runs `k3s-uninstall.sh` on the masters and removes the API virtual IP from `eth0`,
   3. removes `/etc/resolv.k3s.conf`, `/root/.kube/config`, `/usr/local/bin/k3s-install.sh` and the forwarding sysctl lines on all nodes,
   4. deletes `K3S_TOKEN`, `K3S_AGENT_TOKEN` and `KUBECONFIG_ADMIN` in Infisical. The `/admin/kubernetes` folder stays,
   5. deletes the SSH leases in Infisical.
6. Result: the last task prints "Uninstall of prod complete".

The `policycoreutils` package stays installed. The running kernel keeps IP
forwarding on until the next reboot. A node where K3s is not installed is
skipped. If a node fails, the secrets in Infisical are not deleted: fix the
cause and run the playbook again.

## 7. kubectl login through Keycloak

### 7.1 Keycloak (by hand, one time per realm)

1. In the realm of `k3s_oidc_issuer_url`, create the client `kubernetes`:
   OpenID Connect, "Client authentication" off (public), "Standard flow" on,
   PKCE method `S256`, valid redirect URIs `http://localhost:8000` and
   `http://localhost:18000` (the kubelogin defaults).
2. On the client's dedicated scope, add the mapper "Group Membership": token
   claim name `groups`, "Full group path" off, "Add to ID token" on.
3. Create the groups of `k3s_oidc_cluster_role_bindings` (for example
   `k8s-admins`, `k8s-viewers`) and add the users.

### 7.2 Configure the cluster

1. Set `k3s_oidc_issuer_url`, `k3s_oidc_client_id` and
   `k3s_oidc_cluster_role_bindings` in
   `inventories/prod/group_vars/all/oidc.yml`.
2. Run (the same output rules as for the bootstrap):

   ```
   ansible-playbook -i inventories/prod k3s-automation-service/playbooks/oidc.yml
   ```

3. Preflight connects to the masters. It changes nothing. It stops if K3s is
   not installed, or if a master cannot read
   `<issuer>/.well-known/openid-configuration` (DNS, firewall or realm name).
4. Read the plan. It compares the cluster with the settings and shows only the
   differences: the files to write on each master, the masters where K3s
   restarts, and each ClusterRole and ClusterRoleBinding to create or change.
   When there is no difference, the run ends here without a question. Otherwise,
   type `yes` to continue.
5. The playbook then, one master at a time and only on a different master, writes
   `/etc/rancher/k3s/authentication-config.yaml` and
   `/etc/rancher/k3s/config.yaml.d/50-oidc.yaml`, restarts K3s if the drop-in
   file changed, and waits until the API server and the node are ready. Then it
   creates or changes the different ClusterRoles and ClusterRoleBindings.
6. Result: the last task prints "kubectl login through Keycloak is set in prod".

To change the issuer later (for example when Keycloak moves to PROD), change
`k3s_oidc_issuer_url` and run the playbook again. The API server reads the
changed file without a restart.

The playbook does not delete. When you remove a ClusterRole or a
ClusterRoleBinding from the settings, or change its name, delete the old one by
hand: `kubectl delete clusterrolebinding <name>`.

#### ClusterRoles for the groups

`k3s_oidc_cluster_roles` in `playbooks/group_vars/all.yml` holds the
ClusterRoles that this playbook keeps. They are the same for each environment.

`read` is for a developer or an AI agent that must see the whole cluster. It allows `get`, `list` and `watch` on the workloads, nodes,
logs, metrics, RBAC objects and custom resources. It does not allow Secrets,
`exec`, `attach`, `port-forward`, a proxy, a service account token or a change.
A value that is written directly in a pod specification, a ConfigMap, a custom
resource or a log is visible.

The playbook takes the custom resource groups of `read` from the
CustomResourceDefinitions in the cluster. After you install something with a new
CRD group, run the playbook again. The plan shows each new group. Before you
type `yes`, check that its resources hold no password in their fields.

To give a Keycloak group this role, add the binding to
`inventories/<env>/group_vars/all/oidc.yml` and run the playbook.

### 7.3 Set up kubectl on your computer (one time)

This kubeconfig holds no secret: the API address, the cluster CA and the
kubelogin command.

1. Install kubelogin: `brew install kubelogin` (or `kubectl krew install oidc-login`).
2. Get the cluster CA. K3s serves it without login on `/cacerts`:

   ```
   curl -sk https://<k3s_api_vip>:6443/cacerts -o ~/.kube/<env>-k3s-ca.crt
   ```

3. Add the cluster, the user and the context:

   ```
   kubectl config set-cluster <env>-k3s --server=https://<k3s_api_vip>:6443 \
     --certificate-authority=$HOME/.kube/<env>-k3s-ca.crt --embed-certs
   kubectl config set-credentials <env>-k3s-oidc \
     --exec-api-version=client.authentication.k8s.io/v1 \
     --exec-command=kubectl \
     --exec-arg=oidc-login --exec-arg=get-token \
     --exec-arg=--oidc-issuer-url=<k3s_oidc_issuer_url> \
     --exec-arg=--oidc-client-id=<k3s_oidc_client_id> \
     --exec-interactive-mode=IfAvailable
   kubectl config set-context <env>-k3s --cluster=<env>-k3s --user=<env>-k3s-oidc
   ```

4. Run `kubectl --context <env>-k3s auth whoami`. The browser opens the
   Keycloak login. Result: the username is `oidc:<your Keycloak username>` and
   the groups include your Keycloak group, for example `oidc:k8s-viewers`.

## 8. Use the admin kubeconfig

The admin kubeconfig is a break-glass credential. Get it only when you need it,
and do not keep it on disk:

```
KUBECONFIG=<(infisical secrets get KUBECONFIG_ADMIN --projectId <k3s-ntpo project ID> --env prod --path /admin/kubernetes --plain --silent --domain https://infisical.dev.raulstechtips.dev) kubectl get nodes
```

You can also run `kubectl` as root on a master (`sudo kubectl get nodes`), which
uses `/root/.kube/config`.

## 9. After bootstrap: GitOps handoff

1. Install Argo CD with Helm (ingress disabled).
2. Argo CD takes over its own release from `cluster-config`.
3. Argo CD installs cert-manager, the certificates, Traefik and System Upgrade Controller.
4. Enable the Argo CD ingress.

The first System Upgrade Controller Plan must use the same K3s version as
`k3s_bootstrap_version`, or the upgrade starts at the first sync.

## 10. Update the K3s settings of a running cluster

Use this after a release of this repository changes `server_config_yaml` or
`agent_config_yaml` (`playbooks/group_vars/all.yml`). A new cluster gets the
same settings from the bootstrap; you do not run this after a bootstrap.

1. Make sure that `k3s_bootstrap_version` in
   `inventories/prod/group_vars/all/main.yml` is the K3s version of the cluster
   (`kubectl get nodes`, column VERSION). If you upgraded the cluster with the
   System Upgrade Controller, change the value first.
2. Run (the same output rules as for the bootstrap):

   ```
   ansible-playbook -i inventories/prod k3s-automation-service/playbooks/update.yml
   ```

3. Preflight connects to all nodes and reads `/etc/rancher/k3s/config.yaml`.
   It changes nothing. It stops when:
   - K3s is not installed on a node,
   - a node has a K3s version that is not `k3s_bootstrap_version`. Finish the
     upgrade, or set the value to the version of the cluster,
   - a setting that K3s uses only when the cluster is created
     (`k3s_update_create_only_keys`, for example `cluster-cidr` or `node-ip`)
     is different.
4. Read the plan. For each node it shows `no change`, or each setting that it
   will ADD, CHANGE (old -> new) or REMOVE, and the service that restarts. If
   no node is different, the plan says "No changes" and the run ends without
   a question.
5. Type `yes` to continue. Any other answer stops the run, and nothing changes.
6. The playbook then, one node at a time, masters first, only on the nodes
   with a difference: writes `/etc/rancher/k3s/config.yaml`, restarts `k3s`
   (master) or `k3s-agent` (worker), and waits until the API server of the
   master answers `/readyz` and the node is Ready. The running pods stay up.
7. Result: the last task prints "Update of prod complete" and the changed nodes.

If a node does not come back, the run stops and the next nodes do not change.
Read `journalctl -u k3s` (or `k3s-agent`) on that node: K3s stops on a wrong or
unknown setting. Correct the setting, release, and run the playbook again.
