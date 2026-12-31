# Keycloak deployment configuration

The startup manifests provision the database and Vault roles, then start
Keycloak and run the configurator. The public readiness gate waits for that
whole job. The configurator currently reapplies the realms, providers, browser
flows, claims, service-account roles, clients, and token-exchange policy. A
theme-only rollout also triggered that full job. On December 30 the measured
job took about 59 minutes, during which sign-in returned 503.

## First cleanup

- The Keycloak deployment, both auth gateways, the database schema guard, and
  the redirect jobs now share the `keycloak-database` ConfigMap. The values
  still target the existing database. Vault supplies credentials.
- The startup wrapper can retry database preparation and Keycloak startup.
  Schema and database resets are absent from the wrapper and sidecar.
- The two public gateway client baselines no longer enumerate Signal's old
  Research hostnames. App callback origins are taken from the app registry.
  The shared auth gateway callback and existing development and legacy entries
  remain accounted for in the baseline.

The Vault namespace still has its own Yugabyte provisioning job. It uses a
separate credential scope and provides prerequisites for a fresh install.
Move that work into the database install step when introducing a supported
PostgreSQL provider. The schema guard and app-registration SQL currently
assume the logical `keycloak` schema.

## Bootstrap and steady-state reconciliation

The installer supplies the Keycloak database endpoint and credentials, the
Vault role and trust material, the realm identities and issuer, the clients
needed to access Internal, and a recovery administrator. Keep those inputs in
GitOps and Vault so recovery works when Directus or Internal is unavailable.
Keycloak should manage its own schema migrations. Move the remaining direct SQL
administrator and Liquibase repairs into explicit, reviewed recovery runbooks
once the service-account configuration works on a restored database.

Use the Keycloak Admin API for day-to-day reconciliation. The existing
app-registry reconciler already handles managed callback origins and MCP
clients. Continue to derive app clients and hostname-dependent redirects from
saved app and channel settings. Reconcile the other integration-owned records
with a realm-scoped workload identity, recording the applied revision and
errors. Keep a durable last-applied revision so a Directus interruption cannot
remove access or erase the active configuration.

Split readiness along the same boundary. A new install must verify the
essential clients, service accounts, and authentication policy before opening
public traffic. A theme or branding rollout on an initialized deployment
should keep the existing applied policy available while optional integration
changes reconcile separately. Test bootstrap, restart, and provider outages on
an isolated deployment before relaxing the current gate.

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
