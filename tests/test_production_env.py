"""Offline checks for the production-only GitHub configuration handoff."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from scripts import production_env as production

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = {
    "GTP_AUTH_PUBLIC_ORIGIN": "https://example.test",
    "GTP_COORDINATOR_MODEL": "demo",
    "GTP_PLANNER_MODEL": "demo",
    "GTP_CHAT_MODEL": "demo",
    "GTP_OLLAMA_FALLBACK_MODEL": "demo",
}
SECRETS = {
    "OPENAI_API_KEY": "fixture-openai",
    "TAVILY_API_KEY": "fixture-tavily",
    "GTP_AUTH_SESSION_SECRET": "fixture-session-secret-at-least-32",
    "GTP_SAVED_TOURS_POSTGRES_PASSWORD": "fixture-db",
}


def github_env():
    return {
        production.CONFIG: json.dumps(
            {"settings": SETTINGS, "secrets": sorted(SECRETS)}
        ),
        "GTP_WEATHER_MODE": "noncommercial",
        **{production.SECRET_PREFIX + key: value for key, value in SECRETS.items()},
    }


def test_import_separates_secrets_and_does_not_activate(
    monkeypatch, tmp_path, capsys
) -> None:
    fake = {**SETTINGS, **SECRETS, "GTP_DATA_DIR": "/host/private"}
    monkeypatch.setattr(production, "compose_values", lambda _: fake)
    monkeypatch.setattr(
        production.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, stdout="[]"),
    )
    calls = []
    monkeypatch.setattr(production, "gh_set", lambda *args: calls.append(args))
    production.prepare(tmp_path / "prod.env", False)
    assert calls == []

    production.prepare(tmp_path / "prod.env", True)
    assert {c[1]: c[2] for c in calls[:-1]} == {
        production.SECRET_PREFIX + key: value for key, value in SECRETS.items()
    }
    assert all(call[0] == "secret" for call in calls[:-1])
    assert calls[-1][:2] == ("variable", production.CONFIG)
    assert json.loads(calls[-1][2]) == {
        "settings": SETTINGS,
        "secrets": sorted(SECRETS),
    }
    output = capsys.readouterr().out
    assert not any(value in output for value in SECRETS.values())


def test_unknown_and_credentials_in_a_url_are_rejected(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        production,
        "compose_values",
        lambda _: {**SETTINGS, **SECRETS, "UNCLASSIFIED_TOKEN": "not-printed"},
    )
    with pytest.raises(production.ConfigurationError, match="UNCLASSIFIED_TOKEN"):
        production.prepare(tmp_path / "prod.env", True)
    with pytest.raises(production.ConfigurationError, match="credentials"):
        production.validate(
            {**SETTINGS, "OLLAMA_BASE_URL": "https://a:b@host"}, SECRETS
        )


def test_missing_secret_and_changed_compose_values_are_rejected(monkeypatch) -> None:
    for key, value in github_env().items():
        monkeypatch.setenv(key, value)
    effective_settings = SETTINGS | {"GTP_WEATHER_MODE": "noncommercial"}
    assert production.github_values() == (effective_settings, SECRETS)
    monkeypatch.delenv(production.SECRET_PREFIX + "TAVILY_API_KEY")
    with pytest.raises(production.ConfigurationError, match="Secret"):
        production.github_values()

    rendered = {
        "services": {
            "app": {"environment": effective_settings | SECRETS},
            "db": {
                "environment": {
                    "POSTGRES_PASSWORD": SECRETS["GTP_SAVED_TOURS_POSTGRES_PASSWORD"]
                }
            },
        }
    }
    production.verify_compose(rendered, effective_settings, SECRETS)
    rendered["services"]["app"]["environment"]["GTP_CHAT_MODEL"] = "inherited-local"
    with pytest.raises(production.ConfigurationError, match="differs"):
        production.verify_compose(rendered, effective_settings, SECRETS)


def test_weather_mode_uses_existing_repository_variable_with_safe_fallback(
    monkeypatch,
) -> None:
    environment = github_env()
    config = json.loads(environment[production.CONFIG])
    config["settings"]["GTP_WEATHER_MODE"] = "off"
    environment[production.CONFIG] = json.dumps(config)
    for key, value in environment.items():
        monkeypatch.setenv(key, value)

    assert production.github_values()[0]["GTP_WEATHER_MODE"] == "noncommercial"

    monkeypatch.setenv("GTP_WEATHER_MODE", "off")
    assert production.github_values()[0]["GTP_WEATHER_MODE"] == "off"

    monkeypatch.delenv("GTP_WEATHER_MODE")
    assert production.github_values()[0]["GTP_WEATHER_MODE"] == "noncommercial"

    monkeypatch.setenv("GTP_WEATHER_MODE", "invalid")
    with pytest.raises(production.ConfigurationError, match="GTP_WEATHER_MODE"):
        production.github_values()


def test_weather_mode_is_an_explicit_workflow_variable() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text()
    assert (
        "GTP_WEATHER_MODE: ${{ vars.GTP_WEATHER_MODE || 'noncommercial' }}" in workflow
    )


def test_commercial_weather_requires_key_and_modes_are_bounded() -> None:
    with pytest.raises(production.ConfigurationError, match="GTP_OPEN_METEO_API_KEY"):
        production.validate({**SETTINGS, "GTP_WEATHER_MODE": "commercial"}, SECRETS)
    with pytest.raises(production.ConfigurationError, match="GTP_WEATHER_MODE"):
        production.validate({**SETTINGS, "GTP_WEATHER_MODE": "unexpected"}, SECRETS)


def test_readme_has_concise_github_setup_without_service_key_catalog() -> None:
    readme = (ROOT / "README.md").read_text()

    assert "Settings > Secrets and variables > Actions" in readme
    assert "CITEDTRIP_DEPLOY_SOURCE" in readme
    assert "CITEDTRIP_PROD_CONFIG" in readme
    assert "Variables:" in readme
    assert "Secrets:" in readme
    assert "CITEDTRIP_PROD_<KEY>" in readme
    assert "GTP_WEATHER_MODE" in readme
    assert "noncommercial" in readme
    assert "never send secret values to the bot" in readme.lower()
    assert "OPENAI_API_KEY" not in readme
    assert "GTP_AUTH0_CLIENT_SECRET" not in readme
    assert "Host-managed or derived keys" not in readme
    assert "The deploy job requires an online Apple Silicon Mac runner" not in readme


def test_render_uses_only_a_fresh_protected_file(tmp_path) -> None:
    candidate = tmp_path / "new.env"
    candidate.touch(mode=0o600)
    production.write_env(candidate, SETTINGS, SECRETS)
    assert 'OPENAI_API_KEY="fixture-openai"' in candidate.read_text(encoding="utf-8")
    with pytest.raises(production.ConfigurationError, match="protected"):
        production.write_env(candidate, SETTINGS, SECRETS)


@pytest.mark.parametrize(
    ("case", "exit_code"),
    [("host", 0), ("success", 0), ("missing", 1), ("schema", 1), ("health", 1)],
)
def test_mac_deployment_uses_last_healthy_config(tmp_path, case, exit_code):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    (workspace / "compose.yaml").touch()
    (workspace / "Dockerfile").touch()
    (workspace / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
    local = workspace / ".env"
    local.write_text("LOCAL_SENTINEL=untouched\n", encoding="utf-8")

    settings = tmp_path / "protected"
    settings.mkdir()
    (settings / "postgres").mkdir()
    old = settings / "prod.env"
    old.write_text("PREVIOUS=healthy\n", encoding="utf-8")
    old.chmod(0o600)
    config = settings / "deploy.env"
    config.write_text(
        f"GTP_DEPLOY_ENABLED=true\nGTP_DEPLOY_ENV_FILE={old}\n"
        f"GTP_DATA_DIR={settings}\n",
        encoding="utf-8",
    )
    config.chmod(0o600)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()

    def executable(name: str, body: str) -> None:
        path = bin_dir / name
        path.write_text("#!/usr/bin/env bash\n" + body + "\n", encoding="utf-8")
        path.chmod(0o700)

    executable("uname", '[[ "$1" == "-s" ]] && echo Darwin || echo arm64')
    executable("stat", "echo 600")
    executable("curl", "exit 0")
    executable(
        "docker",
        """
case "$1" in
  info) exit 0 ;;
  inspect)
    if [[ "${*: -1}" == "db-id" ]]; then echo healthy; else echo old-image; fi
    exit 0 ;;
  image) exit 0 ;;
  compose) ;;
  *) exit 6 ;;
esac
shift
for i in {1..4}; do
  if [[ "$1" == "--env-file" ]]; then envfile="$2"; fi
  shift 2
done
[[ "$envfile" == "$GTP_COMPOSE_APP_ENV_FILE" ]] || exit 7
printf '%s %s\\n' "${envfile##*/}" "$*" >> "$CMD_LOG"
case "$1" in
  config)
    if [[ "$2" == "--format" ]]; then printf '%s' "$TEST_COMPOSE_JSON"; fi ;;
  ps)
    if [[ "${*: -1}" == "db" ]]; then echo db-id; else echo old-app; fi ;;
  run) [[ "$CASE" != schema ]] || exit 8 ;;
  up)
    if [[ "$CASE" == health && "$envfile" == *.candidate.* ]]; then exit 9; fi ;;
  port) echo 127.0.0.1:8503 ;;
esac
""",
    )
    cmd_log = tmp_path / "command.log"
    env = {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "GTP_DEPLOY_CONFIG": str(config),
        "GITHUB_ACTIONS": "true",
        "GITHUB_REF": "refs/heads/main",
        "CASE": case,
        "CMD_LOG": str(cmd_log),
        "CITEDTRIP_DEPLOY_SOURCE": "host" if case == "host" else "github",
        "TEST_COMPOSE_JSON": json.dumps(
            {
                "services": {
                    "app": {
                        "environment": SETTINGS
                        | {"GTP_WEATHER_MODE": "noncommercial"}
                        | SECRETS
                    },
                    "db": {
                        "environment": {
                            "POSTGRES_PASSWORD": SECRETS[
                                "GTP_SAVED_TOURS_POSTGRES_PASSWORD"
                            ]
                        }
                    },
                }
            }
        ),
        **github_env(),
    }
    if case == "missing":
        del env["CITEDTRIP_PROD_TAVILY_API_KEY"]
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/deploy_macos.sh"), str(workspace)],
        env=env,
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.returncode == exit_code, result.stderr
    assert local.read_text(encoding="utf-8") == "LOCAL_SENTINEL=untouched\n"
    assert not list(settings.glob("*.candidate.*"))
    assert not any(value in result.stdout + result.stderr for value in SECRETS.values())
    commands = cmd_log.read_text(encoding="utf-8") if cmd_log.exists() else ""
    if case == "success":
        assert 'GTP_CHAT_MODEL="demo"' in old.read_text(encoding="utf-8")
        assert ".candidate." in commands
    else:
        assert old.read_text(encoding="utf-8") == "PREVIOUS=healthy\n"
    if case == "health":
        assert "prod.env up --detach --no-deps --no-build --force-recreate" in commands
    if case in {"schema", "missing"}:
        assert " up " not in commands
