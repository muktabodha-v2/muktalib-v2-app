# redeploy.sh  —  one-stop container (re)deployer
# Bash ≥4 required for associative arrays.
# Source this file in ~/.bashrc or ~/.zshrc to get the `redeploy` command.
# Update the path below to match where muktalib-v2 is cloned on this machine.
#   source /path/to/muktalib-v2/redeploy.sh

redeploy() {

########################################
# 1. CLI parsing
########################################
local APP="${1:-}"
local VER="${2:-}"
local RAW_SUFFIX="${3:-}"          # "" | --stg | -stg | -stg-custom | --redirect

# Allow: redeploy muktalib-v2 --redirect  OR  redeploy muktalib-v2 redirect
if [[ ( "$VER" == "--redirect" || "$VER" == "redirect" ) && -z "$RAW_SUFFIX" ]]; then
  RAW_SUFFIX="--redirect"
  VER="redirect"
fi

if [[ -z "$APP" || -z "$VER" ]]; then
  echo "Usage: redeploy <app_name> <version> [--stg | -stg | -stg-xxx | --redirect]" >&2
  echo "       redeploy <app_name> --redirect   (or: redeploy <app_name> redirect)" >&2
  return 64
fi

local SUFFIX
case "$RAW_SUFFIX" in
  ""          ) SUFFIX="";;
  --stg       ) SUFFIX="-stg";;
  --dev       ) SUFFIX="-dev";;
  --redirect  ) SUFFIX="-redirect";;
  -*          ) SUFFIX="$RAW_SUFFIX";;
  *           ) echo "Bad suffix $RAW_SUFFIX  (must start with '-')" >&2; return 64;;
esac

local CONTAINER="${APP}${SUFFIX}"

# Guard against accidentally running a -dev#/-rc# tagged image as prod
if [[ -z "$SUFFIX" && "$VER" =~ -(dev|rc)[0-9]*$ ]]; then
  local CONFIRM
  read -r -p "⚠️  '${VER}' looks like a non-prod build, but no --stg/--dev flag was given — deploy as PROD anyway? [y/N] " CONFIRM
  case "$CONFIRM" in
    [yY]|[yY][eE][sS]) ;;
    *) echo "Aborted." >&2; return 1;;
  esac
fi

########################################
# 2. Port lookup
########################################
declare -A PORT_MAP=(
  [muktalib-v2]=5050   [muktalib-v2-stg]=5051
                       [muktalib-v2-redirect]=5051
                       [muktalib-v2-dev]=5052
  [muktalib-v1]=5060   [muktalib-v1-stg]=5061
)

local PORT="${PORT_MAP[$CONTAINER]:-}"
if [[ -z "$PORT" ]]; then
  echo "Unknown app / stage combo: $CONTAINER" >&2
  return 65
fi

# Internal port differs from external only for muktalib-v1
declare -A INTERNAL_PORT_OVERRIDE=(
  [muktalib-v1]=80     [muktalib-v1-stg]=80
)
local INTERNAL_PORT="${INTERNAL_PORT_OVERRIDE[$CONTAINER]:-$PORT}"

########################################
# 3. Image name & per-app run flags
########################################
local RUN_OPTS=(--restart unless-stopped)

case "$APP" in
  muktalib-v2)
      IMAGE="muktabodha/mb-v2-app"

      # Redirect build: stop stg container if running, then deploy with no data mounts
      if [[ "$SUFFIX" == "-redirect" ]]; then
        echo "➤ Stopping/removing stg container if present"
        docker stop  "${APP}-stg" 2>/dev/null || true
        docker rm    "${APP}-stg" 2>/dev/null || true
        # no extra RUN_OPTS needed — redirect image is self-contained
        break 2>/dev/null; true  # exit the case, not the function
      else
        # Stg build: stop redirect container if running to avoid port conflicts
        if [[ "$SUFFIX" == "-stg" ]]; then
          echo "➤ Stopping/removing redirect container if present"
          docker stop  "${APP}-redirect" 2>/dev/null || true
          docker rm    "${APP}-redirect" 2>/dev/null || true
        fi
        local TS_KEYS_FILE="/home/tyler/turnstile_keys/muktalib-v2${SUFFIX}"
        local TS_SITE_KEY
        local TS_SECRET_KEY
        TS_SITE_KEY=$(sed -n '1p' "$TS_KEYS_FILE")
        TS_SECRET_KEY=$(sed -n '2p' "$TS_KEYS_FILE")
        if [[ -z "$TS_SITE_KEY" || -z "$TS_SECRET_KEY" ]]; then
          echo "ERROR: turnstile keys missing or empty in $TS_KEYS_FILE" >&2
          return 1
        fi
        local SECRET_KEY
        SECRET_KEY=$(sed -n '3p' "$TS_KEYS_FILE")
        if [[ -z "$SECRET_KEY" ]]; then
          echo "ERROR: SECRET_KEY (line 3) missing or empty in $TS_KEYS_FILE" >&2
          return 1
        fi
        RUN_OPTS+=(
          -v "/home/tyler/muktalib-v2-data${SUFFIX}:/app/static/data/text_data"
          -v /home/tyler/muktalib-v2-PDFs:/app/static/data/PDFs
          -v /home/tyler/muktalib-v2-video:/app/static/data/video
          -v "/home/tyler/logging/muktalib-v2${SUFFIX}:/app/logging"
          -e TURNSTILE_SITE_KEY="$TS_SITE_KEY"
          -e TURNSTILE_SECRET_KEY="$TS_SECRET_KEY"
          -e SECRET_KEY="$SECRET_KEY"
        )
      fi
      ;;
  muktalib-v1)
      IMAGE="muktabodha/muktalib-v1-app"
      RUN_OPTS+=(--network muktanet)
      ;;
esac

########################################
# 4. Pull, stop, remove, run
########################################
# Publish the container port on loopback only (IPv4 and IPv6), so nginx on the host must
# proxy to 127.0.0.1:PORT or localhost:PORT. Binding 0.0.0.0 would also expose the container
# on the droplet's public IP, and Docker's own iptables rules bypass ufw. ::1 is published
# too because "localhost" resolves to both 127.0.0.1 and ::1; without it nginx's attempts on
# ::1 are refused and logged as errors before it falls back to 127.0.0.1.
local PUBLISH=(-p "127.0.0.1:${PORT}:${INTERNAL_PORT}" -p "[::1]:${PORT}:${INTERNAL_PORT}")

echo "➤ Pulling ${IMAGE}:${VER}"
docker pull "${IMAGE}:${VER}"

echo "➤ Stopping/removing old container (ignore 'No such …' warnings)"
docker stop  "$CONTAINER" 2>/dev/null || true
docker rm    "$CONTAINER" 2>/dev/null || true

echo "➤ Final docker run command:"
echo docker run --name "$CONTAINER" -d \
     "${PUBLISH[@]}" \
     "${RUN_OPTS[@]}" \
     "${IMAGE}:${VER}"

echo "➤ Running ${CONTAINER} on port ${PORT}"
docker run --name "$CONTAINER" -d \
          "${PUBLISH[@]}" \
          "${RUN_OPTS[@]}" \
          "${IMAGE}:${VER}"

echo "✓  Deployed ${CONTAINER}.  Tailing logs …"
sleep 1
docker logs -f "$CONTAINER"

}
