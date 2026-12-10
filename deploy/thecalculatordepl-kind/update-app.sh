#!/usr/bin/env bash
set -euo pipefail

if (( $# != 0 )); then
  echo "Usage: [CLUSTER_NAME=...] [NAMESPACE=...] [APP_NAME=...] [HOST_HTTP_PORT=...] bash $0" >&2
  exit 2
fi
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

context="kind-${CLUSTER_NAME:-uha-cluster}"
namespace="${NAMESPACE:-default}"
app="${APP_NAME:-thecalculatorspin}"
port="${HOST_HTTP_PORT:-3000}"
deployment="deployment/$app"
resource="spinapp.core.spinkube.dev/$app"
kube=(kubectl --context "$context" --namespace "$namespace")

die() { echo "$*" >&2; exit 1; }
get() { "${kube[@]}" --request-timeout=15s get "$@"; }

for tool in kubectl curl spin sha256sum python3; do
  command -v "$tool" >/dev/null || die "Required deployment tool not found: $tool"
done
[[ "$port" =~ ^[0-9]{1,5}$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )) ||
  die 'HOST_HTTP_PORT must be a port from 1 to 65535.'

read -r app_uid previous_image < <(get "$resource" \
  -o 'jsonpath={.metadata.uid}{" "}{.spec.image}{"\n"}') ||
  die "Cannot read $resource in $context/$namespace."
[[ "$previous_image" =~ ^(localhost:[0-9]+/[a-z0-9._/-]+)(:[A-Za-z0-9_.-]+|@sha256:[a-f0-9]{64})$ ]] ||
  die "Expected an existing localhost registry image, got: $previous_image"
repository="${BASH_REMATCH[1]}"
registry="${repository%%/*}"
path="${repository#*/}"

owner="$(get "$deployment" \
  -o 'jsonpath={.metadata.ownerReferences[?(@.controller==true)].uid}')"
[[ "$owner" == "$app_uid" ]] || die "$deployment is not managed by $resource."
deployment_image() {
  get "$deployment" -o "jsonpath={.spec.template.spec.containers[?(@.name==\"$app\")].image}"
}
[[ "$(deployment_image)" == "$previous_image" ]] ||
  die "$deployment has not reconciled to the current SpinApp image."
"${kube[@]}" --request-timeout=40s rollout status "$deployment" --timeout=30s

host="$(get "ingress/$app" -o 'jsonpath={.spec.rules[0].host}')"
[[ -n "$host" ]] || die "No host configured on ingress/$app."
endpoint="http://127.0.0.1:$port/"
calculate() {
  curl -fsS --max-time 10 -H "Host: $host" --get --data-urlencode "calculate=$1" "$endpoint"
}
[[ "$(calculate 'add(2,3)')" == 5 ]] || die "Existing ingress $host is not serving the calculator at $endpoint."
curl -fsS --max-time 10 "http://$registry/v2/" >/dev/null
printf 'Updating %s/%s in %s. Previous image: %s\n' "$namespace" "$app" "$context" "$previous_image"

bash components/the-calculator/build.sh
spin build --from applications/thecalculatorspin/spin.toml
artifact=applications/thecalculatorspin/thecalculatorspin-composed.wasm
wasm-tools validate "$artifact"
sum="$(sha256sum "$artifact")"
tag="wasm-${sum%% *}"

spin registry push --insecure --from applications/thecalculatorspin/spin.toml "$repository:$tag"
headers="$(curl -fsSI --max-time 10 \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json' \
  "http://$registry/v2/$path/manifests/$tag")"
digest="$(awk 'tolower($1) == "docker-content-digest:" { sub(/\r$/, "", $2); print $2 }' <<<"$headers")"
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || die "Registry did not return an OCI digest for $repository:$tag."
image="$repository@$digest"

image_patch() {
  python3 - "$app_uid" "$1" "$2" <<'PY'
import json
import sys

uid, previous, image = sys.argv[1:]
print(json.dumps([
    {"op": "test", "path": "/metadata/uid", "value": uid},
    {"op": "test", "path": "/spec/image", "value": previous},
    {"op": "replace", "path": "/spec/image", "value": image},
]))
PY
}

if [[ "$image" != "$previous_image" ]]; then
  patch="$(image_patch "$previous_image" "$image")"
  rollback="$(image_patch "$image" "$previous_image")"
  printf 'Rollback (only if this update is still current):\n'
  printf '%q ' "${kube[@]}" patch "$resource" --type=json -p "$rollback"
  printf '\n'
  "${kube[@]}" --request-timeout=15s patch "$resource" --type=json -p "$patch"
fi

for ((attempt = 1; attempt <= 30; attempt++)); do
  if [[ "$(deployment_image)" == "$image" ]]; then
    break
  fi
  (( attempt < 30 )) || die "$deployment did not reconcile to $image. See rollback command above."
  sleep 2
done
"${kube[@]}" --request-timeout=130s rollout status "$deployment" --timeout=120s

check_result() {
  local expression="$1" expected="$2" actual attempt
  for ((attempt = 1; attempt <= 8; attempt++)); do
    if actual="$(calculate "$expression")" && [[ "$actual" == "$expected" ]]; then
      printf '%s = %s\n' "$expression" "$actual"
      return
    fi
    sleep 2
  done
  die "Expected $expression = $expected; got: $actual. See rollback command above."
}
check_result 'cmul(1,2,3,4)' '-5+10i'
check_result 'cadd(1,2,3,4)' '4+6i'
check_result 'cdiv(1,2,0,0)' 'Error: division by zero'
check_result 'add(2,3)' 5

[[ "$(get "$resource" -o 'jsonpath={.spec.image}')" == "$image" &&
   "$(deployment_image)" == "$image" ]] || die "The application image changed during verification."
printf 'Verified %s at %s (Host: %s)\n' "$image" "$endpoint" "$host"
