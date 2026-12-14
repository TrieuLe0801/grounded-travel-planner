#!/usr/bin/env bash

set -Eeuo pipefail

fail() {
    printf 'Mac deployment failed: %s\n' "$1" >&2
    exit 1
}

mode="deploy"
workspace_arg="${GITHUB_WORKSPACE:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
if [[ "${1:-}" == "--check" ]]; then
    mode="--check"
    shift
fi
if [[ "$#" -gt 0 ]]; then
    workspace_arg="$1"
    shift
fi
[[ "$#" -eq 0 ]] || fail "usage: $0 [--check] [workspace]"

[[ "$(uname -s)" == "Darwin" && "$(uname -m)" == "arm64" ]] || \
    fail "deployment runner must be Apple Silicon macOS."

workspace="$(cd "$workspace_arg" && pwd -P)"
config_file="${GTP_DEPLOY_CONFIG:-$HOME/.config/grounded-travel-planner/deploy.env}"

[[ -f "$workspace/compose.yaml" ]] || fail "compose.yaml is missing from workspace."
[[ -f "$workspace/Dockerfile" ]] || fail "Dockerfile is missing from workspace."
[[ -f "$config_file" ]] || fail "local deploy config is missing: $config_file"

if [[ -n "${GITHUB_SHA:-}" ]]; then
    workspace_sha="$(git -C "$workspace" rev-parse HEAD 2>/dev/null)" || \
        fail "GitHub deployment workspace is not a Git checkout."
    [[ "$workspace_sha" == "$GITHUB_SHA" ]] || \
        fail "deployment workspace does not match the verified GitHub commit."
    workspace_status="$(git -C "$workspace" status --porcelain --untracked-files=all)" || \
        fail "could not inspect GitHub deployment workspace status."
    [[ -z "$workspace_status" ]] || \
        fail "GitHub deployment workspace contains local changes."
fi

config_mode="$(stat -f '%Lp' "$config_file")"
[[ "$config_mode" == "600" || "$config_mode" == "400" ]] || \
    fail "local deploy config must have mode 600 or 400."

# The local file contains only paths and is kept outside Git.
set -a
# shellcheck disable=SC1090
. "$config_file"
set +a

[[ -n "${GTP_DEPLOY_ENV_FILE:-}" ]] || fail "GTP_DEPLOY_ENV_FILE is not set."
[[ -n "${GTP_DATA_DIR:-}" ]] || fail "GTP_DATA_DIR is not set."
[[ "$GTP_DEPLOY_ENV_FILE" = /* ]] || fail "GTP_DEPLOY_ENV_FILE must be an absolute path."
[[ "$GTP_DATA_DIR" = /* ]] || fail "GTP_DATA_DIR must be an absolute path."
[[ -f "$GTP_DEPLOY_ENV_FILE" ]] || fail "deployment .env file is missing."
[[ -d "$GTP_DATA_DIR/postgres" ]] || fail "PostgreSQL data directory is missing."

env_mode="$(stat -f '%Lp' "$GTP_DEPLOY_ENV_FILE")"
[[ "$env_mode" == "600" || "$env_mode" == "400" ]] || \
    fail "deployment .env file must have mode 600 or 400."

workspace_prefix="${workspace%/}/"
case "$GTP_DATA_DIR/" in
    "$workspace_prefix"*) fail "GTP_DATA_DIR must stay outside the checkout." ;;
esac

export GTP_DATA_DIR
export GTP_DEPLOY_ENV_FILE
export DOCKER_BUILDKIT=1

if [[ "$mode" == "deploy" ]]; then
    [[ "${GTP_DEPLOY_ENABLED:-false}" == "true" ]] || \
        fail "deployment is disabled on this host."
fi

saved_env_file="$GTP_DEPLOY_ENV_FILE"
active_env_file="$saved_env_file"
candidate=""
cleanup() {
    if [[ -n "$candidate" ]]; then
        rm -f "$candidate"
    fi
}
trap cleanup EXIT

# The repository switch is opt-in; a missing GitHub setting must not change a
# working Mac deployment. The last known-good protected file is the rollback state.
case "${CITEDTRIP_DEPLOY_SOURCE:-host}" in
    host) ;;
    github)
        [[ "${GITHUB_ACTIONS:-}" == "true" && "${GITHUB_REF:-}" == "refs/heads/main" ]] || \
            fail "GitHub deployment settings are available only to the main workflow."
        [[ ! -L "$saved_env_file" ]] || fail "protected deploy file must not be a symlink."
        env_dir="$(cd "$(dirname "$saved_env_file")" && pwd -P)"
        case "$env_dir/" in
            "$workspace_prefix"*) fail "GitHub production settings must stay outside the checkout." ;;
        esac
        candidate="$(mktemp "${saved_env_file}.candidate.XXXXXX")"
        python3 "$workspace/scripts/production_env.py" render "$candidate" || \
            fail "GitHub production configuration did not validate."
        # Compose gives shell variables precedence over the selected dotenv.
        managed_names="$(python3 "$workspace/scripts/production_env.py" managed-names)"
        while IFS= read -r key; do
            unset "$key"
        done <<< "$managed_names"
        active_env_file="$candidate"
        ;;
    *) fail "unrecognized deployment configuration source." ;;
esac

compose() {
    GTP_COMPOSE_APP_ENV_FILE="$active_env_file" docker compose \
        --project-name grounded-travel-planner \
        --project-directory "$workspace" \
        --env-file "$active_env_file" \
        --file "$workspace/compose.yaml" \
        "$@"
}

docker info >/dev/null 2>&1 || fail "Docker Desktop engine is unavailable."
compose config --quiet >/dev/null 2>&1 || fail "Compose configuration is invalid."

if [[ -n "$candidate" ]]; then
    if ! compose config --format json 2>/dev/null | \
        python3 "$workspace/scripts/production_env.py" verify-compose; then
        fail "could not verify the rendered GitHub environment."
    fi
    while IFS= read -r key; do
        unset "CITEDTRIP_PROD_$key"
    done <<< "$managed_names"
    unset CITEDTRIP_PROD_CONFIG
fi

db_id="$(compose ps --quiet db)"
[[ -n "$db_id" ]] || fail "PostgreSQL container is not running; deployment stopped."
db_health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$db_id")"
[[ "$db_health" == "healthy" ]] || fail "PostgreSQL container is not healthy; deployment stopped."

if [[ "$mode" == "--check" ]]; then
    printf 'Mac deployment preflight passed. Database remains running.\n'
    exit 0
fi

old_container_id="$(compose ps --all --quiet app | head -n 1)"
old_image_id=""
if [[ -n "$old_container_id" ]]; then
    old_image_id="$(docker inspect --format '{{.Image}}' "$old_container_id")"
fi

compose build app
if ! compose run --rm --no-deps app python /app/scripts/check_deploy_schema.py; then
    if [[ -n "$old_image_id" ]]; then
        docker image tag "$old_image_id" grounded-travel-planner:local
    fi
    fail "new app requires a database migration; previous app remains active."
fi
rollback_app() {
    if [[ -n "$old_image_id" ]]; then
        docker image tag "$old_image_id" grounded-travel-planner:local
        active_env_file="$saved_env_file"
        if compose up --detach --no-deps --no-build --force-recreate --wait --wait-timeout 120 app; then
            printf 'Previous app image and environment restored.\n' >&2
        else
            printf 'Previous app could not be restored automatically.\n' >&2
        fi
    fi
}

if ! compose up --detach --no-deps --wait --wait-timeout 180 app; then
    printf 'New app image failed health check.\n' >&2
    rollback_app
    exit 1
fi

if ! app_endpoint="$(compose port app 8000)" || [[ -z "$app_endpoint" ]] || \
    ! curl --fail --silent --show-error --retry 5 --retry-connrefused --retry-delay 2 \
        "http://${app_endpoint}/" >/dev/null; then
    printf 'New app did not return HTTP 200.\n' >&2
    rollback_app
    exit 1
fi

if [[ -n "$candidate" ]]; then
    if ! mv -f "$candidate" "$saved_env_file"; then
        rollback_app
        fail "could not save the verified environment for rollback."
    fi
    candidate=""
fi

printf 'Mac deployment succeeded for %s. PostgreSQL container was not recreated.\n' \
    "${GITHUB_SHA:-local checkout}"
