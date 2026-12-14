#!/usr/bin/env bash

set -Eeuo pipefail

fail() {
    printf 'Weather mode update failed: %s\n' "$1" >&2
    exit 1
}

usage() {
    printf 'Usage: %s [off|noncommercial|commercial]\n' "$0" >&2
    exit 2
}

[[ "$#" -le 1 ]] || usage
mode="noncommercial"
if [[ "$#" -eq 1 ]]; then
    case "$1" in
        off) mode="" ;;
        noncommercial|commercial) mode="$1" ;;
        *) usage ;;
    esac
fi

[[ "$(uname -s)" == "Darwin" && "$(uname -m)" == "arm64" ]] || \
    fail "run this on the Apple Silicon Mac deployment host."

config_file="${GTP_DEPLOY_CONFIG:-$HOME/.config/grounded-travel-planner/deploy.env}"
[[ -f "$config_file" && ! -L "$config_file" ]] || fail "local deploy config is unavailable."
config_mode="$(stat -f '%Lp' "$config_file")"
[[ "$config_mode" == "600" || "$config_mode" == "400" ]] || \
    fail "local deploy config must have mode 600 or 400."

# This is the same trusted, host-local config sourced by deploy_macos.sh.
# shellcheck disable=SC1090
. "$config_file"
[[ -n "${GTP_DEPLOY_ENV_FILE:-}" && -n "${GTP_DATA_DIR:-}" ]] || \
    fail "deploy config is missing required paths."
[[ "$GTP_DEPLOY_ENV_FILE" = /* && "$GTP_DATA_DIR" = /* ]] || \
    fail "deploy paths must be absolute."
[[ -f "$GTP_DEPLOY_ENV_FILE" && ! -L "$GTP_DEPLOY_ENV_FILE" ]] || \
    fail "deployment environment file is unavailable."
[[ -d "$GTP_DATA_DIR/postgres" ]] || fail "PostgreSQL data directory is unavailable."
env_mode="$(stat -f '%Lp' "$GTP_DEPLOY_ENV_FILE")"
[[ "$env_mode" == "600" || "$env_mode" == "400" ]] || \
    fail "deployment environment file must have mode 600 or 400."

workspace="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
export GTP_DEPLOY_ENV_FILE GTP_DATA_DIR
python3 - "$GTP_DEPLOY_ENV_FILE" "$mode" <<'PY'
import os
import stat
import sys
import tempfile
from pathlib import Path

path = Path(sys.argv[1])
mode = sys.argv[2]
content = path.read_text()
lines = content.splitlines(keepends=True)
matches = [
    index
    for index, line in enumerate(lines)
    if line.split("#", 1)[0].split("=", 1)[0].strip() == "GTP_WEATHER_MODE"
]
if len(matches) > 1:
    raise SystemExit("Weather mode update failed: duplicate setting in deployment environment.")
newline = "GTP_WEATHER_MODE=" + mode + "\n"
if matches:
    index = matches[0]
    had_newline = lines[index].endswith(("\n", "\r"))
    lines[index] = newline if had_newline else newline.rstrip("\n")
else:
    if lines and not lines[-1].endswith(("\n", "\r")):
        lines[-1] += "\n"
    lines.append(newline)

permissions = stat.S_IMODE(path.stat().st_mode)
fd, temporary = tempfile.mkstemp(prefix=".weather-mode-", dir=path.parent)
try:
    with os.fdopen(fd, "w") as stream:
        stream.writelines(lines)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, permissions)
    os.replace(temporary, path)
except BaseException:
    try:
        os.unlink(temporary)
    except FileNotFoundError:
        pass
    raise
PY

docker compose \
    --project-name grounded-travel-planner \
    --project-directory "$workspace" \
    --env-file "$GTP_DEPLOY_ENV_FILE" \
    --file "$workspace/compose.yaml" \
    up --detach --no-deps --force-recreate app >/dev/null 2>&1 || \
    fail "Compose could not recreate the app service."

printf 'Weather setting updated and app service recreated.\n'
