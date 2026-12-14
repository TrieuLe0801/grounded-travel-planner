"""Safe mocked checks for the host-local weather setting command."""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "set_weather_mode_macos.sh"


def _host(tmp_path: Path) -> tuple[dict[str, str], Path, Path, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uname").write_text(
        '#!/bin/sh\ncase "$1" in -s) echo Darwin;; -m) echo arm64;; esac\n'
    )
    (bin_dir / "stat").write_text("#!/bin/sh\necho 600\n")
    docker_log = tmp_path / "docker-args"
    (bin_dir / "docker").write_text(
        '#!/bin/sh\nprintf "%s\\n" "$@" > "$MOCK_DOCKER_LOG"\n'
    )
    for path in bin_dir.iterdir():
        path.chmod(0o700)

    env_file = tmp_path / "deployment.env"
    env_file.write_text("OTHER_SETTING=kept\nGTP_WEATHER_MODE=old\n")
    env_file.chmod(0o600)
    data_dir = tmp_path / "data"
    (data_dir / "postgres").mkdir(parents=True)
    config = tmp_path / "deploy.env"
    config.write_text(f'GTP_DEPLOY_ENV_FILE="{env_file}"\nGTP_DATA_DIR="{data_dir}"\n')
    config.chmod(0o600)

    environment = os.environ.copy()
    environment.update(
        {
            "PATH": f"{bin_dir}:{environment['PATH']}",
            "GTP_DEPLOY_CONFIG": str(config),
            "MOCK_DOCKER_LOG": str(docker_log),
        }
    )
    return environment, env_file, docker_log, config


@pytest.mark.parametrize(
    ("arguments", "stored"),
    [
        ([], "noncommercial"),
        (["off"], ""),
        (["noncommercial"], "noncommercial"),
        (["commercial"], "commercial"),
    ],
)
def test_updates_mode_and_constructs_compose_command_without_printing_value(
    tmp_path: Path, arguments: list[str], stored: str
) -> None:
    environment, env_file, docker_log, _ = _host(tmp_path)

    result = subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        cwd=ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert f"GTP_WEATHER_MODE={stored}\n" in env_file.read_text()
    assert "OTHER_SETTING=kept\n" in env_file.read_text()
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    if stored:
        assert stored not in result.stdout
    assert "GTP_WEATHER_MODE" not in result.stdout
    args = docker_log.read_text().splitlines()
    assert args == [
        "compose",
        "--project-name",
        "grounded-travel-planner",
        "--project-directory",
        str(ROOT),
        "--env-file",
        str(env_file),
        "--file",
        str(ROOT / "compose.yaml"),
        "up",
        "--detach",
        "--no-deps",
        "--force-recreate",
        "app",
    ]


@pytest.mark.parametrize("arguments", [["invalid"], ["commercial", "extra"]])
def test_rejects_invalid_arguments_without_touching_environment(
    tmp_path: Path, arguments: list[str]
) -> None:
    environment, env_file, docker_log, _ = _host(tmp_path)
    before = env_file.read_text()

    result = subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        cwd=ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2
    assert env_file.read_text() == before
    assert not docker_log.exists()
    assert "Usage:" in result.stderr
