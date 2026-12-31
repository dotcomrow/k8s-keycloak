# Keycloak deployment configuration

The startup manifests provision Vault roles and Oracle PostgreSQL before
starting Keycloak. Keycloak and both gateways use the same database. Keep the
early Vault and database Jobs, the readiness gate, and the gateway registry
reconciler in GitOps.

## Rebuild with a retained database

Keep `keycloak-database.DB_REQUIRE_RESTORE` set to `"true"` when rebuilding
Kubernetes and retaining or restoring Oracle PostgreSQL. Restore the platform's
Vault inputs before syncing Keycloak, including the Secret Manager entry
`keycloak-admin-credentials` with the current administrator username and
password. The Vault bootstrap restores the legacy administrator record when
it is missing. The Oracle bootstrap reapplies its database grants. The restore
guard verifies the database engine, Keycloak schema and application realms,
and gateway registry.

The wave-5 Job uses the stored redirect reconciler credential in each
configured realm and checks that the public and exchange gateway clients are
enabled. The public readiness gate still waits for this Job. The scheduled
registry Job reads the approved apps from Directus and reconciles their
callback origins and MCP clients.

## Empty database and approved baseline changes

Set `keycloak-database.DB_REQUIRE_RESTORE` to `"false"` for an intentional
empty installation. The startup preflight creates the schema. Keycloak
initializes its tables and creates the initial administrator using the
Vault-provided identity. The full configurator then seeds the
application realms, identity providers, clients, flows, permissions, and
claim mappings. Confirm application sign-in and back up the resulting
database before switching to restore-required mode.

For an approved change to the baseline of an initialized database, set
`keycloak-configurator-script.reconcile-restored-baseline` to `"true"` and
sync the Job. Reset it to `"false"` after verification. Keep the restore
guard enabled throughout. An unavailable administrator or a mismatched Vault
credential needs a reviewed recovery, using the supported Keycloak
administrative tools. [Keycloak admin recovery](https://www.keycloak.org/server/bootstrap-admin-recovery)

Use the Keycloak Admin API for day-to-day reconciliation. The existing
app-registry reconciler already handles managed callback origins and MCP
clients. Continue to derive app clients and hostname-dependent redirects from
saved app and channel settings. Reconcile the other integration-owned records
with a realm-scoped workload identity, recording the applied revision and
errors. Keep a durable last-applied revision so a Directus interruption cannot
remove access or erase the active configuration.

## Internal configuration

| Screen | Data and ownership |
| --- | --- |
| Identity providers | Realm, enabled state, provider type, discovery/issuer URL, client ID, group mapping, and a Vault reference for the client secret. |
| Applications and clients | App and channel settings drive origins and callbacks. Edit permitted scopes, logout destinations, and rollout status through the managed app record. Keep the Internal and recovery clients out of ordinary app deletion. |
| Realm and access policy | Login defaults, allowed providers, group mappings, claim mappers, and role mappings. Show a proposed diff and require separate approval for changes that can affect administrator access. |
| Reconciliation and health | Current applied revision, per-realm results, validation errors, and a rerun of the last approved configuration. Show database and issuer health. |
| Installation and recovery | Database provider, host, port, database, TLS policy, and Vault references can be shown in Internal. Apply these through a reviewed infrastructure change with a recovery path that works without Internal. |

Store desired settings in versioned Directus collections with draft, approved,
and applied revisions and a change audit. Give the reconciler read access to
approved configuration and write access only to its receipts. Expose forms and
reconcile operations through the existing Internal GraphQL surface. Use Vault
for secret values and keep Directus records limited to references. Start with
read-only inventory and a proposed diff before giving the reconciler write
access to provider or realm policy.

## PostgreSQL on Oracle infrastructure

Directus already uses a PostgreSQL service on Oracle infrastructure. Verify
the target server version, storage and backup capacity, network route, TLS
trust, and the dedicated Keycloak database and credentials before changing the
endpoint. Both auth gateways and the redirect jobs use the same database for
app registrations and must follow the Keycloak migration.

1. Inventory the Keycloak schema, Vault database roles, and gateway-owned
   tables. Use a source-compatible logical dump and test its restore into an
   isolated PostgreSQL database. Validate Yugabyte-specific DDL, extensions,
   ownership, indexes, and constraints. Preserve Keycloak realm keys and test
   session behavior with the same Keycloak image and providers.
2. In the isolated restore, exercise Internal and external sign-in, app
   registration and reconciliation, token exchange, GraphQL, Billing, MCP,
   logout, and credentials rotation. Prove that a rebuild restores the same
   configuration. A realm JSON export does not preserve all persistent
   Keycloak state and is only a supplementary artifact.
3. For the approved cutover, stop writes before the final dump, confirm the
   restore, then change the shared database configuration and the Vault
   references together. Verify the previously tested flows before reopening
   application writes. Keep the source recoverable. If the target accepts
   writes, plan how to preserve them before switching back.

[Keycloak database configuration](https://www.keycloak.org/server/db) ·
[Keycloak realm export limitations](https://www.keycloak.org/server/importExport) ·
[PostgreSQL logical restore](https://www.postgresql.org/docs/current/app-pgrestore.html)
