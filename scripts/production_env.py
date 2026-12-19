"""Transfer only production settings to Actions and render the Mac deploy file."""

from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

REPO = "TrieuLe0801/grounded-travel-planner"
CONFIG = "CITEDTRIP_PROD_CONFIG"
SOURCE = "CITEDTRIP_DEPLOY_SOURCE"
SECRET_PREFIX = "CITEDTRIP_PROD_"
SECRETS = frozenset(
    [
        "OPENAI_API_KEY",
        "TAVILY_API_KEY",
        "BRAVE_SEARCH_API_KEY",
        "LANGSMITH_API_KEY",
        "LANGCHAIN_API_KEY",
        "GTP_OPEN_METEO_API_KEY",
        "GTP_SAVED_TOURS_POSTGRES_PASSWORD",
        "GTP_AUTH0_CLIENT_SECRET",
        "GTP_AUTH0_M2M_CLIENT_SECRET",
        "GTP_AUTH_SESSION_SECRET",
    ]
)
SETTINGS = frozenset(
    [
        "BRAVE_SEARCH_ENDPOINT",
        "GTP_AUTH0_CLIENT_ID",
        "GTP_AUTH0_ISSUER",
        "GTP_AUTH0_M2M_CLIENT_ID",
        "GTP_AUTH0_MGMT_API_AUDIENCE",
        "GTP_AUTH0_PASSWORD_CONNECTION",
        "GTP_AUTH_PUBLIC_ORIGIN",
        "GTP_BRAVE_REQUEST_LIMIT_DAILY",
        "GTP_BRAVE_REQUEST_LIMIT_MONTHLY",
        "GTP_BRAVE_SEARCH_ALLOW_PERSISTENCE",
        "GTP_CHAT_MAX_OUTPUT_TOKENS",
        "GTP_CHAT_MODEL",
        "GTP_CHAT_OLLAMA_FALLBACK_MODEL",
        "GTP_CHAT_PROVIDER",
        "GTP_COMPOSE_OLLAMA_BASE_URL",
        "GTP_COORDINATOR_MAX_OUTPUT_TOKENS",
        "GTP_COORDINATOR_MODEL",
        "GTP_COORDINATOR_OLLAMA_FALLBACK_MODEL",
        "GTP_COORDINATOR_PROVIDER",
        "GTP_MODEL_PROVIDER",
        "GTP_OLLAMA_FALLBACK_MODEL",
        "GTP_OPENAI_JSON_SCHEMA_MODELS",
        "GTP_PLANNER_MAX_OUTPUT_TOKENS",
        "GTP_PLANNER_MODEL",
        "GTP_PLANNER_OLLAMA_FALLBACK_MODEL",
        "GTP_PLANNER_PROVIDER",
        "GTP_PORT",
        "GTP_PROVIDER_OUTPUT_TOKEN_LIMIT_DAILY",
        "GTP_PROVIDER_OUTPUT_TOKEN_LIMIT_MONTHLY",
        "GTP_PROVIDER_TOKEN_LIMIT_DAILY",
        "GTP_PROVIDER_TOKEN_LIMIT_MONTHLY",
        "GTP_TAVILY_REQUEST_LIMIT_DAILY",
        "GTP_TAVILY_REQUEST_LIMIT_MONTHLY",
        "GTP_TRUSTED_PROXY_CIDRS",
        "GTP_TURN_GLOBAL_LIMIT_PER_HOUR",
        "GTP_TURN_LIMIT_PER_HOUR",
        "GTP_WEATHER_MODE",
        "LANGCHAIN_PROJECT",
        "LANGCHAIN_TRACING_V2",
        "LANGSMITH_ENDPOINT",
        "LANGSMITH_PROJECT",
        "LANGSMITH_TRACING",
        "LANGSMITH_WORKSPACE_ID",
        "OLLAMA_BASE_URL",
        "OLLAMA_PULL_MODELS",
        "VISUAL_ENRICHMENT_TIMEOUT_SECONDS",
        "VISUAL_ENRICHMENT_USER_AGENT",
    ]
)
# Production Compose or the host already owns these; it must not inherit dev paths.
HOST_MANAGED = frozenset(
    [
        "GTP_DATA_DIR",
        "GTP_DEPLOY_ENABLED",
        "GTP_DEPLOY_ENV_FILE",
        "GTP_AUTH_DB_PATH",
        "GTP_FRONTEND_DIST",
        "GTP_PROVIDER_BUDGET_DB_PATH",
        "GTP_SAVED_TOURS_BACKEND",
        "GTP_SAVED_TOURS_COOKIE_SECURE",
        "GTP_SAVED_TOURS_DB_PATH",
        "GTP_SAVED_TOURS_POSTGRES_DATABASE",
        "GTP_SAVED_TOURS_POSTGRES_HOST",
        "GTP_SAVED_TOURS_POSTGRES_PORT",
        "GTP_SAVED_TOURS_POSTGRES_USER",
    ]
)
REQUIRED_SETTINGS = frozenset(
    {
        "GTP_COORDINATOR_MODEL",
        "GTP_PLANNER_MODEL",
        "GTP_CHAT_MODEL",
        "GTP_AUTH_PUBLIC_ORIGIN",
        "GTP_OLLAMA_FALLBACK_MODEL",
    }
)
REQUIRED_SECRETS = frozenset(
    {"GTP_SAVED_TOURS_POSTGRES_PASSWORD", "GTP_AUTH_SESSION_SECRET"}
)


class ConfigurationError(Exception):
    pass


def validate(settings: dict, secrets: dict) -> None:
    if settings.keys() - SETTINGS or secrets.keys() - SECRETS:
        raise ConfigurationError("Unexpected production setting or secret name.")
    for value in (*settings.values(), *secrets.values()):
        if not isinstance(value, str) or any(ord(char) < 32 for char in value):
            raise ConfigurationError("Production values must be single-line strings.")
    for key in (
        "BRAVE_SEARCH_ENDPOINT",
        "GTP_AUTH_PUBLIC_ORIGIN",
        "GTP_AUTH0_ISSUER",
        "GTP_AUTH0_MGMT_API_AUDIENCE",
        "GTP_COMPOSE_OLLAMA_BASE_URL",
        "LANGSMITH_ENDPOINT",
        "OLLAMA_BASE_URL",
    ):
        if settings.get(key):
            endpoint = urlsplit(settings[key])
            if (
                endpoint.username
                or endpoint.password
                or endpoint.query
                or endpoint.fragment
            ):
                raise ConfigurationError(
                    f"{key} must not contain credentials or tokens."
                )
    missing = {
        key for key in REQUIRED_SETTINGS if not settings.get(key, "").strip()
    } | {key for key in REQUIRED_SECRETS if not secrets.get(key, "").strip()}
    if len(secrets.get("GTP_AUTH_SESSION_SECRET", "")) < 32:
        missing.add("GTP_AUTH_SESSION_SECRET")
    provider = settings.get("GTP_MODEL_PROVIDER", "openai").strip() or "openai"
    if (
        any(
            (settings.get(f"GTP_{role}_PROVIDER") or provider).strip() == "openai"
            for role in ("COORDINATOR", "PLANNER", "CHAT")
        )
        and not secrets.get("OPENAI_API_KEY", "").strip()
    ):
        missing.add("OPENAI_API_KEY")
    if not secrets.get("TAVILY_API_KEY", "").strip():
        missing.add("TAVILY_API_KEY")
    weather_mode = settings.get("GTP_WEATHER_MODE", "noncommercial").strip().casefold()
    if weather_mode not in {"", "off", "noncommercial", "commercial"}:
        raise ConfigurationError(
            "GTP_WEATHER_MODE must be off, noncommercial, or commercial"
        )
    if (
        weather_mode == "commercial"
        and not secrets.get("GTP_OPEN_METEO_API_KEY", "").strip()
    ):
        missing.add("GTP_OPEN_METEO_API_KEY")
    if (
        settings.get("GTP_AUTH0_CLIENT_ID")
        and not secrets.get("GTP_AUTH0_CLIENT_SECRET", "").strip()
    ):
        missing.add("GTP_AUTH0_CLIENT_SECRET")
    if (
        settings.get("GTP_AUTH0_M2M_CLIENT_ID")
        and not secrets.get("GTP_AUTH0_M2M_CLIENT_SECRET", "").strip()
    ):
        missing.add("GTP_AUTH0_M2M_CLIENT_SECRET")
    if missing:
        raise ConfigurationError("Missing or invalid: " + ", ".join(sorted(missing)))


def github_values() -> tuple[dict, dict]:
    manifest = json.loads(os.environ.get(CONFIG, ""))
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"settings", "secrets"}
        or not isinstance(manifest["settings"], dict)
        or not isinstance(manifest["secrets"], list)
        or any(
            not isinstance(name, str) or name not in SECRETS
            for name in manifest["secrets"]
        )
    ):
        raise ConfigurationError("Invalid production configuration manifest.")
    settings = dict(manifest["settings"])
    weather_mode = os.environ.get("GTP_WEATHER_MODE", "").strip().casefold()
    settings["GTP_WEATHER_MODE"] = weather_mode or "noncommercial"
    secrets = {
        key: os.environ.get(SECRET_PREFIX + key, "") for key in manifest["secrets"]
    }
    if any(not value for value in secrets.values()):
        raise ConfigurationError("A listed GitHub Secret is missing or empty.")
    validate(settings, secrets)
    return settings, secrets


def write_env(target: Path, settings: dict, secrets: dict) -> None:
    validate(settings, secrets)
    # Compose expands dollars inside double quotes. JSON quoting preserves the
    # other special characters, while doubling dollars prevents expansion.
    payload = "".join(
        f'{key}={json.dumps(value, ensure_ascii=False).replace("$", "$$")}\n'
        for key, value in sorted((settings | secrets).items())
    )
    fd = os.open(target, os.O_WRONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        info = os.fstat(handle.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_uid != os.getuid()
            or info.st_size
        ):
            raise ConfigurationError("The candidate must be a new protected file.")
        handle.write(payload)


def verify_compose(rendered: dict, settings: dict, secrets: dict) -> None:
    services = rendered["services"]
    app = services["app"]["environment"]
    db = services["db"]["environment"]
    expected = settings | secrets
    # Compose owns the effective app endpoint and the Ollama profile seed list.
    expected.pop("OLLAMA_BASE_URL", None)
    for escape_dollars in (True, False):
        # Canonical Compose output can double dollars so it can be loaded again.
        # Compare against a consistent representation across both services.
        def canonical(value: str, escape: bool = escape_dollars) -> str:
            return value.replace("$", "$$") if escape else value

        if all(
            app.get(key) == canonical(value) for key, value in expected.items()
        ) and (
            db.get("POSTGRES_PASSWORD")
            == canonical(secrets["GTP_SAVED_TOURS_POSTGRES_PASSWORD"])
        ):
            return
    raise ConfigurationError(
        "Resolved Compose configuration differs from GitHub settings."
    )


def compose_values(path: Path) -> dict[str, str]:
    path = path.expanduser().resolve(strict=True)
    if not path.is_file() or stat.S_IMODE(path.stat().st_mode) not in (0o400, 0o600):
        raise ConfigurationError("Use the protected production dotenv file, not local.")
    # Inspect Compose's resolved env_file with an isolated configuration. Capture
    # output without echoing values or propagating Docker error details.
    with tempfile.TemporaryDirectory(prefix="citedtrip-env-check-") as folder:
        work = Path(folder)
        spec = work / "compose.json"
        spec.write_text(
            json.dumps(
                {
                    "services": {
                        "check": {
                            "image": "alpine:latest",
                            "env_file": [str(path).replace("$", "$$")],
                            "environment": {"CITEDTRIP_DOLLAR_PROBE": "$$"},
                        }
                    }
                }
            ),
            encoding="utf-8",
        )
        shell = {
            key: value
            for key, value in os.environ.items()
            if key not in SETTINGS | SECRETS | HOST_MANAGED
            and not key.startswith("COMPOSE_")
        }
        result = subprocess.run(
            [
                "docker",
                "compose",
                "--project-directory",
                str(work),
                "--env-file",
                str(path),
                "--file",
                str(spec),
                "config",
                "--format",
                "json",
            ],
            capture_output=True,
            check=True,
            env=shell,
            text=True,
        )
    values = json.loads(result.stdout)["services"]["check"]["environment"]
    probe = values.pop("CITEDTRIP_DOLLAR_PROBE")
    if probe not in ("$", "$$"):
        raise ConfigurationError("Unexpected Compose environment encoding.")
    if probe == "$$":
        return {
            key: value.replace("$$", "$") if value is not None else None
            for key, value in values.items()
        }
    return values


def gh_set(kind: str, name: str, body: str) -> None:
    subprocess.run(
        ["gh", kind, "set", name, "--repo", REPO],
        input=body,
        capture_output=True,
        check=True,
        text=True,
    )


def prepare(path: Path, apply: bool) -> None:
    values = compose_values(path)
    unknown = values.keys() - SETTINGS - SECRETS - HOST_MANAGED
    if unknown:
        raise ConfigurationError(
            "Review unclassified names before migration: " + ", ".join(sorted(unknown))
        )
    settings = {key: values[key] or "" for key in sorted(values.keys() & SETTINGS)}
    secrets = {
        key: values[key] for key in sorted(values.keys() & SECRETS) if values[key]
    }
    validate(settings, secrets)
    if apply:
        # Do not apply a fresh manifest mid-flight over active GitHub deploys.
        # Setting it again later is supported only after explicitly switching back.
        current = subprocess.run(
            ["gh", "variable", "list", "--repo", REPO, "--json", "name,value"],
            check=True,
            capture_output=True,
            text=True,
        )
        if any(
            row["name"] == SOURCE and row["value"] == "github"
            for row in json.loads(current.stdout)
        ):
            raise ConfigurationError("GitHub deploy source is already active.")
        for key, value in secrets.items():
            gh_set("secret", SECRET_PREFIX + key, value)
        gh_set(
            "variable",
            CONFIG,
            json.dumps({"settings": settings, "secrets": sorted(secrets)}),
        )
    print(f"{len(settings)} production settings; {len(secrets)} secrets.")
    print(
        "Uploaded without activating deployment."
        if apply
        else "Dry run: nothing uploaded."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("managed-names")
    sub.add_parser("verify-compose")
    render = sub.add_parser("render")
    render.add_argument("file", type=Path)
    upload = sub.add_parser("prepare")
    upload.add_argument("file", type=Path)
    upload.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "render":
            write_env(args.file, *github_values())
        elif args.command == "verify-compose":
            verify_compose(json.load(sys.stdin), *github_values())
        elif args.command == "prepare":
            prepare(args.file, args.apply)
        else:
            print("\n".join(sorted(SETTINGS | SECRETS)))
    except ConfigurationError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (OSError, TypeError, ValueError, KeyError, subprocess.CalledProcessError):
        print(
            "Production configuration failed; no values are printed.", file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
