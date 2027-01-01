from pathlib import Path
import unittest

import yaml

manifest = Path(__file__).resolve().parents[1] / "manifests" / "10-auth-gateway-sync-apps.yaml"
config = next(doc for doc in yaml.safe_load_all(manifest.read_text()) if doc.get("kind") == "ConfigMap")
functions = {}
exec(compile(config["data"]["app_logout_redirects.py"], str(manifest), "exec"), functions)
logout_redirects = functions["logout_redirects"]

suffixes = ["example.test"]


class AppLogoutRedirectsTest(unittest.TestCase):
    def test_persisted_apps_supply_current_production_and_preview_urls(self):
        apps = [
            {"enabled": True, "base_url": "https://renamed--app.example.test",
             "base_urls": ["https://renamed--app.example.test/", "https://preview.example.test:443/"]},
            {"enabled": True, "base_url": "https://another.example.test/"},
            {"enabled": False, "base_url": "https://old.example.test/"},
        ]
        self.assertEqual(
            logout_redirects("+##https://home.example.test/", apps, suffixes).split("##"),
            ["+", "https://home.example.test/", "https://another.example.test/",
             "https://preview.example.test/", "https://renamed--app.example.test/"],
        )
        self.assertEqual(logout_redirects("+", apps[1:], suffixes), "+##https://another.example.test/")

    def test_only_approved_https_app_roots_are_added(self):
        invalid = [
            "https://other.test/", "https://example.test.other.test/", "https://notexample.test/",
            "http://app.example.test/", "https://app.example.test:8443/",
            "https://other.test@app.example.test/", "https://app.example.test/redirect",
            "https://app.example.test/?redirect=elsewhere", "https://app.example.test/#page",
            "https://*.example.test/", r"https://elsewhere\app.example.test/",
        ]
        apps = [{"enabled": True, "base_urls": invalid + ["https://app.example.test/"]}]
        self.assertEqual(logout_redirects(None, apps, suffixes), "+##https://app.example.test/")
        self.assertEqual(logout_redirects("-", apps, suffixes), "-")


if __name__ == "__main__":
    unittest.main()
