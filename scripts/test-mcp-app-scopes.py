import copy
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import unittest
import urllib.parse

import yaml

manifest = Path(__file__).resolve().parents[1] / "manifests" / "10-auth-gateway-sync-apps.yaml"
config = next(doc for doc in yaml.safe_load_all(manifest.read_text()) if doc.get("kind") == "ConfigMap")
functions = {}
exec(compile(config["data"]["mcp_app_scopes.py"], str(manifest), "exec"), functions)


class FakeKeycloak:
    def __init__(self):
        self.client = None
        self.scopes = {}
        self.mappers = {}
        self.attached = set()
        self.writes = []

    def request(self, method, url, token=None, body=None):
        path = urllib.parse.urlsplit(url).path.removeprefix("/realms/internal")
        if method != "GET":
            self.writes.append((method, path))
        if path == "/clients":
            if method == "POST":
                self.client = dict(body, id="client")
            result = [self.client] if self.client else []
        elif path == "/client-scopes":
            if method == "POST":
                scope_id = f"scope-{len(self.scopes)}"
                self.scopes[scope_id] = dict(body, id=scope_id)
                self.mappers[scope_id] = []
            result = list(self.scopes.values())
        elif path == "/clients/client/optional-client-scopes":
            result = [self.scopes[scope_id] for scope_id in sorted(self.attached)]
        elif path.startswith("/clients/client/optional-client-scopes/"):
            scope_id = path.split("/")[-1]
            if method == "PUT":
                self.attached.add(scope_id)
            elif method == "DELETE":
                self.attached.remove(scope_id)
            result = None
        else:
            parts = path.split("/")
            scope_id = parts[2]
            result = self.mappers[scope_id]
            if method == "POST":
                result.append(dict(body, id=f"mapper-{len(result)}"))
            elif method == "PUT":
                index = next(i for i, mapper in enumerate(result) if mapper["id"] == body["id"])
                result[index] = dict(body)
        return 200, copy.deepcopy(result)


class McpAppScopesTest(unittest.TestCase):
    def test_ineligible_app_origin_does_not_block_other_scopes(self):
        items = [
            {"slug": "dev", "base_url": "http://localhost:3000"},
            {"slug": "internal-preview", "base_url": "https://internal-preview.example.test"},
        ]

        def redirect_entries(value):
            if not value.startswith("https://"):
                raise ValueError("Only HTTPS app URLs can become Keycloak redirects")
            return [value]

        warnings = StringIO()
        with redirect_stderr(warnings):
            resources = functions["app_resources"](items, bool, redirect_entries)
        self.assertEqual(resources, {"mcp:internal-preview": "https://internal-preview.example.test/mcp"})
        self.assertIn("scope skipped for dev", warnings.getvalue())

    def test_generates_distinct_scopes_and_preserves_manual_clients(self):
        items = [
            {"slug": "internal", "base_url": "https://internal.example.test"},
            {"slug": "internal-preview", "base_url": "https://internal-preview.example.test/"},
            {"slug": "disabled", "base_url": "https://disabled.example.test", "enabled": False},
        ]
        resources = functions["app_resources"](items, bool, lambda value: [value.rstrip("/")])
        self.assertEqual(resources, {
            "mcp:internal": "https://internal.example.test/mcp",
            "mcp:internal-preview": "https://internal-preview.example.test/mcp",
        })

        api = FakeKeycloak()
        reconcile = functions["reconcile_mcp_client"]
        endpoint = "https://identity.example.test/realms/internal"
        reconcile(api.request, endpoint, "test", resources)
        self.assertEqual(len(api.attached), 2)
        self.assertEqual(api.client["attributes"]["pkce.code.challenge.method"], "S256")
        self.assertTrue(api.client["consentRequired"])
        self.assertFalse(api.client["directAccessGrantsEnabled"])
        for scope_id, row in api.scopes.items():
            self.assertTrue(any(mapper["config"].get("included.custom.audience") == resources[row["name"]]
                                for mapper in api.mappers[scope_id]))
            self.assertTrue(any(mapper["config"].get("included.client.audience") == "auth-gateway-exchange"
                                for mapper in api.mappers[scope_id]))

        api.writes.clear()
        reconcile(api.request, endpoint, "test", resources)
        self.assertFalse(api.writes)

        reconcile(api.request, endpoint, "test", {"mcp:internal-preview": resources["mcp:internal-preview"]})
        self.assertEqual(len(api.attached), 1)
        self.assertEqual(len(api.scopes), 2)


if __name__ == "__main__":
    unittest.main()
