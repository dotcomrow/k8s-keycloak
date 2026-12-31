# Keycloak Oracle PostgreSQL cutover

The Oracle deployment uses the platform's existing Vault-backed SSH forwarding pattern. The tunnel inside each database-consuming Pod exposes PostgreSQL on loopback. The configurator uses Keycloak's Admin API. It receives its existing identity and client configuration without needing database credentials.

## Prerequisites

- Approve the cutover separately from PR 14. Argo CD tracks the production branch automatically. Plan the write freeze and exact Git revision before merging a change that can sync production identity.
- Verify the Oracle VM's SSH host key through its trusted management connection. Make its OpenSSH known-hosts entry available as `secret/directus_db_ssh_known_hosts`, field `value`. The tunnel uses the platform's existing Oracle host and SSH credential leaves. Validate the configured forwarding user can reach PostgreSQL over SSH.
- Execute the reviewed Oracle bootstrap manifest in the approved provisioning phase. It provisions the dedicated database and the durable owner and read-only backup credentials. The owner and backup credential records persist in Vault across rebuilds. Restrict credential access to workload identities.
- Review the CMS backup change alongside this cutover. It expects the Oracle backup identity and host trust data. Prove the shared backup job can dump and restore the staged database before depending on it.

## Export and restore

1. Rehearse using an isolated Oracle copy and dedicated credentials. Inventory Keycloak, both gateways, the configurator, and the app registration jobs. Record source object and row count checks without collecting user records or secrets.
2. Quiesce Keycloak and both gateways and suspend the registry CronJob through the approved GitOps change. Wait for any running configuration and registry jobs to terminate before taking the final source export. Keep the original Yugabyte database and Vault role available.
3. Stream a logical plain dump of the `keycloak` schema using PostgreSQL 18's `pg_dump` with `--schema=keycloak --no-owner --no-privileges --no-tablespaces --no-security-labels --no-table-access-method --lock-wait-timeout=5s`. Use `scripts/portable-postgres-dump.py` to rewrite the observed Yugabyte LSM secondary indexes. The script preserves COPY rows and stops on unexpected storage syntax or an incomplete dump. Existing PostgreSQL-format backups taken after migration require no LSM conversion.
4. Check the Oracle destination identity and ownership and verify its Keycloak schema is empty. Restore as the dedicated owner in a transaction. Send the commit only after the exporter and converter both succeed. Require an explicit commit receipt from the restore client. Compare realm, client, user, key component, app registry, index and constraint counts before exposing the destination. Keep archives, logs and credential material private.
5. Sync the reviewed database connection change. The wave-4 restore guard checks the destination server, the restored realm and client tables, Liquibase history, and the gateway registry before the Keycloak deployment starts. Both gateways, the schema guard, and both registration jobs use the same database name and Vault credentials. The configurator verifies the restored realm clients before opening the readiness gate. See [deployment configuration](deployment-configuration.md) for empty installations and intentional baseline updates.
6. Before reopening traffic, check gateway and Keycloak readiness, configurator completion, real provider login in both realms, redirect reconciliation, logout, token exchange, GraphQL, Billing and MCP. Verify a cloud backup and isolated restore of the resulting Oracle database. Record the tested revisions and restore evidence.

## Recovery

Reopen the source only through the reviewed rollback to the previous manifest revision. Keep the Yugabyte Vault policy available during the rollback window. If Oracle has accepted writes, capture and reconcile them before switching back. Use a fresh restore target if the migration needs a second attempt. When the rollback window closes, retire the unused Yugabyte access and bootstrap artifacts in a separate reviewed change.
