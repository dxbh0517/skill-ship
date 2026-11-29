"""Fixture tests for skills/ship/scripts/detect.py (stdlib only, no network)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "skills", "ship", "scripts", "detect.py")
sys.path.insert(0, os.path.dirname(SCRIPT))
import detect  # noqa: E402

HAS_GIT = shutil.which("git") is not None


def write(root, path, text=""):
    full = os.path.join(root, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text)


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def run_cli(root, *flags):
    out = subprocess.run([sys.executable, SCRIPT, root, *flags],
                         capture_output=True, text=True, check=True)
    return out.stdout


class Fixture(unittest.TestCase):
    def setUp(self):
        base = tempfile.mkdtemp(prefix="ship-detect-")
        self.addCleanup(shutil.rmtree, base, True)
        self.root = os.path.join(base, "app")
        os.mkdir(self.root)


class DeployTests(Fixture):
    def test_hosts(self):
        write(self.root, "vercel.json", "{}")
        write(self.root, "web/netlify.toml", "")
        write(self.root, "api/fly.toml", "app = 'x'")
        hosts = {(d["host"], d["file"]) for d in detect.detect(self.root)["deploy"]}
        self.assertIn(("Vercel", "vercel.json"), hosts)
        self.assertIn(("Netlify", os.path.join("web", "netlify.toml")), hosts)
        self.assertIn(("Fly", os.path.join("api", "fly.toml")), hosts)

    def test_vercel_linked(self):
        write(self.root, ".vercel/project.json", "{}")
        hosts = [d["host"] for d in detect.detect(self.root)["deploy"]]
        self.assertIn("Vercel (linked)", hosts)

    def test_empty_repo(self):
        r = detect.detect(self.root)
        for key in ("deploy", "migrations", "databases", "compose", "mobile", "scripts"):
            self.assertEqual(r[key], [], key)
        self.assertIsNone(r["ship_file"])
        self.assertIn("(none found)", detect.human(r))

    def test_ship_file(self):
        write(self.root, ".ship.md", "# Ship\n")
        self.assertEqual(detect.detect(self.root)["ship_file"], ".ship.md")


class MigrationTests(Fixture):
    def tools(self):
        return {m["tool"]: m for m in detect.detect(self.root)["migrations"]}

    def test_prisma_with_migrations(self):
        write(self.root, "prisma/schema.prisma", "datasource db {}")
        write(self.root, "prisma/migrations/20260101_init/migration.sql", "create table a();")
        write(self.root, "prisma/migrations/migration_lock.toml", "")
        tools = self.tools()
        self.assertEqual(tools["Prisma"]["deploy_cmd"], "prisma migrate deploy")
        self.assertEqual(tools["Prisma"]["file"], os.path.join("prisma", "schema.prisma"))
        self.assertNotIn("SQL files", tools)

    def test_drizzle(self):
        write(self.root, "drizzle.config.ts", "export default {}")
        self.assertEqual(self.tools()["Drizzle"]["deploy_cmd"], "drizzle-kit migrate")

    def test_supabase(self):
        write(self.root, "supabase/config.toml", "")
        write(self.root, "supabase/migrations/20260101_init.sql", "")
        tools = self.tools()
        self.assertEqual(tools["Supabase"]["deploy_cmd"], "supabase db push")
        self.assertNotIn("SQL files", tools)

    def test_alembic(self):
        write(self.root, "alembic.ini", "[alembic]")
        self.assertEqual(self.tools()["Alembic"]["deploy_cmd"], "alembic upgrade head")

    def test_plain_sql_and_package_scripts(self):
        write(self.root, "db/migrations/001.sql", "")
        write(self.root, "package.json", json.dumps(
            {"scripts": {"build": "x", "db:migrate": "y", "deploy": "z"}}))
        self.assertIn("SQL files", self.tools())
        scripts = {s["script"] for s in detect.detect(self.root)["scripts"]}
        self.assertEqual(scripts, {"db:migrate", "deploy"})

    def test_bad_package_json(self):
        write(self.root, "package.json", "not json")
        write(self.root, "a/package.json", "[]")
        self.assertEqual(detect.detect(self.root)["scripts"], [])


class ComposeTests(Fixture):
    def test_compose(self):
        write(self.root, "docker-compose.yml", "services: {}")
        r = detect.detect(self.root)
        self.assertEqual(r["compose"], ["docker-compose.yml"])
        # docker may or may not exist; either a list or an "unknown" note.
        self.assertTrue(isinstance(r["containers"], list)
                        or r["containers"].startswith("unknown"))

    def test_no_compose_no_docker_call(self):
        self.assertEqual(detect.detect(self.root)["containers"], [])


class MobileTests(Fixture):
    def test_ios_and_android(self):
        os.makedirs(os.path.join(self.root, "ios", "App.xcodeproj"))
        write(self.root, "ios/fastlane/Fastfile", "lane :beta do end")
        write(self.root, "android/app/build.gradle",
              "plugins { id 'com.android.application' }")
        write(self.root, "android/build.gradle", "buildscript {}")
        write(self.root, "codemagic.yaml", "workflows: {}")
        write(self.root, "eas.json", "{}")
        mobile = {(m["tool"], m["file"]) for m in detect.detect(self.root)["mobile"]}
        self.assertIn(("Xcode project", os.path.join("ios", "App.xcodeproj")), mobile)
        self.assertIn(("fastlane", os.path.join("ios", "fastlane", "Fastfile")), mobile)
        self.assertIn(("Android (Gradle app)", os.path.join("android", "app", "build.gradle")), mobile)
        self.assertNotIn(("Android (Gradle app)", os.path.join("android", "build.gradle")), mobile)
        self.assertIn(("Codemagic", "codemagic.yaml"), mobile)
        self.assertIn(("EAS", "eas.json"), mobile)


@unittest.skipUnless(HAS_GIT, "git not installed")
class UpstreamTests(Fixture):
    def test_fork_upstream(self):
        git(self.root, "init", "-q")
        git(self.root, "remote", "add", "origin", "https://github.com/me/app.git")
        git(self.root, "remote", "add", "upstream", "https://github.com/org/app.git")
        self.assertEqual(detect.detect(self.root)["upstream"], "https://github.com/org/app.git")

    def test_upstream_credentials_stripped(self):
        git(self.root, "init", "-q")
        git(self.root, "remote", "add", "upstream",
            "https://x-access-token:TOKEN123@github.com/org/app.git")
        self.assertEqual(detect.detect(self.root)["upstream"], "https://github.com/org/app.git")
        self.assertNotIn("TOKEN123", run_cli(self.root))
        self.assertNotIn("TOKEN123", run_cli(self.root, "--json"))

    def test_clean_remote_forms(self):
        cases = {
            "https://x-access-token:T1@github.com/org/app.git?token=Q1": "https://github.com/org/app.git",
            "https://u:p@ss@github.com/org/app.git#frag": "https://github.com/org/app.git",
            "ssh://git:T2@github.com/org/app.git": "ssh://github.com/org/app.git",
            "https://u:p/w@github.com/org/app.git": "https://github.com/org/app.git",
            "https://u:p%40q@github.com/org/app.git": "https://github.com/org/app.git",
            "secrettoken@github.com:org/app.git": "github.com:org/app.git",
            "git@github.com:org/app.git": "github.com:org/app.git",
            "https://github.com/org/app.git": "https://github.com/org/app.git",
        }
        for raw, want in cases.items():
            self.assertEqual(detect.clean_remote(raw), want, raw)

    def test_upstream_scp_and_query_secrets_never_printed(self):
        git(self.root, "init", "-q")
        git(self.root, "remote", "add", "upstream", "secrettoken@github.com:org/app.git")
        for out in (run_cli(self.root), run_cli(self.root, "--json")):
            self.assertNotIn("secrettoken", out)
        git(self.root, "remote", "set-url", "upstream", "https://github.com/org/app.git?token=QUERYSECRET")
        for out in (run_cli(self.root), run_cli(self.root, "--json")):
            self.assertNotIn("QUERYSECRET", out)

    def test_package_json_scripts_not_object(self):
        with open(os.path.join(self.root, "package.json"), "w") as fh:
            fh.write('{"scripts": "deploy"}')
        self.assertEqual(detect.detect(self.root)["scripts"], [])

    def test_no_upstream(self):
        git(self.root, "init", "-q")
        git(self.root, "remote", "add", "origin", "https://github.com/me/app.git")
        self.assertIsNone(detect.detect(self.root)["upstream"])


class DatabaseTests(Fixture):
    NEON = "postgres://user:SECRETPASS@ep-x.us-east-2.aws.neon.tech/db"

    def test_neon_reports_provider_and_host_without_credentials(self):
        write(self.root, ".env", f"DATABASE_URL={self.NEON}\n")
        dbs = detect.detect(self.root)["databases"]
        self.assertEqual(dbs, [{"file": ".env", "var": "DATABASE_URL",
                                "provider": "Neon", "host": "ep-x.us-east-2.aws.neon.tech"}])
        for flags in ((), ("--json",)):
            out = run_cli(self.root, *flags)
            self.assertIn("Neon", out)
            self.assertIn("ep-x.us-east-2.aws.neon.tech", out)
            self.assertNotIn("SECRETPASS", out)
            self.assertNotRegex(out, r"(?<![a-z])user(?![a-z])")
        self.assertEqual(json.loads(run_cli(self.root, "--json"))["databases"][0]["provider"], "Neon")

    def test_password_with_slash_or_hash_never_leaks(self):
        write(self.root, ".env",
              "DATABASE_URL=postgres://admin:pa/ss@db.example.neon.tech/x\n"
              "DIRECT_URL=postgres://admin:pa#ss@db.example.neon.tech/x\n")
        for flags in ((), ("--json",)):
            out = run_cli(self.root, *flags)
            self.assertNotIn("admin", out)
            self.assertNotIn("pa/ss", out)
            self.assertNotIn("pa#ss", out)
        hosts = {d["host"] for d in detect.detect(self.root)["databases"]}
        self.assertEqual(hosts, {"db.example.neon.tech"})

    def test_providers_and_mismatch_warning(self):
        write(self.root, ".env.production",
              "export DATABASE_URL='postgresql://u:p@x.proxy.rlwy.net:5432/railway'\n")
        write(self.root, "web/.env.local", 'POSTGRES_URL="postgres://u:p@ep-y.neon.tech/db"\n')
        write(self.root, ".env.example", "DATABASE_URL=postgres://u:p@example.supabase.co/db\n")
        write(self.root, ".env.test", "DATABASE_URL=file:./dev.db\nDB_URL=${FROM_ENV}\n")
        dbs = detect.detect(self.root)["databases"]
        provs = {d["provider"] for d in dbs}
        self.assertEqual(provs, {"Railway", "Neon", "SQLite (file)"})
        self.assertIn("WARNING", detect.human(detect.detect(self.root)))

    def test_local_and_other(self):
        self.assertEqual(detect.provider_for("postgres://u:p@localhost:5432/db"),
                         ("local / docker", "localhost"))
        self.assertEqual(detect.provider_for("postgres://u:p@db:5432/db"), ("local / docker", "db"))
        self.assertEqual(detect.provider_for("mysql://u:p@db.corp.example.com/db"),
                         ("other", "db.corp.example.com"))
        self.assertEqual(detect.provider_for("not a url"), ("unknown", "unparseable"))
        self.assertEqual(detect.provider_for("postgres:///db"), ("unknown", "no host"))


class CliTests(Fixture):
    def test_json_shape(self):
        write(self.root, "vercel.json", "{}")
        data = json.loads(run_cli(self.root, "--json"))
        self.assertEqual(data["deploy"][0]["host"], "Vercel")

    def test_not_a_directory(self):
        out = subprocess.run([sys.executable, SCRIPT, os.path.join(self.root, "nope")],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 2)


if __name__ == "__main__":
    unittest.main()
