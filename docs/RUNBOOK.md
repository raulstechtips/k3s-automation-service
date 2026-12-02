# K3s automation runbook

This runbook tells you how to run the K3s operations from your computer. Do
the steps in the given order.

## 1. Prerequisites

| Item | Required state |
|---|---|
| VMs | Built from the `k3s-node-template` Packer template and applied with Terraform. Each VM has its hostname, its static address and `ufw` inactive. |
| DNS | Each `ansible_host` in `inventories/prod/hosts.yml` (for example `prod-k3s-master-1.raulstechtips.dev`) has a Pi-hole record to the VM address. |
| Network | Your computer can reach each VM on TCP 22. |
| Infisical CLI | Installed. You signed in with `infisical login --domain https://infisical.dev.raulstechtips.dev`. |
| Infisical access | You can lease `vm-automation-prod` (`git-hub-ci-cd-sbs8`, `prod`, `/ssh`), and read and write `/admin/kubernetes` in `k3s-ntpo` (`prod`). |
| Python | Python 3.12 or later (ansible-core 2.20 needs it on the computer that runs it). |

## 2. Prepare the repository (one time, and after each change of the requirements files)

1. Clone the repository and go into it:

   ```
   git clone https://github.com/raulstechtips/k3s-automation-service.git
   cd k3s-automation-service
   ```

2. Install [uv](https://docs.astral.sh/uv/). Then make the Python environment
   (`.venv`) from `uv.lock` and activate it:

   ```
   uv sync --locked
   . .venv/bin/activate
   ```

3. Install the Ansible collections into `./collections`:

   ```
   ansible-galaxy collection install -r requirements.yml -p ./collections --force
   ```

Result: `ansible --version` shows the `.venv` path, and `./collections` holds
`k3s/orchestration` and `infisical/vault`.

## 3. Check the values

Open `inventories/prod/group_vars/all.yml` and `inventories/prod/hosts.yml`.
Each value must be set. Preflight stops on an empty value and names it.

## 4. Bootstrap a new cluster

1. Update and activate the environment: `uv sync --locked`, then `. .venv/bin/activate`.
2. Make sure that your Infisical session is valid: `infisical login` if it expired.
3. Run the playbook. **Do not add `-v` or `--diff`, and do not set
   `ANSIBLE_LOG_PATH`**: the playbook stops if you do, because the output could
   show secrets.

   ```
   ansible-playbook -i inventories/prod playbooks/bootstrap.yml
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
   `ansible_host` (its DNS name), and merge that change. Add the Pi-hole
   record of the name first.
2. Run:

   ```
   ansible-playbook -i inventories/prod playbooks/add-worker.yml -e k3s_new_worker=<name>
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
   ansible-playbook -i inventories/prod playbooks/uninstall.yml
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

## 7. Use the admin kubeconfig

The admin kubeconfig is a break-glass credential. Get it only when you need it,
and do not keep it on disk:

```
KUBECONFIG=<(infisical secrets get KUBECONFIG_ADMIN --projectId <k3s-ntpo project ID> --env prod --path /admin/kubernetes --plain --silent --domain https://infisical.dev.raulstechtips.dev) kubectl get nodes
```

You can also run `kubectl` as root on a master (`sudo kubectl get nodes`), which
uses `/root/.kube/config`.

## 8. After bootstrap: GitOps handoff

1. Install Argo CD with Helm (ingress disabled).
2. Argo CD takes over its own release from `cluster-config`.
3. Argo CD installs cert-manager, the certificates, Traefik and System Upgrade Controller.
4. Enable the Argo CD ingress.

The first System Upgrade Controller Plan must use the same K3s version as
`k3s_bootstrap_version`, or the upgrade starts at the first sync.
