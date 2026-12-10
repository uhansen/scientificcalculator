# Hands-on labs

[Workbook](README.md) · [Solutions and troubleshooting](solutions.md)

## Setup

Use a fresh clone in a path you can write to. The commands assume Bash on Linux and start at the repository root unless stated otherwise. Labs 1–6 need no Docker or Kubernetes. Lab 7 targets a local Linux x86-64 Docker engine and downloads public images and charts. Do not use a production host or a remote Docker daemon.

| When | Tools |
| --- | --- |
| Lab 1 | `wasm-tools` and Wasmtime (CI pins **1.261.0** and **41.0.3**) |
| Lab 2 | Rust (**1.98.1** in CI), Cargo, and `rustup target add wasm32-wasip2` |
| Lab 4 | `wac` (**0.10.1**, installed by the `wac-cli` package), Node.js **22** and npm, .NET **10** SDK, Python **3.12** and `componentize-py` **0.25.0** or `uvx` |
| Lab 6 | Spin CLI **4.3.1** and `curl` |
| Lab 7 | A running local Docker engine, kind, `kubectl`, Helm, GNU `sed`, and `sha256sum` |

See [project setup](../README.md#prerequisites), [kind prerequisites](../README.md#deploy-on-kind-local-kubernetes), and the [CI tool pins](../.github/workflows/ci-cd.yml). Install only what the next lab needs. Check versions with each tool's `--version` or `version` command and check `rustup target list --installed`; `dotnet --list-sdks` should show a 10.x SDK. Use a fresh clone because builds write artifacts into `target/` and into some component and application directories. No tracked application source needs to change.

## Lab 1: Assemble and invoke a core Wasm module

```bash
scratch=$(mktemp -d)
cat > "$scratch/add.wat" <<'WAT'
(module
  (func (export "add") (param $a i32) (param $b i32) (result i32)
    local.get $a
    local.get $b
    i32.add))
WAT
wasm-tools parse "$scratch/add.wat" -o "$scratch/add.wasm"
wasm-tools validate "$scratch/add.wasm"
wasmtime run --invoke add "$scratch/add.wasm" 2 3
wasm-tools print "$scratch/add.wasm"
```

**Checkpoint:** Wasmtime prints `5` (it may also warn about calling core functions with arguments). In the printed module, locate the two parameters and the `add` export. Predict the result with `7 5`, then try it. Does this module require a host import or declare a memory?

## Lab 2: Run a WASI command

Reuse `scratch` from Lab 1. The command reads a line from the input stream supplied by the host, then writes to the output stream.

```bash
cat > "$scratch/hello.rs" <<'RUST'
fn main() -> std::io::Result<()> {
    let mut line = String::new();
    std::io::stdin().read_line(&mut line)?;
    println!("Hello, {}!", line.trim());
    Ok(())
}
RUST
rustc --target wasm32-wasip2 "$scratch/hello.rs" -o "$scratch/hello.wasm"
wasm-tools component wit "$scratch/hello.wasm" | grep -E '^  (import|export)'
printf 'WASI\n' | wasmtime run "$scratch/hello.wasm"
```

**Checkpoint:** The output is `Hello, WASI!`. Identify at least one `wasi:` import and the `wasi:cli/run` export. Change the *host input* without rebuilding. For a permissions thought exercise, explain what else the host would have to provide for a guest to read a particular file by path.

## Lab 3: Work with typed components

Build the existing arithmetic provider. Compare its [WIT](../components/arithmetic-calculator/wit/world.wit) with the output of `wasm-tools` and the [Rust bindings and implementation](../components/arithmetic-calculator/src/lib.rs).

```bash
cargo build --locked -p arithmetic-calculator --release --target wasm32-wasip2
arithmetic=target/wasm32-wasip2/release/arithmetic_calculator.wasm
wasm-tools component wit "$arithmetic"
wasmtime run --invoke 'add(2,3)' "$arithmetic"
wasmtime run --invoke 'divide(5,0)' "$arithmetic"
```

**Checkpoint:** These return `5` and `err("division by zero")`. Find the return type in WIT and explain why this is neither a runtime trap nor an HTTP error.

Now use both existing versions of the hand-written WAT addition. The first wraps a core module using its WIT contract; the second builds the component layer from text directly.

```bash
complex=components/complex-calculator
wasm-tools component embed "$complex/wit/deps/legacy/world.wit" \
  "$complex/complex.core.wat" -o "$scratch/complex.core.wasm"
wasm-tools component new "$scratch/complex.core.wasm" -o "$scratch/complex.wasm"
wasm-tools parse "$complex/complex.component.wat" -o "$scratch/complex-direct.wasm"

for variant in "$scratch/complex.wasm" "$scratch/complex-direct.wasm"; do
  wasm-tools validate "$variant"
  wasm-tools component wit "$variant"
  wasmtime run --invoke 'add({re: 1, im: 2}, {re: 3, im: 4})' "$variant"
done
```

**Checkpoint:** Both variants export the legacy `complex@0.1.0` interface and return `{re: 4, im: 6}`. Compare the `f64.store` instructions in `complex.core.wat` with the `canon lift` in `complex.component.wat`. Then open the [scientific world](../components/complex-calculator/wit/world.wit) and identify which version is imported and which one is exported.

## Lab 4: Build and compose the polyglot calculator

Use the repo's build script rather than assembling the full toolchain by hand:

```bash
npm ci --prefix components/euclidian-calculator
bash components/the-calculator/build.sh

shell=target/wasm32-wasip2/release/the_calculator.wasm
calculator=components/the-calculator/the-calculator.wasm
wasm-tools component wit "$shell" | grep -E '^  (import|export)'
wasm-tools component wit "$calculator" | grep -E '^  (import|export)'

wasmtime run --invoke 'calculate("div(10,4)")' "$calculator"
wasmtime run --invoke 'calculate("sum(1,2,3)")' "$calculator"
wasmtime run --invoke 'calculate("cadd(1,2,3,4)")' "$calculator"
wasmtime run --invoke 'calculate("cmul(1,2,3,4)")' "$calculator"
wasmtime run --invoke 'calculate("cdiv(1,2,0,0)")' "$calculator"
wasmtime run --invoke 'calculate("avg()")' "$calculator"
```

**Checkpoint:** The build runs the complex and composed regression checks. The calls return `"2.5"`, `"6"`, `"4+6i"`, `"-5+10i"`, `"Error: division by zero"`, and `"Error: avg requires at least one number"`. Identify the provider of each operation. In the before/after WIT, find the six imports that disappear, the export that stays, and examples of remaining host imports. In the build scripts, trace the two `wac plug` stages: legacy addition into scientific complex, then the six providers into the shell. Try the same `calculate("cmul(1,2,3,4)")` invocation against `$shell` instead of `$calculator` and explain why it fails before returning a value.

## Lab 5: Compose the WASI calculator CLI

```bash
(
  cd applications/thecalculatorcli &&
  cargo build --target wasm32-wasip2 --release &&
  wac plug --plug ../../components/the-calculator/the-calculator.wasm \
    target/wasm32-wasip2/release/thecalculatorcli.wasm \
    -o thecalculatorcli-composed.wasm
)
cli=applications/thecalculatorcli/thecalculatorcli-composed.wasm
wasm-tools component wit "$cli" | grep 'export wasi:cli/run'
wasmtime run "$cli"
```

**Checkpoint:** At the prompt enter `add(2,3)`, `cmul(1,2,3,4)`, and `cdiv(1,2,0,0)` to see `5`, `-5+10i`, and `Error: division by zero`. Enter `q` to exit. Inspect the CLI's WIT and explain why its composed output no longer needs a separate calculator file at runtime. Try the same input non-interactively:

```bash
printf '%s\n' 'cmul(1,2,3,4)' 'cdiv(1,2,0,0)' q | wasmtime run "$cli"
```

## Lab 6: Serve the same calculator with Spin

From the repository root, build and inspect the component. Leave Spin running in the foreground so you can see its logs:

```bash
spin build --from applications/thecalculatorspin/spin.toml
wasm-tools component wit applications/thecalculatorspin/thecalculatorspin-composed.wasm |
  grep 'export wasi:http/handler'
spin up --from applications/thecalculatorspin/spin.toml --listen 127.0.0.1:13002
```

In another terminal:

```bash
url=http://127.0.0.1:13002/
curl -sSiG --data-urlencode 'calculate=cmul(1,2,3,4)' "$url"
curl -sSiG --data-urlencode 'calculate=cdiv(1,2,0,0)' "$url"
curl -sSi "$url"
curl -sSi -X POST "$url"
```

**Checkpoint:** Expect HTTP 200 with `-5+10i`, HTTP 200 with `Error: division by zero`, HTTP 200 with usage help, and HTTP 405 with `Only GET is supported`. Match those requests with `ok`, `calculation_error`, `missing_expression`, and `method_not_allowed` in `calculator.request` logs. Record what the logs omit. Press **Ctrl+C** in the Spin terminal before proceeding.

**Optional:** On an isolated network, follow the [Dash setup](../README.md#observe-requests-with-spin-dashboard), repeat a success and an error on the dashboard-backed app, and compare the two types of evidence: Spin's runtime HTTP signals and the calculator's operation logs. The dashboard UI and OTLP receiver may bind all interfaces, and the trace may contain the full query. Use only sample data. Stop the dashboard when done; it is not needed for Lab 7.

## Lab 7: Deploy, inspect, and update on local SpinKube

Run this lab only on a trusted machine with a local Docker engine. It creates a new cluster and registry and uses its own kubeconfig and Helm repo settings, leaving your default Kubernetes context unchanged. Start a fresh Bash shell at the repo root, keep it open until cleanup, and do not continue after a failed block. `docker context inspect` and `docker info` should show a local Unix-socket Linux engine; check `DOCKER_HOST` too if set.

### Set up a dedicated lab target

This setup chooses unique resource names and binds the lab's ingress ports to loopback. Change the three example ports together here if necessary, then rerun setup with a fresh lab directory. The lab checks them before deploy.

```bash
lab_dir=$(mktemp -d)
lab_id=$(python3 -c 'import secrets; print(secrets.token_hex(6))')
lab_cluster="wasm-lab-$lab_id"
lab_registry="wasm-registry-$lab_id"
lab_context="kind-$lab_cluster"
lab_config="$lab_dir/kubeconfig"
lab_http=13080
lab_https=13443
lab_registry_port=15001

sed '/hostPort: __HOST_.*_PORT__/a\        listenAddress: "127.0.0.1"' \
  deploy/thecalculatordepl-kind/kind-config.yaml > "$lab_dir/kind.yaml"

lab_kube() {
  kubectl --kubeconfig "$lab_config" --context "$lab_context" "$@"
}

lab_up() (
  set -euo pipefail
  clusters=$(kind get clusters)
  registries=$(docker ps -a --format '{{.Names}}')
  if grep -Fxq "$lab_cluster" <<< "$clusters" ||
     grep -Fxq "$lab_registry" <<< "$registries" ||
     [[ -e "$lab_config" ]]; then
    printf 'Refusing to reuse existing lab resources; see cleanup below.\n' >&2
    exit 1
  fi
  python3 - "$lab_http" "$lab_https" "$lab_registry_port" <<'PY'
import socket
import sys
from contextlib import ExitStack

with ExitStack() as stack:
    for port in map(int, sys.argv[1:]):
        sock = stack.enter_context(socket.socket())
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as error:
            sys.exit(f"Lab port {port} is unavailable: {error}")
PY

  # Only a run that passed preflight is eligible for cleanup.
  touch "$lab_dir/deploy-started"
  unset HELM_KUBECONTEXT HELM_KUBEAPISERVER HELM_KUBETOKEN
  export KUBECONFIG="$lab_config"
  export HELM_REPOSITORY_CONFIG="$lab_dir/helm-repositories.yaml"
  export HELM_REPOSITORY_CACHE="$lab_dir/helm-cache"
  CLUSTER_NAME="$lab_cluster" HOST_HTTP_PORT="$lab_http" HOST_HTTPS_PORT="$lab_https" \
    KIND_CONFIG_FILE="$lab_dir/kind.yaml" REGISTRY_MODE=local \
    LOCAL_REGISTRY_NAME="$lab_registry" LOCAL_REGISTRY_PORT="$lab_registry_port" \
    APP_NAME=thecalculatorspin APP_HOST=thecalculatorspin.local INGRESS_CLASS=traefik \
    IMAGE="localhost:$lab_registry_port/thecalculatorspin:latest" \
    bash deploy/thecalculatordepl-kind/deploy.sh
)

printf 'Lab directory: %s\nCluster: %s\nRegistry: %s\n' \
  "$lab_dir" "$lab_cluster" "$lab_registry"
lab_up
```

The package pushed to the registry is the composed Spin app from Lab 6. The deployment script installs the runtime class manager, shim, operator, KEDA, and ingress controller. It verifies real arithmetic through ingress at the end; do not treat cluster creation alone as success.

### Trace a request and inspect the workload

```bash
lab_calc() {
  curl -fsSG -H 'Host: thecalculatorspin.local' \
    --data-urlencode "calculate=$1" "http://127.0.0.1:$lab_http/"
}

lab_calc 'cmul(1,2,3,4)'; printf '\n'
lab_calc 'cdiv(1,2,0,0)'; printf '\n'
lab_kube -n default get spinapp thecalculatorspin -o yaml
lab_kube -n default get deployment thecalculatorspin
lab_kube get runtimeclass wasmtime-spin-v2
lab_kube -n default get ingress thecalculatorspin -o yaml
lab_kube -n default get service thecalculatorspin-proxy -o yaml
lab_kube -n default get httpscaledobject thecalculatorspin -o yaml
lab_kube -n default logs deployment/thecalculatorspin --tail=20
```

**Checkpoint:** Confirm the two response bodies match Lab 6. Connect the Ingress host rule to the proxy Service, then the `HTTPScaledObject` to the application Service and Deployment. Find the image, runtime class, and `calculator.request` log lines. Explain why no traffic generator is needed to verify that the scaler is configured, and why inspecting the config does not prove a scale-up occurred.

### Update just the application

```bash
before=$(lab_kube -n default get spinapp thecalculatorspin -o jsonpath='{.spec.image}')
KUBECONFIG="$lab_config" CLUSTER_NAME="$lab_cluster" HOST_HTTP_PORT="$lab_http" \
  APP_NAME=thecalculatorspin NAMESPACE=default bash deploy/thecalculatordepl-kind/update-app.sh
after=$(lab_kube -n default get spinapp thecalculatorspin -o jsonpath='{.spec.image}')
printf 'Before: %s\nAfter:  %s\n' "$before" "$after"
lab_calc 'cmul(1,2,3,4)'; printf '\n'
```

**Checkpoint:** The initial image uses `:latest`, and the updated image uses `@sha256:…`. No implementation change is needed for this exercise: the update rebuilds the artifacts, publishes a content-derived tag, resolves the OCI manifest digest, and updates only the SpinApp image. Find the success lines for complex addition, multiplication, division by zero, and real addition in the updater's output.

**Optional rollback:** If the updater printed a rollback command, review it before running it. It must reference your `kind-wasm-lab-…` context and `thecalculatorspin` in `default`. Run the printed command in a subshell with `export KUBECONFIG="$lab_config"` so kubectl uses the isolated config. Wait for `lab_kube -n default get deployment thecalculatorspin -o jsonpath='{.spec.template.spec.containers[0].image}'` to show the old image, then run `lab_kube -n default rollout status deployment/thecalculatorspin --timeout=2m` and repeat `lab_calc`. The guarded patch is supposed to fail if the image changed again.

### Opt-in cleanup

After the capstone, remove only the cluster and registry named in this lab session. If names do not match the ones printed before `lab_up`, stop. The stock teardown does not remove the registry.

```bash
if [[ -n "$lab_id" && "$lab_cluster" == "wasm-lab-$lab_id" &&
      "$lab_registry" == "wasm-registry-$lab_id" &&
      -f "$lab_dir/deploy-started" ]]; then
  CLUSTER_NAME="$lab_cluster" KUBECONFIG="$lab_config" \
    bash deploy/thecalculatordepl-kind/teardown.sh
  if docker container inspect "$lab_registry" >/dev/null 2>&1; then
    docker rm -f "$lab_registry"
  fi
fi
```

Confirm the names are absent from `kind get clusters` and `docker ps -a`. The temporary `lab_dir` contains the isolated kubeconfig (which may include credentials), the rendered cluster template, and Helm data. Delete that specific directory when no longer needed. Do not remove Docker networks, prune other containers, or delete any other kubeconfig or cluster.

## Capstone

Use the scientific provider directly to capture the typed return value before the shell formats it:

```bash
complex_wasm=components/complex-calculator/complex-calculator.wasm
wasmtime run --invoke 'multiply({re: 1, im: 2}, {re: 3, im: 4})' "$complex_wasm"
wasmtime run --invoke 'divide({re: 1, im: 2}, {re: 0, im: 0})' "$complex_wasm"
```

1. For `cmul(1,2,3,4)`, capture the output at each boundary described in the [workbook](README.md#8-capstone-follow-one-expression-end-to-end). Use the same arguments throughout.
2. Repeat with `cdiv(1,2,0,0)`. Label the provider error, string result, HTTP status, and log outcome separately.
3. Identify one way each of the following fails before it could return a calculator result: component composition, local Spin startup, and kind ingress. For each, name the tool or artifact you would inspect first.
4. Record the SpinApp image before and after the update, and summarize what the rollout changed and what remained the same.
