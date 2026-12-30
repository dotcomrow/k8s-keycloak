# Manifests

This directory is organized into numbered manifests so they can be applied in order and kept readable.
Argo CD sync-wave annotations enforce the same ordering during GitOps syncs.

Apply order

kubectl apply -f manifests/01-namespace-rbac.yaml
kubectl apply -f manifests/02-keycloak-configmaps.yaml
kubectl apply -f manifests/03-vault-bootstrap-jobs.yaml
kubectl apply -f manifests/04-keycloak-app.yaml
kubectl apply -f manifests/05-admin-redirect.yaml
kubectl apply -f manifests/06-cloudflare-tunnel.yaml
kubectl apply -f manifests/07-auth-gateway.yaml
kubectl apply -f manifests/10-auth-gateway-sync-apps.yaml

Notes
- The `vault` namespace (and Vault itself) must already exist before applying the vault bootstrap jobs.
- The Yugabyte services referenced by the vault bootstrap job must already be running.

What lives where
- 01-namespace-rbac.yaml: keycloak namespace, service account, and vault job status RBAC.
- 02-keycloak-configmaps.yaml: keycloak client, role, and token exchange configuration.
- 03-vault-bootstrap-jobs.yaml: vault/Yugabyte bootstrap jobs for Keycloak.
- 04-keycloak-app.yaml: keycloak services and deployment.
- 05-admin-redirect.yaml: admin redirect config, services, and deployment.
- 06-cloudflare-tunnel.yaml: Cloudflare Tunnel deployment and External Secrets wiring for Keycloak.
- 07-auth-gateway.yaml: dual login callback/auth gateway services (external + internal realms) with DB-backed allowed app config APIs (image from GHCR `keycloak-auth-gateway` repo), plus a pre-deploy schema-guard hook job that normalizes `auth_gateway_allowed_apps.base_urls` before gateway rollouts.
- 08-auth-gateway-apisix-route.example.yaml: optional APISIX route examples for exposing `login.suncoast.systems` (external realm) and `login-internal.suncoast.systems` (internal realm).
- 10-auth-gateway-sync-apps.yaml: bootstrap + scheduled sync that reconciles auth-gateway allowed apps from the module registry service.

## Preview billing OIDC client

The Keycloak configurator imports `platform-billing-preview.json` into the external realm and applies its client secret from the Vault-injected `client-secret-platform-billing-preview` file. The client uses the existing external realm browser flow, authorization code with PKCE, and an exact preview callback.

Before syncing, add a version to the Google Secret Manager entry `keycloak-client-secret-platform-billing-preview` and verify the existing sync has populated the `value` field at `secret/data/keycloak-client-secret-platform-billing-preview`. The Vault init container reads that entry during installation, and the billing workload reads the same value.

## Production billing OIDC client

The external realm also registers `platform-billing-production` with its own
credential and exact callback `https://billing.suncoast.systems/auth/callback`.
It uses the external realm browser flow and authorization code with S256 PKCE.

Before synchronizing this manifest, create a version of
`keycloak-client-secret-platform-billing-production` in Google Secret Manager
and verify that the sync has populated `value` at
`secret/data/keycloak-client-secret-platform-billing-production`. The
configurator reads it during installation. The production billing workload
must use the same credential when its sign-in routes are enabled.
