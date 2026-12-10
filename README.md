# Scientific Calculator – WASM Components

WebAssembly components built in Rust, TypeScript, C#, Python, and hand-written WAT, following the [Bytecode Alliance guides](https://component-model.bytecodealliance.org/language-support/).

| Component | Language | Interface |
|---|---|---|
| `arithmetic-calculator` | Rust | `add` `subtract` `multiply` `divide` |
| `trigonometric-calculator` | Rust | `sin` `cos` `tan` `arctan` |
| `euclidian-calculator` | TypeScript | `mod` `div` |
| `logaritmic-calculator` | C# / .NET 10 | `e` `ln` |
| `statistics-calculator` | Python | `sum` `avg` |
| `complex-calculator` | WAT (addition) + Rust | Complex arithmetic, polar conversion, powers, roots, logs, and transcendental functions |
| `the-calculator` | Composed (all 6) | `calculate(string) → string` |
| `thecalculatorspin` | Rust (Spin HTTP app) | HTTP API wrapping `the-calculator` |

## Scientific complex arithmetic

The [`complex-calculator`](components/complex-calculator/) still adds complex numbers directly in WAT. Both the [core-module](components/complex-calculator/complex.core.wat) and [direct component](components/complex-calculator/complex.component.wat) versions can supply addition to the same Rust scientific component.

The CLI and Spin app accept the [same complex commands](#complex-calculator-wat--rust) through `calculate(string) -> string`:

```sh
# Interactive CLI: enter cadd(1,2,3,4) at the prompt to get 4+6i
wasmtime run applications/thecalculatorcli/thecalculatorcli-composed.wasm

# Spin HTTP app, either running directly or deployed on the laptop cluster
curl 'http://localhost:3000/?calculate=cmul(1,2,3,4)'
# → -5+10i
```

See the [build instructions](#step-5--complex-calculator-both-variants) and the [WAT walkthrough](blogpost.md#writing-a-component-directly-in-wat). Ordinary `add(2,3)` remains unchanged.

## Components

### `the-calculator` (Rust shell — composed from all six sub-components)
A composed WASM component that bundles all six calculators into a single binary.
Exports the `buildbyhansen:the-calculator/calculator@0.1.0` interface with one method:

```
calculate(expr: string) -> string
```

Accepts function-call style expressions and routes them to the correct sub-component:

| Expression | Routes to |
|---|---|
| `add(2,3)` `subtract(5,1)` `multiply(2,4)` `divide(9,3)` | arithmetic |
| `sin(45)` `cos(60)` `tan(30)` `arctan(1)` | trigonometric |
| `mod(7,3)` `div(7,3)` | euclidian-calculator |
| `e()` `ln(2.718)` | logaritmic |
| `sum(1,2,3)` `avg(1,2,3,4)` | statistics |
| `cadd(1,2,3,4)` → `4+6i` | complex (real/imaginary parts of two operands) |

### `arithmetic-calculator` (Rust, wasm32-wasip2)
Exports an `arithmetic` interface with:
- `add(x: f64, y: f64) -> f64`
- `subtract(x: f64, y: f64) -> f64`
- `multiply(x: f64, y: f64) -> f64`
- `divide(x: f64, y: f64) -> result<f64, string>` — returns an error on division by zero

### `trigonometric-calculator` (Rust, wasm32-wasip2)
Exports a `trigonometric` interface with (angles in degrees):
- `sin(degrees: f64) -> f64`
- `cos(degrees: f64) -> f64`
- `tan(degrees: f64) -> f64`
- `arctan(value: f64) -> f64` — returns degrees

### `euclidian-calculator` (TypeScript → WASM via jco)
Exports a `euclidian-calculator` interface with:
- `mod(x: f64, y: f64) -> f64` — remainder of x divided by y
- `div(x: f64, y: f64) -> f64` — quotient of x divided by y

### `logaritmic-calculator` (C# / .NET 10, componentize-dotnet)
Exports a `logaritmic` interface with:
- `e() -> f64` — Euler's number (≈ 2.71828…)
- `ln(x: f64) -> f64` — natural logarithm of x

### `statistics-calculator` (Python, componentize-py)
Exports a `statistics` interface with:
- `sum(numbers: list<f64>) -> f64` — sum of a list of numbers
- `avg(numbers: list<f64>) -> f64` — arithmetic mean (returns 0.0 for empty list)

### `complex-calculator` (WAT + Rust)

The scientific [WIT interface](components/complex-calculator/wit/world.wit) is `buildbyhansen:complex-calculator/complex@0.2.0`. The dispatcher takes real and imaginary parts as separate numeric arguments, not literals like `1+2i`.

| Commands | Arguments | Output |
|---|---|---|
| `cadd`, `csub`, `cmul`, `cdiv`, `cpow`, `clog` | `re, im, re2, im2` (the second operand is the exponent or base for `cpow` or `clog`) | Complex number |
| `cneg`, `conj`, `crecip`, `csquare`, `ccube`, `csqrt`, `cexp`, `cln`, `clog10` | `re, im` | Complex number |
| `csin`, `ccos`, `ctan`, `casin`, `cacos`, `catan`, `csinh`, `ccosh`, `ctanh`, `casinh`, `cacosh`, `catanh` | `re, im` | Complex number |
| `cabs`, `carg`, `cre`, `cim` | `re, im` | Number |
| `cisfinite`, `cisinfinite`, `cisnan` | `re, im` | Boolean |
| `cpolar` | `re, im` | `(radius, angle)` |
| `cfrompolar` | `radius, angle` | Complex number |
| `cpowreal` | `re, im, real_exponent` | Complex number |
| `cnthroot` | `re, im, degree` | List of roots, principal root first, then in increasing angle increments |

Complex angles are in **radians** (the real trig commands still use degrees). `carg` uses `atan2(im, re)`, including its signed-zero behavior. Inverse functions, logs, powers, and square roots use principal branches; for example, `csqrt(-4,0)` returns `0+2i` and `csqrt(-4,-0)` returns `0-2i`. `cnthroot` accepts integer degrees from 1 through 1024 and includes multiplicity at zero. Values are floating-point approximations. `cisfinite` requires both parts to be finite; either part being NaN makes `cisnan` true and `cisinfinite` false.

Division and reciprocal reject zero divisors, logs reject zero, and `clog` also rejects bases `0`, `1`, and non-finite bases. For powers with a zero base, zero exponents give `1+0i`, positive real exponents give `0+0i`, and other exponents are rejected. `cfrompolar` requires a finite nonnegative radius and a finite angle. Errors use the usual `Error: ...` text.

The standalone WAT examples both export `buildbyhansen:complex-calculator/complex@0.1.0`:

```wit
record complex-number {
    re: f64,
    im: f64,
}
add: func(a: complex-number, b: complex-number) -> complex-number;
```

The addition examples are written directly in WebAssembly text:

- `components/complex-calculator/complex.core.wat`: a core module, wrapped with `wasm-tools component embed` and `component new`. This addition variant is used by the scientific component composed into `the-calculator`.
- `components/complex-calculator/complex.component.wat`: a complete `(component ...)` with a hand-written record type, interface instance, and `canon lift`, assembled with `wasm-tools parse`.

The Canonical ABI flattens the two input records to four `f64` parameters. The result has two fields, exceeding the single flat-result limit, so the core function writes `re` and `im` at offsets 0 and 8 in a static, 8-byte-aligned, 16-byte return area and returns its `i32` pointer. The lift reads the fields from exported memory. There are no strings, lists, imports, or dynamic allocations, so no `realloc`, initialization, or post-return hook is needed. Arithmetic uses two `f64.add` instructions with normal IEEE 754 behavior (including infinities and NaNs).

Variant A explicitly uses legacy export names (`memory` and `buildbyhansen:complex-calculator/complex@0.1.0#add`), rather than relying on the tool's default dummy-name scheme. To inspect the corresponding ABI template:

```sh
wasm-tools component embed components/complex-calculator/wit/deps/legacy/world.wit --dummy-names legacy -t
```

The dummy template includes generic allocator and cleanup stubs; this implementation does not need them. The `--dummy-names` option already implies `--dummy`; do not combine the two flags.

### `thecalculatorspin` (Rust, Spin 4.3 build tooling)
An HTTP application built with [Spin](https://spinframework.dev) that wraps `the-calculator` and exposes it over HTTP. It uses the async `spin-sdk` 8 `#[http_service]` API. Send a GET request with an `?calculate=` query parameter; the result is returned as plain text.

### `thecalculatorcli` (Rust, WASI CLI)
An interactive command-line REPL that imports `the-calculator` via WIT and is composed with it using `wac`. Run with `wasmtime run` for an interactive calculator prompt, including `cadd(re1,im1,re2,im2)`.

## Prerequisites

Install the tools required for the languages you want to build. All six sub-components are needed to compose `the-calculator`.

### All components
```sh
# Rust toolchain + WASI target
rustup target add wasm32-wasip2

# WASM inspection tool
cargo install --locked wasm-tools

# Component composition tool (wac)
cargo install wac-cli
```

### `arithmetic-calculator` and `trigonometric-calculator` (Rust)
No additional tools — the Rust toolchain above is sufficient.

### `euclidian-calculator` (TypeScript)
Requires [Node.js](https://nodejs.org/) ≥ 18. npm dependencies (`jco`, `typescript`) are installed locally via `npm install`.

### `logaritmic-calculator` (C# / .NET)
Requires [.NET 10 SDK](https://dotnet.microsoft.com/en-us/download/dotnet/10.0).

### `statistics-calculator` (Python)
Requires Python 3.10+ and `componentize-py`:
```sh
pip install componentize-py==0.25.0
```

### `complex-calculator` (WAT + Rust)
Requires the Rust WASI target, `wasm-tools`, and `wac` described above, plus [Wasmtime](https://wasmtime.dev/) and Python 3 for the executable checks. The standalone addition examples need only `wasm-tools` to assemble.

### `thecalculatorspin` (Spin HTTP app)
Requires [Spin 4.3.1](https://spinframework.dev/install), Rust 1.94 or later, and `wac-cli`:
```sh
# Install Spin 4.3.1
curl -fsSL https://spinframework.dev/downloads/install.sh | bash -s -- -v v4.3.1
```

## Build

The six sub-components must be built before the composed `the-calculator` binary can be produced. Follow steps 1–6 in order, then run the composition in step 7.

### Step 1 — Rust: arithmetic-calculator, trigonometric-calculator, and the-calculator shell

The Cargo workspace at the repo root builds all three Rust crates at once:

```sh
cargo build --target wasm32-wasip2 --release
```

Output (in the shared `target/` directory):

```
target/wasm32-wasip2/release/arithmetic_calculator.wasm
target/wasm32-wasip2/release/trigonometric_calculator.wasm
target/wasm32-wasip2/release/the_calculator.wasm   ← shell (imports not yet satisfied)
```

To build a single crate:
```sh
cargo build -p arithmetic-calculator --target wasm32-wasip2 --release
cargo build -p trigonometric-calculator --target wasm32-wasip2 --release
cargo build -p the-calculator --target wasm32-wasip2 --release
```

### Step 2 — TypeScript: moddiv

```sh
cd components/euclidian-calculator
npm install          # installs jco and typescript locally
npm run build        # tsc (TS → JS) then jco componentize (JS → WASM)
cd ../..
```

Output: `components/euclidian-calculator/euclidian-calculator.wasm`

### Step 3 — C#: logaritmic-calculator

```sh
cd components/logaritmic-calculator
dotnet build -c Release
cd ../..
```

Output: `components/logaritmic-calculator/bin/Release/net10.0/wasi-wasm/publish/logaritmic-calculator.wasm`

### Step 4 — Python: statistics-calculator

```sh
cd components/statistics-calculator
componentize-py --wit-path wit/component.wit --world statistics-calculator componentize app -o statistics-calculator.wasm
cd ../..
```

Output: `components/statistics-calculator/statistics-calculator.wasm`

### Step 5 — complex-calculator (both variants)

```sh
components/complex-calculator/build.sh
```

The script assembles both WAT addition examples and plugs each one into the same compiled Rust component. It validates both scientific variants, checks their exported WIT, and runs numerical and error tests:

```sh
cd components/complex-calculator
wasmtime run --invoke 'add({re: 1, im: 2}, {re: 3, im: 4})' complex-add.core-component.wasm
# → {re: 4, im: 6}
wasmtime run --invoke 'sqrt({re: -4, im: 0})' complex-calculator.wasm
# → {re: 0, im: 2}
cd ../..
```

Outputs include `complex-calculator.wasm` (the primary scientific build), `complex-calculator.component.wasm` (the scientific build using the direct WAT component), and the two standalone `complex-add.*.wasm` examples. Generated binaries in this directory are ignored by Git.

### Step 6 — Verify sub-components (optional)

Confirm each sub-component exports the expected interface:

```sh
wasm-tools component wit target/wasm32-wasip2/release/arithmetic_calculator.wasm
wasm-tools component wit target/wasm32-wasip2/release/trigonometric_calculator.wasm
wasm-tools component wit components/euclidian-calculator/euclidian-calculator.wasm
wasm-tools component wit components/logaritmic-calculator/bin/Release/net10.0/wasi-wasm/publish/logaritmic-calculator.wasm
wasm-tools component wit components/statistics-calculator/statistics-calculator.wasm
wasm-tools component wit components/complex-calculator/complex-calculator.wasm
wasm-tools component wit components/complex-calculator/complex-calculator.component.wasm
```

### Step 7 — Compose: the-calculator

`wac plug` wires the exports of each sub-component into the matching imports of the shell, producing a fully self-contained binary. All six sub-components are embedded; only WASI host imports remain external.

```sh
wac plug \
  --plug target/wasm32-wasip2/release/arithmetic_calculator.wasm \
  --plug target/wasm32-wasip2/release/trigonometric_calculator.wasm \
  --plug components/euclidian-calculator/euclidian-calculator.wasm \
  --plug components/logaritmic-calculator/bin/Release/net10.0/wasi-wasm/publish/logaritmic-calculator.wasm \
  --plug components/statistics-calculator/statistics-calculator.wasm \
  --plug components/complex-calculator/complex-calculator.wasm \
  target/wasm32-wasip2/release/the_calculator.wasm \
  -o components/the-calculator/the-calculator.wasm
```

Output: `components/the-calculator/the-calculator.wasm`

Verify the composed component exposes only the single `calculate` export and no sub-component imports:

```sh
wasm-tools component wit components/the-calculator/the-calculator.wasm | grep -E "^  (import|export)"
```

Exercise both WAT variants and the composed calculator (including existing scalar functions):

```sh
components/complex-calculator/test.sh --composed
wasmtime run --invoke 'calculate("cadd(1,2,3,4)")' components/the-calculator/the-calculator.wasm
# → "4+6i"
wasmtime run --invoke 'calculate("cadd(1,-2,3,-4)")' components/the-calculator/the-calculator.wasm
# → "4-6i"
```

`cadd` requires exactly four numeric arguments, ordered `re1, im1, re2, im2`; malformed input uses the existing `Error: ...` response format. Existing `add` still adds two real numbers.

### Step 8 — Build and run: thecalculatorspin

```sh
cd applications/thecalculatorspin

# Compile to WASM and compose with the-calculator
spin build

# Start the HTTP server
spin up --listen 127.0.0.1:3000
```

Test in another terminal:
```sh
curl "http://127.0.0.1:3000/?calculate=add(2,3)"      # → 5
curl "http://127.0.0.1:3000/?calculate=sin(30)"        # → 0.5
curl "http://127.0.0.1:3000/?calculate=multiply(6,7)"  # → 42
```

See **[Run with Spin](#run-with-spin-thecalculatorspin)** below for the full list of curl examples.

## Run with wasmtime

Requires [wasmtime](https://wasmtime.dev/) ≥ 18. Arguments use [WAVE syntax](https://github.com/bytecodealliance/wasm-tools/tree/main/crates/wasm-wave#readme) — the function call and its arguments are passed as a single quoted string.

### `the-calculator` (composed component)

```sh
# Arithmetic
wasmtime run --invoke 'calculate("add(2,2)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("subtract(10,3)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("multiply(6,7)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("divide(9,3)")' components/the-calculator/the-calculator.wasm

# Trigonometric (degrees)
wasmtime run --invoke 'calculate("sin(90)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("cos(0)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("tan(45)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("arctan(1)")' components/the-calculator/the-calculator.wasm

# Modulo / integer division
wasmtime run --invoke 'calculate("mod(10,3)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("div(10,3)")' components/the-calculator/the-calculator.wasm

# Logarithmic
wasmtime run --invoke 'calculate("e()")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("ln(2.718281828)")' components/the-calculator/the-calculator.wasm

# Statistics (variable number of arguments)
wasmtime run --invoke 'calculate("sum(1,2,3,4,5)")' components/the-calculator/the-calculator.wasm
wasmtime run --invoke 'calculate("avg(1,2,3,4,5)")' components/the-calculator/the-calculator.wasm
```

Errors are returned as strings:

```sh
wasmtime run --invoke 'calculate("divide(5,0)")' components/the-calculator/the-calculator.wasm
# → "Error: division by zero"

wasmtime run --invoke 'calculate("unknown(1)")' components/the-calculator/the-calculator.wasm
# → "Error: Unknown function: 'unknown'"
```




## Run interactively with `thecalculatorcli`

`thecalculatorcli` is a WASI CLI Rust component that provides an interactive calculator prompt. It imports `the-calculator` and is composed with it using `wac`.

### Prerequisites

- Rust with `wasm32-wasip2` target: `rustup target add wasm32-wasip2`
- `wac-cli`: `cargo install wac-cli`
- `wasmtime` ≥ 18

### Build

```sh
cd applications/thecalculatorcli
cargo build --target wasm32-wasip2 --release
wac plug \
  --plug ../../components/the-calculator/the-calculator.wasm \
  target/wasm32-wasip2/release/thecalculatorcli.wasm \
  -o thecalculatorcli-composed.wasm
```

### Run

```sh
wasmtime run applications/thecalculatorcli/thecalculatorcli-composed.wasm
```

Example session:

```
Scientific Calculator — type 'q' to quit
Supported: add  subtract  multiply  divide  sin  cos  tan  arctan
           mod  div  e  ln  sum  avg
Complex:   cadd  csub  cmul  cdiv  cpow  clog (re1,im1,re2,im2)
           ...

calculate: add(2,2)
4
calculate: multiply(6,7)
42
calculate: sin(30)
0.49999999999999994
calculate: sum(1,2,3,4,5)
15
calculate: cadd(1,2,3,4)
4+6i
calculate: q
```

Type any expression supported by `the-calculator`. Enter `q` or `quit` to exit.

---

## Run with Spin (`thecalculatorspin`)

`thecalculatorspin` is built with Spin CLI v4.3.1 and exposes `the-calculator` as an HTTP endpoint. The Rust build still targets `wasm32-wasip2`; Spin SDK 8 provides the WASI HTTP 0.3.2 handler bindings. This lets the app compose with the existing calculator components without migrating them to Preview 3.

### Prerequisites

```sh
# Install Spin v4.3.1
curl -fsSL https://spinframework.dev/downloads/install.sh | bash -s -- -v v4.3.1
# or manually: https://github.com/spinframework/spin/releases

# Install wac (WASM composition tool)
cargo install wac-cli
```

### Build the Spin app

```sh
cd applications/thecalculatorspin

# 1. Compile to WASM (wasm32-wasip2)
cargo build --target wasm32-wasip2 --release

# 2. Compose with the-calculator
wac plug --plug ../../components/the-calculator/the-calculator.wasm \
  target/wasm32-wasip2/release/thecalculatorspin.wasm \
  -o thecalculatorspin-composed.wasm
```

Or use `spin build` to run both steps via the build command in `spin.toml`:

```sh
cd applications/thecalculatorspin
spin build
```

### Observe requests with Spin Dashboard

Install the experimental [Spin Dashboard](https://github.com/radu-matei/dash)
plugin, then run this from the repository root:

```sh
spin plugins install --url https://github.com/radu-matei/dash/releases/download/canary/dashboard.json
bash applications/thecalculatorspin/run-dashboard.sh --no-open
```

Open `http://127.0.0.1:3001` and send a request to the calculator:

```sh
curl -fsSG --data-urlencode 'calculate=cmul(1,2,3,4)' http://127.0.0.1:3002/
```

The dashboard shows Spin's HTTP traces and metrics, plus `calculator.request`
logs with the HTTP status, normalized calculator function, outcome, and handler
duration in microseconds. Calculation errors still return HTTP 200 and are
identified by `outcome=calculation_error`. Use `SPIN_HTTP_PORT`, `--port`, and
`--otel-port` to avoid conflicts. The app listens on loopback, but this plugin
version binds its UI and OTLP receiver to all interfaces. Run it only on a
trusted or isolated network. The calculator log does not include operands or
raw input, but Spin's built-in HTTP traces can include the query string.

### Run and call the HTTP API

```sh
cd applications/thecalculatorspin
spin up --listen 127.0.0.1:3000
```

In another terminal:

```sh
# Arithmetic
curl "http://127.0.0.1:3000/?calculate=add(2,3)"         # → 5
curl "http://127.0.0.1:3000/?calculate=subtract(10,4)"   # → 6
curl "http://127.0.0.1:3000/?calculate=multiply(6,7)"    # → 42
curl "http://127.0.0.1:3000/?calculate=divide(9,3)"      # → 3

# Trigonometric (degrees)
curl "http://127.0.0.1:3000/?calculate=sin(30)"          # → 0.5
curl "http://127.0.0.1:3000/?calculate=cos(60)"          # → 0.5
curl "http://127.0.0.1:3000/?calculate=tan(45)"          # → 1
curl "http://127.0.0.1:3000/?calculate=arctan(1)"        # → 45

# Modulo / integer division
curl "http://127.0.0.1:3000/?calculate=mod(10,3)"        # → 1
curl "http://127.0.0.1:3000/?calculate=div(10,3)"        # → 3

# Logarithmic
curl "http://127.0.0.1:3000/?calculate=e()"              # → 2.718281828...
curl "http://127.0.0.1:3000/?calculate=ln(2.718281828)"  # → ~1

# Statistics
curl "http://127.0.0.1:3000/?calculate=sum(1,2,3,4,5)"  # → 15
curl "http://127.0.0.1:3000/?calculate=avg(1,2,3,4,5)"  # → 3

# Complex addition: (re1 + im1*i) + (re2 + im2*i)
curl "http://127.0.0.1:3000/?calculate=cadd(1,2,3,4)"   # → 4+6i
curl "http://127.0.0.1:3000/?calculate=cadd(1,-2,3,-4)" # → 4-6i
```

## Deploy on k3d or kind / SpinKube (local Kubernetes)

The `deploy/thecalculatordepl/` folder is the shared local entrypoint for running `thecalculatorspin` on either a [k3d](https://k3d.io) or [kind](https://kind.sigs.k8s.io) cluster with [SpinKube](https://www.spinkube.dev) and [KEDA](https://keda.sh) HTTP autoscaling. It defaults to **k3d**; set `CLUSTER_PROVIDER=kind` to switch to the kind path.

### How it works

```
curl localhost:3000
  → Traefik (k3d port 3000→80)
    → KEDA HTTP interceptor proxy  ← buffers requests, triggers scale-up
      → thecalculatorspin (SpinApp pod, wasmtime-spin-v2 runtime)
```

KEDA HTTP Add-on watches incoming request volume and scales the deployment between 1 and 5 replicas. After 60 s of inactivity, replicas return to 1.

The complex-addition update has also been deployed to the laptop's existing k3d cluster and exercised through `http://localhost:3000/?calculate=cadd(1,2,3,4)`. That deployment uses its existing local OCI registry because the laptop's GHCR token lacked package-write permission. This is separate from the shared k3d script's GHCR publishing path: an existing local registry needs an HTTP endpoint configured in containerd on each node, and the SpinApp should reference the pushed image by digest. The kind deployment pack below automates its own local-registry setup.

### Prerequisites

| Tool | Version | Install |
|---|---|---|
| [k3d](https://k3d.io) or [kind](https://kind.sigs.k8s.io) | k3d ≥ 5.0 / kind ≥ 0.20 | `brew install k3d` or `brew install kind` |
| [kubectl](https://kubernetes.io/docs/tasks/tools/) | any | `brew install kubectl` |
| [Helm](https://helm.sh) | ≥ 3.0 | `brew install helm` |
| [Spin CLI](https://spinframework.dev/install) | 4.3.1 | `curl -fsSL https://spinframework.dev/downloads/install.sh \| bash -s -- -v v4.3.1` |
| Docker (Docker Desktop / Rancher Desktop / OrbStack) | running | required by k3d |

### Deploy

```sh
# From the repo root — default local provider is k3d:
bash deploy/thecalculatordepl/deploy.sh

# Use kind instead (reads deploy/thecalculatordepl/kind-config.yaml):
CLUSTER_PROVIDER=kind bash deploy/thecalculatordepl/deploy.sh
```

The script performs these steps in order:

1. **Select provider** — `k3d` by default, or `kind` when `CLUSTER_PROVIDER=kind`
2. **k3d path** — uses `deploy/thecalculatordepl/k3d-config.yaml`, pushes to `ghcr.io`, creates an `imagePullSecret`, patches Traefik's `ExternalName` support, then installs Runtime Class Manager, spin-operator, KEDA, and the app resources
3. **kind path** — uses `deploy/thecalculatordepl/kind-config.yaml` and delegates to the tested `deploy/thecalculatordepl-kind/` implementation, which defaults to a local OCI registry at `localhost:5001`, configures kind's registry alias, then installs the same SpinKube/KEDA stack

### Test

```sh
curl "http://localhost:3000/?calculate=add(2,3)"       # → 5
curl "http://localhost:3000/?calculate=multiply(6,7)"  # → 42
curl "http://localhost:3000/?calculate=sin(30)"         # → 0.5
```

### Check autoscaling

```sh
# Current state of the HTTPScaledObject
kubectl get httpscaledobject thecalculatorspin

# Watch pods scale up under load
kubectl get pods -n default -w

# Watch the underlying ScaledObject / HPA
kubectl get scaledobject -n default
kubectl get hpa -n default
```

### Tear down

```sh
bash deploy/thecalculatordepl/teardown.sh

# Or remove the kind cluster created by the same entrypoint:
CLUSTER_PROVIDER=kind bash deploy/thecalculatordepl/teardown.sh
```

### Files

| File | Purpose |
|---|---|
| `deploy/thecalculatordepl/deploy.sh` | Full end-to-end deploy script |
| `deploy/thecalculatordepl/teardown.sh` | Delete the cluster |
| `deploy/thecalculatordepl/k3d-config.yaml` | k3d cluster spec (stock k3s nodes, port 3000→80) |
| `deploy/thecalculatordepl/kind-config.yaml` | kind cluster spec (shim-enabled node image, `ingress-ready` label, hostPort mappings) |
| `deploy/thecalculatordepl/traefik-helmchartconfig.yaml` | Enables Traefik `ExternalName` backends for the KEDA interceptor |
| `deploy/thecalculatordepl/spinapp.yaml` | SpinApp CR + ExternalName proxy Service + Traefik Ingress |
| `deploy/thecalculatordepl/httpscaledobject.yaml` | KEDA HTTPScaledObject (min=1 → max=5) |

### Notes

- **k3d registry path:** by default, the shared local script's k3d mode pushes `ghcr.io/uhansen/thecalculatorspin:latest` and creates an `imagePullSecret` (`ghcr-pull-secret`) in the cluster using `GHCR_TOKEN`, `CR_PAT`, `GITHUB_TOKEN`, or the GitHub CLI token. The token must include `write:packages` to push.
- **kind registry path:** `CLUSTER_PROVIDER=kind` uses the local OCI registry flow from `deploy/thecalculatordepl-kind/` by default, so no GHCR package-write scope is required unless you explicitly set `REGISTRY_MODE=ghcr`.
- **Pull credentials:** when `~/.docker/config.json` already contains working GHCR credentials, the k3d path reuses that file for the Kubernetes pull secret. This is more reliable than the GitHub CLI token for private package pulls.
- **Re-deploying:** Re-run `deploy.sh` to push a new build and refresh the imagePullSecret, then `kubectl rollout restart deployment/thecalculatorspin`.
- **min=1 (not 0):** The spin-operator reconciles `replicas: 1` from the SpinApp spec. Setting `min: 1` in the `HTTPScaledObject` keeps both controllers in agreement. True scale-to-zero would require removing the `replicas` field from the SpinApp and is not yet supported cleanly by spin-operator v0.6.1.
- **Current k3d cluster version:** the existing in-place `uha-cluster` remains on K3s **v1.35.2+k3s1**. k3d's supported edit/update surface does not provide a node-image/K3s upgrade path for an existing cluster, so moving the running cluster to newer K3s releases would require a cluster replacement workflow outside this repo's no-recreate local upgrade path.
- The upstream shim-specific k3d node image is no longer published. This repo uses standard k3d nodes plus Runtime Class Manager installing shim **v0.28.0**.
- The repo targets Spin CLI **4.3.1**, `spin-sdk` **8.0.0**, `wac-cli` **0.10.1**, and `componentize-py` **0.25.0**. Shim **v0.28.0** embeds Spin **4.3.0**; upgrading the CLI does not apply the 4.3.1 security patch to the cluster runtime. The calculator components remain on WASI Preview 2.

## Deploy on kind (local Kubernetes)

The `deploy/thecalculatordepl-kind/` folder contains the standalone kind implementation used by `CLUSTER_PROVIDER=kind bash deploy/thecalculatordepl/deploy.sh`. You can still run it directly when you want to work with the kind-specific pack on its own.

### How it works

```
curl localhost:3000
  → Traefik (kind hostPort 3000→80 via extraPortMappings)
    → KEDA HTTP interceptor proxy  ← buffers requests, triggers scale-up
      → thecalculatorspin (SpinApp pod, wasmtime-spin-v2 runtime)
```

The kind variant still uses the official [`containerd-shim-spin/kind`](https://github.com/spinframework/containerd-shim-spin/pkgs/container/containerd-shim-spin%2Fkind) node image, but it also installs Runtime Class Manager to ensure the `spin` runtime is configured consistently on the node before deploying the app. Traefik is exposed via `hostPort` (through kind's `extraPortMappings`) instead of a cloud load balancer.

### Prerequisites

| Tool | Version | Install |
|---|---|---|
| [kind](https://kind.sigs.k8s.io) | ≥ 0.20 | `brew install kind` / [kind.sigs.k8s.io](https://kind.sigs.k8s.io/#installation-and-usage) |
| [kubectl](https://kubernetes.io/docs/tasks/tools/) | any | `brew install kubectl` |
| [Helm](https://helm.sh) | ≥ 3.0 | `brew install helm` |
| [Spin CLI](https://spinframework.dev/install) | 4.3.1 | `curl -fsSL https://spinframework.dev/downloads/install.sh \| bash -s -- -v v4.3.1` |
| Docker | running | required by kind |

### Deploy

```sh
CLUSTER_PROVIDER=kind bash deploy/thecalculatordepl/deploy.sh
# or run the standalone kind pack directly:
bash deploy/thecalculatordepl-kind/deploy.sh
```

The script performs these steps in order:

1. **Push image** — by default, pushes the Spin app to a local OCI registry at `localhost:5001` (created automatically if needed), avoiding any GHCR token requirement on local kind setups. Set `REGISTRY_MODE=ghcr` to use the same `ghcr.io` flow as the other deploy variants.
2. **Create or reuse cluster** — a new `uha-cluster` uses the shim-enabled node image (`ghcr.io/spinframework/containerd-shim-spin/kind:v0.28.0`), with `extraPortMappings` for host ports 3000→80 and 3443→443
3. **Configure local registry access** — when using the default local registry mode, configures the kind node's containerd registry alias so Kubernetes can pull `localhost:5001/...` images successfully
4. **Runtime Class Manager + shim** — labels the node, installs the shim, and ensures `wasmtime-spin-v2` is backed by a real `spin` runtime on the kind node
5. **cert-manager**, **spin-operator**, **KEDA** + **KEDA HTTP Add-on** — same versions as the k3d script
6. **Traefik** — installed via Helm with `hostPort` ingress instead of a cloud `LoadBalancer`
7. **SpinApp + HTTPScaledObject** — deploys the app and configures autoscaling (min=1, max=5, scaledownPeriod=60s)

### Update an existing kind application

To rebuild and roll out only the calculator, without reinstalling the kind or SpinKube stack:

```sh
npm ci --prefix components/euclidian-calculator # First setup, or after npm lockfile changes
bash deploy/thecalculatordepl-kind/update-app.sh
```

The update requires the component build tools listed above (`uvx` can run the pinned `componentize-py` if it is not on `PATH`), plus `spin`, `kubectl`, `curl`, and `sha256sum`. It defaults to `kind-uha-cluster`, namespace `default`, app `thecalculatorspin`, and HTTP port `3000`. Override with `CLUSTER_NAME`, `NAMESPACE`, `APP_NAME`, or `HOST_HTTP_PORT`. The registry and HTTP host are taken from the current SpinApp image and Ingress; this command requires an existing `localhost:<port>` OCI registry configured for the cluster.

The script rebuilds all six components and the Spin app, pushes an artifact-derived tag, and sets only the SpinApp image to the registry manifest digest. It waits for the operator-managed Deployment and verifies complex arithmetic through ingress. It prints a rollback command before changing the image. Run that command if needed, then wait for the operator to reconcile and confirm the old image is serving again. The rollback command refuses to overwrite a subsequent image update.

The deployed app records operation logs even without a collector:

```sh
kubectl --context kind-uha-cluster -n default logs deployment/thecalculatorspin --tail=50
```

To export cluster telemetry, configure a **dedicated** `SpinAppExecutor` in the
same namespace and point only this SpinApp's `spec.executor` at it. For the
default kind pack, use a separate executor with the following settings:

```yaml
apiVersion: core.spinkube.dev/v1alpha1
kind: SpinAppExecutor
metadata:
  name: thecalculatorspin-otel
  namespace: default
spec:
  createDeployment: true
  deploymentConfig:
    installDefaultCACerts: true
    runtimeClassName: wasmtime-spin-v2
    otel:
      exporter_otlp_endpoint: http://your-collector:4318
```

Replace the endpoint with a trusted, pod-reachable OTLP/HTTP receiver, then
apply the executor and set `spec.executor` to `thecalculatorspin-otel`. For a
temporary Dash session, use its OTLP receiver, not its UI port or the pod's
loopback address. To stop exporting, restore `spec.executor` to
`containerd-shim-spin` and wait for the rollout before stopping the receiver.
Do not modify the shared executor or the operator-managed Deployment.

To rebuild the CLI separately, first run `bash components/the-calculator/build.sh`, then follow the [CLI build instructions](#run-interactively-with-thecalculatorcli).

### Test

```sh
curl -H 'Host: thecalculatorspin.local' 'http://localhost:3000/?calculate=add(2,3)'     # → 5
curl -H 'Host: thecalculatorspin.local' 'http://localhost:3000/?calculate=cmul(1,2,3,4)' # → -5+10i
```

### Tear down

```sh
bash deploy/thecalculatordepl-kind/teardown.sh
```

### Files

| File | Purpose |
|---|---|
| `deploy/thecalculatordepl-kind/deploy.sh` | Full end-to-end deploy script |
| `deploy/thecalculatordepl-kind/update-app.sh` | Rebuild and update only an existing SpinApp |
| `deploy/thecalculatordepl-kind/teardown.sh` | Delete the `uha-cluster` kind cluster |
| `deploy/thecalculatordepl-kind/kind-config.yaml` | kind cluster spec (shim-enabled node image, `ingress-ready` label, hostPort mappings) |
| `deploy/thecalculatordepl-kind/traefik-values.yaml` | Traefik Helm values (hostPort ingress, no cloud LB) |
| `deploy/thecalculatordepl-kind/spinapp.yaml` | SpinApp CR + ExternalName proxy Service + Traefik Ingress |
| `deploy/thecalculatordepl-kind/httpscaledobject.yaml` | KEDA HTTPScaledObject (min=1 → max=5) |

### Notes

- Useful overrides: `REGISTRY_MODE` (`local` by default; set to `ghcr` to reuse the GitHub Container Registry flow), `LOCAL_REGISTRY_NAME` (default `kind-registry`), `LOCAL_REGISTRY_PORT` (default `5001`), `CLUSTER_NAME` (default `uha-cluster`), `KIND_NODE_IMAGE` (defaults to the kind image matching `SPIN_SHIM_VERSION`), `HOST_HTTP_PORT`/`HOST_HTTPS_PORT` (default `3000`/`3443`).
- Traefik is recreated on chart upgrades because two pods cannot bind the same host ports on the single kind node. Expect a brief ingress interruption.
- This creates a cluster independent from any other kind clusters already running on the machine (kind context `kind-${CLUSTER_NAME}`) — it does not touch or reuse other clusters.
- In the default local-registry mode, no image pull secret is needed; the kind node is configured to resolve `localhost:5001` to the registry container directly.
- As with the k3d script, `min: 1` (not `0`) keeps spin-operator and the `HTTPScaledObject` in agreement — true scale-to-zero is not yet supported cleanly by spin-operator v0.6.1.

## Deploy on Hetzner Cloud, AWS EKS, and Azure AKS

The repo now includes three end-to-end cloud deployment variants for the same
SpinKube + KEDA HTTP architecture used locally:

- `deploy/thecalculatordepl-hetzner/` — self-managed `k3s` on Hetzner Cloud VMs
- `deploy/thecalculatordepl-aws/` — Amazon EKS via `eksctl`
- `deploy/thecalculatordepl-azure/` — Azure Kubernetes Service via `az aks`

All three variants:

- push the Spin app to `ghcr.io/uhansen/thecalculatorspin:latest`
- install Traefik, cert-manager, Runtime Class Manager, `containerd-shim-spin`,
  spin-operator, KEDA, and the KEDA HTTP Add-on
- deploy the `SpinApp`, route ingress traffic through the KEDA interceptor, and
  verify the API with:

```sh
curl -H 'Host: thecalculatorspin.local' "http://<load-balancer-address>/?calculate=add(2,3)"
```

### Shared prerequisites

| Tool | Purpose |
|---|---|
| `kubectl` | Cluster access |
| `helm` | Traefik, Runtime Class Manager, spin-operator, KEDA, Hetzner CCM |
| `spin` | Push the WASM app to `ghcr.io` |
| `gh` | Registry token fallback for `ghcr.io` |
| `curl` | Verification |

You also need a token that can push to GitHub Container Registry:

- preferred: `GHCR_TOKEN`, `CR_PAT`, or `GITHUB_TOKEN`
- fallback: an authenticated `gh auth login` session

> [!WARNING]
> These scripts create real cloud resources and can incur charges until you run
> the corresponding `teardown.sh`.

### Hetzner Cloud (`deploy/thecalculatordepl-hetzner/`)

Prerequisites:

- `hcloud`, `jq`, `ssh`, `scp`
- `HCLOUD_TOKEN`
- `HCLOUD_SSH_KEY` set to an SSH key name or ID already registered in your
  Hetzner Cloud project

What the script does:

1. Creates or reuses a private network and firewall
2. Creates one control-plane VM and `WORKER_COUNT` agent VMs
3. Installs `k3s` with `--cloud-provider=external`
4. Installs the Hetzner Cloud Controller Manager so `Service type=LoadBalancer`
   provisions a Hetzner load balancer
5. Installs the shared SpinKube + KEDA stack and deploys the app

Run it:

```sh
bash deploy/thecalculatordepl-hetzner/deploy.sh
```

Tear it down:

```sh
bash deploy/thecalculatordepl-hetzner/teardown.sh
```

Useful overrides:

- `CLUSTER_NAME`
- `HCLOUD_LOCATION`
- `HCLOUD_SERVER_TYPE`
- `WORKER_COUNT`
- `KUBECONFIG_PATH`

### Hetzner Cloud kubeadm (`deploy/thecalculatordepl-hetzner-kubeadm/`)

This directory adds a **second Hetzner deployment path** beside the existing
`k3s`-based one:

1. `deploy/thecalculatordepl-hetzner/` — the original `k3s` + Traefik flow
2. `deploy/thecalculatordepl-hetzner-kubeadm/` — a kubeadm/containerd/flannel
   flow inspired by the Hetzner community Kubernetes tutorial

Prerequisites:

- `hcloud`
- `jq`
- `ssh`
- `scp`
- `kubectl`
- `helm`
- `spin`
- `gh`
- `curl`
- `sed`
- `HCLOUD_TOKEN`
- `HCLOUD_SSH_KEY` set to an existing Hetzner Cloud SSH key

The script creates or reuses a Hetzner network, firewall, one control-plane
server, and worker servers, bootstraps them with kubeadm, installs Hetzner
CCM, flannel, Hetzner CSI, Envoy Gateway, SpinKube, KEDA, and the app.

Run it:

```sh
bash deploy/thecalculatordepl-hetzner-kubeadm/deploy.sh
```

Tear it down:

```sh
bash deploy/thecalculatordepl-hetzner-kubeadm/teardown.sh
```

Useful overrides:

- `CLUSTER_NAME`
- `HCLOUD_LOCATION`
- `HCLOUD_NETWORK_ZONE`
- `CONTROL_PLANE_SERVER_TYPE`
- `WORKER_SERVER_TYPE`
- `WORKER_COUNT`
- `KUBERNETES_VERSION`
- `HCLOUD_LOAD_BALANCER_NAME`
- `HCLOUD_LOAD_BALANCER_LOCATION`
- `HCLOUD_LOAD_BALANCER_TYPE`

Hetzner kubeadm-specific notes:

- uses **Envoy Gateway** instead of Traefik
- follows the tutorial’s kubeadm/containerd/flannel approach instead of `k3s`
- installs Hetzner CCM and Hetzner CSI explicitly
- exposes Envoy with Hetzner Load Balancer annotations on
  `Service type=LoadBalancer`

### AWS EKS (`deploy/thecalculatordepl-aws/`)

Prerequisites:

- `aws`
- `eksctl`
- AWS credentials with permission to create EKS, EC2, IAM, and networking resources

This directory now contains **two AWS deployment paths**:

1. `deploy.sh` / `teardown.sh` — the existing `eksctl` + Traefik flow
2. `terraform/` — a Terraform-managed EKS + Envoy Gateway + SpinKube flow

The script renders `eksctl-cluster.yaml`, creates a managed-node-group EKS
cluster if needed, updates kubeconfig, then installs the shared stack.

Run it:

```sh
bash deploy/thecalculatordepl-aws/deploy.sh
```

Terraform alternative:

```sh
bash deploy/thecalculatordepl-aws/terraform/deploy.sh
```

Tear it down:

```sh
bash deploy/thecalculatordepl-aws/teardown.sh
```

Useful overrides:

- `AWS_REGION`
- `CLUSTER_NAME`
- `NODE_COUNT`
- `NODE_INSTANCE_TYPE`

Terraform-specific notes:

- uses **Envoy Gateway** instead of Traefik
- installs AWS Load Balancer Controller, Runtime Class Manager, SpinKube, KEDA,
  and the app through Terraform-managed Helm/Kubernetes resources
- expects a private GHCR image pull token and stores that Kubernetes secret in
  Terraform state, so use the provided encrypted S3 backend bootstrap
- `deploy/thecalculatordepl-aws/terraform/teardown.sh` destroys the main stack;
  set `DESTROY_BACKEND=true` to remove the S3 backend too

### Azure AKS (`deploy/thecalculatordepl-azure/`)

Prerequisites:

- `az`
- an authenticated `az login` session
- permission to create resource groups, AKS clusters, and load balancers

This directory now contains **two Azure deployment paths**:

1. `deploy.sh` / `teardown.sh` — the existing `az aks` + Traefik flow
2. `terraform/` — a Terraform-managed AKS + Envoy Gateway + SpinKube flow

The script creates or reuses a resource group and AKS cluster, refreshes
kubeconfig, and installs the shared stack.

Run it:

```sh
bash deploy/thecalculatordepl-azure/deploy.sh
```

Terraform alternative:

```sh
bash deploy/thecalculatordepl-azure/terraform/deploy.sh
```

Tear it down:

```sh
bash deploy/thecalculatordepl-azure/teardown.sh
```

Useful overrides:

- `AZ_LOCATION`
- `AZ_RESOURCE_GROUP`
- `CLUSTER_NAME`
- `NODE_COUNT`
- `NODE_VM_SIZE`

Terraform-specific notes:

- uses **Envoy Gateway** instead of Traefik
- uses **Azure CNI Overlay** networking for the AKS cluster
- does **not** install a separate load-balancer controller — AKS's built-in
  cloud provider provisions the public Azure Load Balancer for the Envoy
  `Service type=LoadBalancer`
- installs Runtime Class Manager, SpinKube, KEDA, and the app through
  Terraform-managed Helm/Kubernetes resources
- expects a private GHCR image pull token and stores that Kubernetes secret in
  Terraform state, so use the provided encrypted Azure Storage bootstrap
- `deploy/thecalculatordepl-azure/terraform/teardown.sh` destroys the main
  stack; set `DESTROY_BACKEND=true` to remove the Azure Storage backend too

### Telekom / T Cloud Public CCE (`deploy/thecalculatordepl-telekom/`)

Prerequisites:

- OpenTelekomCloud / Telekom T Cloud Public credentials via `OS_CLOUD` or the
  common `OS_*` OpenStack environment variables
- an existing VPC and subnet
- an existing SSH key pair in the target project
- `kubectl`, `helm`, `spin`, `gh`, and Terraform (directly or through `mise`)

This deployment path uses a **bash wrapper with embedded Terraform**:

- Terraform creates or reuses the CCE cluster and retrieves kubeconfig
- the wrapper then installs Envoy Gateway, Runtime Class Manager, SpinKube,
  KEDA, and the app with `helm`/`kubectl`

Run it:

```sh
bash deploy/thecalculatordepl-telekom/deploy.sh
```

Tear it down:

```sh
bash deploy/thecalculatordepl-telekom/teardown.sh
```

Required overrides:

- `CCE_VPC_ID`
- `CCE_SUBNET_ID`
- `CCE_AVAILABILITY_ZONE`
- `CCE_SSH_KEY_NAME`

Useful overrides:

- `CLUSTER_NAME`
- `CCE_CLUSTER_FLAVOR`
- `CCE_CLUSTER_VERSION`
- `CCE_NODE_FLAVOR`
- `CCE_NODE_COUNT`
- `CCE_EXISTING_CLUSTER_ID` or `CCE_EXISTING_CLUSTER_NAME`
- `CCE_ELB_ID` to bind Envoy to an existing ELB instead of autocreating one

Telekom-specific notes:

- uses **Envoy Gateway** instead of Traefik
- expects existing networking instead of creating VPC/subnet resources
- creates or reuses a CCE cluster, then retrieves kubeconfig through the
  OpenTelekomCloud Terraform provider
- exposes Envoy with CCE ELB annotations on `Service type=LoadBalancer`
- leaves external VPC/subnet resources untouched during teardown
- skips cluster destruction when the deployment reused an existing cluster

### Shared implementation notes

- The common cloud-agnostic installation logic lives in
  `deploy/lib/spinkube-common.sh`.
- The Hetzner `k3s`, AWS shell, and Azure shell deploy scripts use Traefik as
  the ingress controller and expose it with each cloud's native
  `Service type=LoadBalancer` integration.
- The Hetzner kubeadm deployment and the Terraform AWS/Azure/Telekom paths use
  Envoy Gateway instead.
- The Telekom deployment and the Terraform AWS/Azure paths use Envoy Gateway
  for ingress and external exposure.
- The app is reached through the KEDA HTTP interceptor using the synthetic host
  `thecalculatorspin.local`; the scripts print the load balancer address to use
  with the `Host` header.
- As with the local k3d deploy, autoscaling is configured with `min: 1` because
  spin-operator still reconciles `replicas: 1` from the `SpinApp`.

## WASM Binary Sizes

| File | Size | Notes |
|---|---|---|
| `target/wasm32-wasip2/release/trigonometric_calculator.wasm` | 27 KB | Rust — no runtime overhead |
| `target/wasm32-wasip2/release/arithmetic_calculator.wasm` | 66 KB | Rust — no runtime overhead |
| `target/wasm32-wasip2/release/thecalculatorspin.wasm` | 262 KB | Spin HTTP shell (before composition) |
| `components/logaritmic-calculator/bin/Release/net10.0/wasi-wasm/publish/logaritmic-calculator.wasm` | 2.5 MB | C# / .NET 10 |
| `components/euclidian-calculator/euclidian-calculator.wasm` | 12 MB | TypeScript — embeds StarlingMonkey JS engine |
| `components/statistics-calculator/statistics-calculator.wasm` | 18 MB | Python — embeds CPython runtime |
| `components/the-calculator/the-calculator.wasm` | 32 MB | Composed: all 6 sub-components bundled |
| `applications/thecalculatorspin/thecalculatorspin-composed.wasm` | 32 MB | Composed Spin app (Spin shell + the-calculator) |
| `applications/thecalculatorcli/thecalculatorcli-composed.wasm` | 32 MB | Composed CLI REPL (CLI shell + the-calculator) |

> The size difference between languages is mainly due to embedded runtimes: Rust compiles directly to WASM with no runtime, while TypeScript (SpiderMonkey/StarlingMonkey) and Python (CPython) must bundle their interpreters inside the component.
