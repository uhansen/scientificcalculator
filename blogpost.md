# Building Polyglot Applications with WebAssembly Components

## Background

The scientific calculator takes six independently built WebAssembly components and composes them behind one `calculate` interface. The same calculation logic runs in an interactive CLI, a Spin HTTP app, and that same HTTP app deployed to Kubernetes with SpinKube.

## Tools prerequisites

- [Rust toolchain](https://www.rust-lang.org/tools/install) with the `wasm32-wasip2` target (CI uses Rust 1.98.1)
- [Cargo](https://doc.rust-lang.org/cargo/getting-started/installation.html) and `cargo install` access for building and installing WASM tooling
- [.NET SDK 10](https://dotnet.microsoft.com/download/dotnet/10.0) for the C# calculator component
- [Node.js 22](https://nodejs.org/) and [npm](https://www.npmjs.com/get-npm) for the TypeScript component
- [Python 3.12](https://www.python.org/downloads/) and [`componentize-py`](https://github.com/bytecodealliance/componentize-py) 0.25.0 (or `uvx` to run it) for the Python component
- [`wac-cli`](https://github.com/bytecodealliance/wac) 0.10.1 for composing the WebAssembly components
- [`wasm-tools`](https://github.com/bytecodealliance/wasm-tools) 1.261.0 and [Wasmtime](https://wasmtime.dev/) 41.0.3 for assembling, inspecting, and testing components
- [Spin](https://spinframework.dev/install) 4.3.1 for building, serving, and publishing the HTTP app
- [kind](https://kind.sigs.k8s.io/), Docker, Helm, and [`kubectl`](https://kubernetes.io/docs/tasks/tools/) for the local [SpinKube](https://www.spinkube.dev) walkthrough; [k3d](https://k3d.io) is an alternative

## What is WebAssembly?

WebAssembly (WASM) started life as a compilation target for the browser. The idea was simple: take performance-critical code written in C, C++, or Rust and run it at near-native speed inside a web page, without plugins and without trusting arbitrary native binaries. The first version shipped in all major browsers in 2017.

But WASM quickly outgrew the browser. Its portable binary format and sandboxed execution also make it an interesting target for server-side workloads, edge computing, plug-in systems, and portable tooling.

At its core, a WebAssembly module is a portable, sandboxed binary. It has no direct access to the file system, network, or operating system. The runtime bounds-checks linear memory access and controls which imports are available to the guest.

---

## Pros and Cons

### Advantages

**Portability**  
A `.wasm` binary can run across operating systems and CPU architectures when the runtime supports the binary's features and the host supplies its imports. A browser's support for core Wasm, for example, does not by itself make it a host for this calculator's WASI components.

**Language agnosticism**  
Rust, C, C++, Go, TypeScript, C#, Python, Swift, and many others can all compile to WASM. Teams can choose the language that fits the problem rather than the one the platform dictates.

**Security by default**  
The sandbox is opt-in outward, not opt-out. A module cannot read your files, open network connections, or call OS APIs unless the host explicitly provides those capabilities. This makes WASM an excellent foundation for running untrusted or third-party code safely.

**Explicit inputs and capabilities**

Host services such as clocks and randomness are explicit dependencies. That helps testing and auditing, but identical results across all hosts are not guaranteed.

**Potentially small, fast-starting artifacts**

The Rust trigonometry component is about 27 KB in the [documented build](README.md#wasm-binary-sizes), while the composed calculator is about 32 MB. Startup cost depends on what the artifact carries, the runtime, and the surrounding deployment.

**Isolation without containers**  
Multiple WASM modules can run in the same OS process with separately bounded memories. The host decides what may be shared; resource use and security depend on the runtime and deployment.

### Disadvantages

**Immature ecosystem**  
Tooling, debugging support, observability, and language-specific libraries are still catching up. Debugging a running WASM module is harder than debugging native code, and not every language's standard library works out of the box.

**Limited host access**  
The sandbox is both a strength and a constraint. [WASI](https://wasi.dev/) (WebAssembly System Interface) defines standard host interfaces for things like files, streams, and clocks. WASI is not a runtime: Wasmtime and Spin supply the relevant interfaces, and not every host supports every interface version. The Rust guests here target `wasm32-wasip2` (WASI Preview 2); the Spin SDK provides the HTTP handler bindings separately.

**Interoperability friction**  
Passing complex data (strings, lists, structs) between the host and a module — or between two modules — used to require manual, error-prone ABI glue. Each language runtime serialised data differently.

**No native threading model (yet)**  
WASM threads are available but limited. The threading proposal is still evolving, and shared-memory concurrency looks different from native threads.

**Binary size for managed languages**  
Compiling a .NET or Python runtime into a WASM module can produce large binaries (tens of megabytes). Toolchains like `componentize-dotnet` and `componentize-py` are improving this, but it remains a concern for size-sensitive deployments.

---

## The WASM Component Model

The original WASM spec only knows about integers, floats, and linear memory. Passing a string between two modules meant agreeing on a memory layout, writing glue code, and hoping nothing changed. This worked for single-module embeddings but broke down badly in multi-module systems.

The **Component Model** is a specification from the [Bytecode Alliance](https://bytecodealliance.org/) that solves this. It adds:

- **WIT (WebAssembly Interface Types)** — a high-level IDL for describing the interface a component exposes or requires. WIT understands strings, records, variants, lists, options, results, and resources. No more manual memory layout negotiations.
- **Component binaries** — a new binary format layered on top of core WASM modules. A component declares exactly what it exports and what it imports, in terms of WIT types.
- **Canonical ABI** — a standardised encoding that maps WIT values to linear memory, so any two components can exchange data regardless of which language they were written in.

A WIT interface looks like this:

```wit
package buildbyhansen:arithmetic-calculator@0.1.0;

interface arithmetic {
    add: func(x: f64, y: f64) -> f64;
    subtract: func(x: f64, y: f64) -> f64;
    multiply: func(x: f64, y: f64) -> f64;
    divide: func(x: f64, y: f64) -> result<f64, string>;
}

world calculator {
    export arithmetic;
}
```

Language toolchains (`wit-bindgen` for Rust, `jco` for TypeScript/JavaScript, `componentize-dotnet` for C#, `componentize-py` for Python) read this WIT file and generate the necessary boilerplate — imports, exports, type conversions — so that the developer only writes business logic.

The result is a component that is self-describing: its binary carries the full WIT interface, which any tool can read with `wasm-tools component wit my-component.wasm`.

## Writing a Component Directly in WAT

A guest-language compiler is not a requirement for the standalone addition example. The full [scientific complex calculator](README.md#complex-calculator-wat--rust) builds on this example and uses Rust for the additional math.

The standalone addition contract lives in `components/complex-calculator/wit/deps/legacy/world.wit`:

```wit
package buildbyhansen:complex-calculator@0.1.0;

interface complex {
    record complex-number {
        re: f64,
        im: f64,
    }
    add: func(a: complex-number, b: complex-number) -> complex-number;
}

world complex-calculator {
    export complex;
}
```

WIT specifies the types, not the implementation. To discover the core signatures and legacy export names expected by the Canonical ABI, inspect a dummy module:

```sh
wasm-tools component embed components/complex-calculator/wit/deps/legacy/world.wit \
  --dummy-names legacy -t
```

`--dummy-names legacy` already implies dummy generation; do not combine it with `--dummy`. The dummy function traps and is only a template, not the calculator implementation.

### From core-module WAT to a component

Each input record flattens into two `f64` values, so `add` takes four core parameters. Its result also has two fields, exceeding the Canonical ABI's single flat-result limit. The function therefore writes a 16-byte record into linear memory and returns its `i32` address:

```wat
(module
  (memory (export "memory") 1)
  (func (export "buildbyhansen:complex-calculator/complex@0.1.0#add")
    (param $a-re f64) (param $a-im f64)
    (param $b-re f64) (param $b-im f64)
    (result i32)
    (f64.store (i32.const 0)
      (f64.add (local.get $a-re) (local.get $b-re)))
    (f64.store offset=8 (i32.const 0)
      (f64.add (local.get $a-im) (local.get $b-im)))
    (i32.const 0)))
```

The static return area is 8-byte aligned: `re` is at offset 0 and `im` at offset 8. There are no dynamically allocated values, so this implementation needs neither an allocator nor post-return cleanup. The exported memory lets the canonical lift read the result.

Starting at the repository root:

```sh
cd components/complex-calculator
wasm-tools component embed wit/deps/legacy/world.wit complex.core.wat -o complex.core.wasm
wasm-tools component new complex.core.wasm -o complex-add.core-component.wasm
wasm-tools validate complex-add.core-component.wasm
wasm-tools component wit complex-add.core-component.wasm
wasmtime run --invoke 'add({re: 1, im: 2}, {re: 3, im: 4})' complex-add.core-component.wasm
# → {re: 4, im: 6}
cd ../..
```

### A complete component written in WAT

The alternative [`complex.component.wat`](components/complex-calculator/complex.component.wat) also writes the component layer by hand: it instantiates a core module, declares the record and function types, uses `canon lift` with the core memory, and exports the versioned `complex` interface instance. It skips `component embed` and `component new` entirely:

```sh
cd components/complex-calculator
wasm-tools parse complex.component.wat -o complex-add.direct-component.wasm
wasm-tools validate complex-add.direct-component.wasm
wasmtime run --invoke 'add({re: 1, im: 2}, {re: 3, im: 4})' complex-add.direct-component.wasm
# → {re: 4, im: 6}
cd ../..
```

Run `components/complex-calculator/build.sh` to test both variants and plug each into the scientific component. The scientific build with core-module addition (`complex-calculator.wasm`) is the one composed into `the-calculator`.

This is a deliberately small example: two `f64.add` instructions demonstrate the arithmetic, while the record result demonstrates the Canonical ABI's indirect return convention. Strings, lists, and resources would require more ABI machinery.

---

## Composition

If the Component Model gives components a shared language for describing interfaces, **composition** is the mechanism for wiring them together.

Rather than calling an HTTP endpoint or linking shared libraries at compile time, composition connects the *export* of one component to the *import* of another at the binary level, before the combined program ever runs. The result is a single WASM binary for the application logic, with host imports still supplied at runtime.

### How it works

The calculator has six providers across Rust, TypeScript, C#, and Python, with hand-written WAT inside the complex provider. A Rust shell imports all six:

```
arithmetic-calculator (Rust)       ─┐
trigonometric-calculator (Rust)    ─┤
euclidian-calculator (TypeScript)  ─┤
logaritmic-calculator (C#)         ─┼──► the-calculator (Rust shell)
statistics-calculator (Python)    ─┤
complex-calculator (Rust + WAT)    ─┘
```

The shell declares its imports and public interface in [`world.wit`](components/the-calculator/wit/world.wit):

```wit
package buildbyhansen:the-calculator@0.1.0;

interface calculator {
    calculate: func(expr: string) -> string;
}

world the-calculator {
    import buildbyhansen:arithmetic-calculator/arithmetic@0.1.0;
    import buildbyhansen:trigonometric-calculator/trigonometric@0.1.0;
    import buildbyhansen:euclidian-calculator/moddiv@0.1.0;
    import buildbyhansen:logaritmic-calculator/logaritmic@0.1.0;
    import buildbyhansen:statistics-calculator/statistics@0.1.0;
    import buildbyhansen:complex-calculator/complex@0.2.0;

    export calculator;
}
```

The `wac plug` tool resolves each import by matching it against the exports of the provided sub-components and links them together:

```sh
wac plug \
  --plug arithmetic_calculator.wasm \
  --plug trigonometric_calculator.wasm \
  --plug euclidian-calculator.wasm \
  --plug logaritmic-calculator.wasm \
  --plug statistics-calculator.wasm \
  --plug complex-calculator.wasm \
  the_calculator.wasm \
  -o the-calculator.wasm
```

From the repository root, [`build.sh`](components/the-calculator/build.sh) builds the providers, composes the shell, and runs the composed calculator checks. Install the TypeScript dependencies first:

```sh
npm ci --prefix components/euclidian-calculator
bash components/the-calculator/build.sh
```

The composed output has no unresolved calculator-provider imports; the WASI host APIs remain external. Its public interface is `buildbyhansen:the-calculator/calculator@0.1.0`. The shell dispatches expressions through that existing string API to the scientific `complex@0.2.0` provider. The scientific provider delegates `add` to the standalone WAT `complex@0.1.0` implementation and supplies multiplication, division, polar conversion, powers, roots, logs, and transcendental functions in Rust. Complex angles are in radians; real trigonometric commands use degrees. See the [complex command table](README.md#complex-calculator-wat--rust) for arguments, error behavior, and principal branches.

### Why this matters

**True polyglot systems without shared runtimes**  
The Rust runtime, the .NET runtime, the Python interpreter, and the JavaScript engine all coexist inside a single binary without needing to know about each other. The Component Model's Canonical ABI is the only shared contract.

**Composability at the binary level**  
Components can be combined without access to source code. A C# component is as composable as a Rust one — what matters is the WIT interface, not the implementation language.

**Fine-grained capability control**  
Because each component's imports and exports are explicit and verified, you can reason about what a composed system can and cannot do before running it.

**Reusable, versioned building blocks**  
A component that implements `buildbyhansen:arithmetic-calculator/arithmetic@0.1.0` can be swapped for any other conforming implementation. This enables a registry-based ecosystem of interchangeable components — much like npm or crates.io, but language-neutral and with strong interface contracts.

---

## Where Things Stand

The Component Model is still evolving. The specification is largely stable, the major toolchains have solid support, and runtimes like Wasmtime implement it in production. But the registry ecosystem, async support (WASI 0.3), and debugger integration are still maturing.

What exists today is already enough to build real, multi-language systems. After building the six providers and composing them into a single binary, invoke the public entry point with Wasmtime:

```sh
wasmtime run --invoke 'calculate("add(2,2)")' components/the-calculator/the-calculator.wasm
# → "4"
wasmtime run --invoke 'calculate("cadd(1,2,3,4)")' components/the-calculator/the-calculator.wasm
# → "4+6i"
wasmtime run --invoke 'calculate("cmul(1,2,3,4)")' components/the-calculator/the-calculator.wasm
# → "-5+10i"
```

The promise of WebAssembly was always portability. The Component Model extends that promise from *run anywhere* to *compose with anything*.

## An Interactive CLI with `thecalculatorcli`

Once `the-calculator` is composed into a single WASM binary it can be used directly from the command line — no HTTP server, no deployment, just `wasmtime run`. To make this ergonomic, `thecalculatorcli` is a WASI CLI Rust component that wraps `the-calculator` in an interactive REPL.

### What is WASI CLI?

[WASI CLI](https://github.com/WebAssembly/wasi-cli) standardises command-line program behaviour for WASI Preview 2 components: stdin/stdout/stderr streams, environment variables, process exit, and terminal detection. A component that exports `wasi:cli/run` can run as a command on a runtime that supports its interface versions and provides its imports.

When you target `wasm32-wasip2` in Rust and write a `main()` function, the Rust runtime automatically exports `wasi:cli/run`, so the component is a first-class WASI command with no extra boilerplate.

### The implementation

[`thecalculatorcli`](applications/thecalculatorcli/src/main.rs) imports `the-calculator` via WIT and reads from stdin in a loop. The entry point prints the command list; the excerpt below shows the loop:

```rust
wit_bindgen::generate!({
    path: "wit",
    world: "calculator-cli",
    generate_all,
});

use buildbyhansen::the_calculator::calculator::calculate;

fn main() {
    // Help output omitted.
    loop {
        print!("calculate: ");
        use std::io::Write;
        std::io::stdout().flush().unwrap();

        let mut line = String::new();
        match std::io::stdin().read_line(&mut line) {
            Ok(0) | Err(_) => break, // EOF
            Ok(_) => {}
        }

        let input = line.trim();
        if input == "q" || input == "quit" {
            break;
        }
        if input.is_empty() {
            continue;
        }

        let result = calculate(input);
        println!("{}", result);
    }
}
```

The WIT imports `buildbyhansen:the-calculator/calculator@0.1.0`. At composition time, `wac plug` embeds the full 32 MB composed calculator binary inside the CLI shell — the same mechanism as `thecalculatorspin`.

### Build and run

Build `the-calculator.wasm` first. From the repository root:

```sh
(
  cd applications/thecalculatorcli
  cargo build --target wasm32-wasip2 --release
  wac plug \
    --plug ../../components/the-calculator/the-calculator.wasm \
    target/wasm32-wasip2/release/thecalculatorcli.wasm \
    -o thecalculatorcli-composed.wasm
)
```

```sh
wasmtime run applications/thecalculatorcli/thecalculatorcli-composed.wasm
```

Example session:

```
Scientific Calculator — type 'q' to quit
Supported: add  subtract  multiply  divide  sin  cos  tan  arctan
           mod  div  e  ln  sum  avg
Complex:   cadd  csub  cmul  cdiv  cpow  clog (re1,im1,re2,im2)
           cneg  conj  crecip  cabs  carg  cre  cim  cpolar (re,im)
           csquare  ccube  csqrt  cexp  cln  clog10 (re,im)
           csin  ccos  ctan  casin  cacos  catan (re,im)
           csinh  ccosh  ctanh  casinh  cacosh  catanh (re,im)
           cisfinite  cisinfinite  cisnan (re,im)
           cfrompolar(radius,radians)  cpowreal(re,im,x)  cnthroot(re,im,n)
           Complex angles are in radians.

calculate: add(2,2)
4
calculate: multiply(6,7)
42
calculate: sin(30)
0.49999999999999994
calculate: sum(1,2,3,4,5)
15
calculate: cmul(1,2,3,4)
-5+10i
calculate: q
```

You can verify what the component actually exports:

```sh
wasm-tools component wit applications/thecalculatorcli/thecalculatorcli-composed.wasm | grep 'export wasi:cli/run'
```

This confirms it is a proper WASI P2 command. The Rust `main()` function maps directly to `wasi:cli/run` — no extra configuration needed.

### Why this matters

The same WIT interface and composition tool (`wac plug`) that builds the CLI REPL is used again for the Spin HTTP service in the next section. `the-calculator` is not a library — it is a self-contained binary component with a stable, versioned interface. Consuming it from a CLI or an HTTP handler requires nothing more than declaring the import in WIT and composing at build time. The Component Model's interface contract is the only shared dependency.

---

## Deploying as a Spin HTTP Application

Building a composed WASM binary is satisfying, but invoking it with `wasmtime run --invoke` from the command line is not how most software gets used. To make the calculator accessible as a real serverless service, we wrap it in a [Spin](https://spinframework.dev) HTTP application.

### What is Spin?

Spin is an open-source framework for building serverless-style applications on top of WebAssembly. You write a handler function; Spin provides the HTTP server, the WASI host implementation, and the runtime plumbing. The SDK generates the HTTP exports on the WASM component, so it can be composed with the calculator just like the CLI.

### The architecture

```
HTTP request
     │
     ▼
┌──────────────────────────────────────┐
│  thecalculatorspin                   │  ← Rust, Spin SDK 8
│  exports the SDK's HTTP handler      │
│  imports the-calculator              │
└────────────┬─────────────────────────┘
             │  (composed in by wac plug)
             ▼
┌──────────────────────────────────────┐
│  the-calculator.wasm                 │  ← composed component (6 providers)
│  arithmetic · trig · euclidian       │
│  logaritmic · statistics · complex   │
└──────────────────────────────────────┘
```

The Spin app imports the `calculate(string) → string` interface from `the-calculator`. At build time, `wac plug` fills that import by embedding the composed calculator directly into the Spin component. Spin satisfies the remaining host imports. The [manifest](applications/thecalculatorspin/spin.toml) routes `/...` to this component and grants no outbound hosts. Inspect `thecalculatorspin-composed.wasm` with `wasm-tools component wit` to see the SDK-generated `wasi:http/handler` export independently of the Rust build target.

### Implementing the handler

The [handler](applications/thecalculatorspin/src/lib.rs) uses `spin-sdk` 8's async `#[http_service]`. This excerpt omits logging and the missing-expression response:

```rust
use anyhow::Result;
use spin_sdk::http::{IntoResponse, Request};
use spin_sdk::http_service;

wit_bindgen::generate!({
    path: "wit",
    world: "calculator-import",
    generate_all,
});

#[http_service]
async fn handle(req: Request) -> Result<impl IntoResponse> {
    if req.method() != "GET" {
        return Ok(text_response(405, "Only GET is supported\n"));
    }
    let expr = get_expr(&req);
    let result = buildbyhansen::the_calculator::calculator::calculate(&expr);
    Ok(text_response(200, result))
}
```

`wit_bindgen::generate!` reads the local WIT file that declares the import of `buildbyhansen:the-calculator/calculator@0.1.0`, and generates the Rust bindings. The `calculate()` call looks like a normal function call — the Component Model handles the rest.

The handler extracts and decodes `calculate` from `req.uri().query()`. Non-GET requests receive HTTP 405. A missing or empty expression receives usage help with HTTP 200; calculator errors also return HTTP 200, with `Error: ...` in the plain-text response.

### Building the Spin app

From the repository root, build the composed calculator as above. Then:

```sh
cd applications/thecalculatorspin

cargo build --target wasm32-wasip2 --release

# Plug the-calculator into the Spin component
wac plug --plug ../../components/the-calculator/the-calculator.wasm \
  target/wasm32-wasip2/release/thecalculatorspin.wasm \
  -o thecalculatorspin-composed.wasm
```

Or in one command via `spin.toml`'s build hook:

```sh
spin build
```

### Running and calling the API

```sh
spin up --listen 127.0.0.1:3000
```

```sh
# Arithmetic
curl "http://127.0.0.1:3000/?calculate=add(2,3)"         # → 5
curl "http://127.0.0.1:3000/?calculate=multiply(6,7)"    # → 42
curl "http://127.0.0.1:3000/?calculate=divide(9,3)"      # → 3

# Trigonometric (degrees)
curl "http://127.0.0.1:3000/?calculate=sin(30)"          # → approximately 0.5
curl "http://127.0.0.1:3000/?calculate=arctan(1)"        # → 45

# Logarithmic
curl "http://127.0.0.1:3000/?calculate=e()"              # → 2.718281828...
curl "http://127.0.0.1:3000/?calculate=ln(2.718281828)"  # → ~1

# Statistics
curl "http://127.0.0.1:3000/?calculate=sum(1,2,3,4,5)"  # → 15
curl "http://127.0.0.1:3000/?calculate=avg(1,2,3,4,5)"  # → 3

# Complex arithmetic: re1, im1, re2, im2
curl "http://127.0.0.1:3000/?calculate=cadd(1,2,3,4)"   # → 4+6i
curl "http://127.0.0.1:3000/?calculate=cmul(1,2,3,4)"   # → -5+10i
curl "http://127.0.0.1:3000/?calculate=cdiv(1,2,0,0)"   # → Error: division by zero
```

### Observing requests with Dash

[Dash](https://github.com/radu-matei/dash) is an experimental Spin Dashboard plugin. Run these commands from the repository root after building the composed calculator:

```sh
spin plugins install --url https://github.com/radu-matei/dash/releases/download/canary/dashboard.json
bash applications/thecalculatorspin/run-dashboard.sh --no-open
```

Open `http://127.0.0.1:3001` for the dashboard, then call the app from another terminal:

```sh
curl -fsSG --data-urlencode 'calculate=cmul(1,2,3,4)' http://127.0.0.1:3002/
```

Dash receives Spin's built-in HTTP traces and metrics, plus an application log line per handled request. The `calculator.request` line records `http_status`, an allowlisted `function`, `outcome`, and `duration_us`. A calculation error therefore shows up as `outcome=calculation_error` even though its HTTP status is 200. The app writes the whole line to stderr in one call because Spin exports each write as a separate OpenTelemetry log record.

The application log excludes operands and raw expressions. Spin's HTTP traces can still include the query string. The helper binds the app to loopback, but this plugin version binds the dashboard and OTLP receiver to all interfaces. Use a trusted or isolated network.

### What this demonstrates

A few things stand out about this workflow:

**WASM composition scales to real services.** The same `wac plug` command used to compose six calculator sub-components is used again here — this time to embed a 32 MB composed binary inside a Spin HTTP handler. The mechanism is identical.

**The interface contract is the API.** The Spin handler doesn't know that `the-calculator` is made of Rust, TypeScript, C#, Python, and direct WAT. It sees one WIT interface: `calculate(string) → string`. Language implementation details are invisible at composition time.

**One artifact is not a performance benchmark.** The composed app still carries its guest runtimes. Measure cold starts and request latency in the target environment rather than inferring them from the packaging format.

The full source for `thecalculatorspin` is in the [scientificcalculator repository](https://github.com/uhansen/scientificcalculator).

---

## Deploying on Kubernetes with SpinKube

Running the calculator locally with `spin up` is convenient for development. The local Kubernetes walkthrough uses [kind](https://kind.sigs.k8s.io/), [SpinKube](https://www.spinkube.dev), and [KEDA](https://keda.sh) for HTTP-triggered autoscaling. The shared deploy wrapper also supports k3d.

### The stack

```
curl localhost:3000 (Host: thecalculatorspin.local)
  → Traefik (kind host port 3000 → 80)
    → KEDA HTTP interceptor proxy  ← buffers requests, triggers scale-up
      → thecalculatorspin pod (SpinApp, containerd-shim-spin runtime)
```

- **kind** uses a shim-enabled node image and installs Runtime Class Manager to configure the Spin runtime on the node.
- **spin-operator** watches `SpinApp` custom resources and creates Deployments that use the `wasmtime-spin-v2` RuntimeClass.
- **KEDA HTTP Add-on** routes requests through its interceptor and scales the Deployment based on concurrency (target 10, minimum 1 replica, maximum 5). The default scale-down period is 60 seconds; this setup does not scale to zero.
- **OCI registry** stores the Spin application artifact. The kind pack defaults to `localhost:5001`, configures containerd to reach that registry, and supports GHCR with `REGISTRY_MODE=ghcr`.

### Image and deployment

To bootstrap the stack, build the composed Spin app first, then run from the repository root:

```sh
bash deploy/thecalculatordepl-kind/deploy.sh
# Or: CLUSTER_PROVIDER=kind bash deploy/thecalculatordepl/deploy.sh
```

Verify the deployment through ingress:

```sh
curl -fsSG -H 'Host: thecalculatorspin.local' \
  --data-urlencode 'calculate=cmul(1,2,3,4)' http://localhost:3000/
# → -5+10i
```

For an existing kind deployment using a local registry, use the [app-only update script](deploy/thecalculatordepl-kind/update-app.sh) instead of reinstalling the stack:

```sh
npm ci --prefix components/euclidian-calculator  # first setup or lockfile changes
bash deploy/thecalculatordepl-kind/update-app.sh
```

The update defaults to context `kind-uha-cluster`, namespace `default`, and app `thecalculatorspin`. It rebuilds the calculator and Spin app, pushes an artifact-derived tag, then pins `spec.image` to the resolved OCI digest. The patch checks the SpinApp's UID and previous image to avoid overwriting a concurrent update. The script prints a guarded rollback command, waits for the rollout, and verifies complex arithmetic through ingress.

### Telemetry in the cluster

The calculator's operation logs are available without a collector:

```sh
kubectl --context kind-uha-cluster -n default logs deployment/thecalculatorspin --tail=50
```

To export telemetry, use a [dedicated `SpinAppExecutor`](README.md#update-an-existing-kind-application) with `wasmtime-spin-v2`, `installDefaultCACerts: true`, and `deploymentConfig.otel.exporter_otlp_endpoint` set to a trusted, pod-reachable OTLP/HTTP receiver. Point only this SpinApp's `spec.executor` at that executor. The Dash cluster test used a temporary receiver and executor, then restored `containerd-shim-spin`; the default deployment does not install an ongoing collector.

The deployment unit is still the Spin OCI artifact. SpinKube turns the `SpinApp` resource into a Kubernetes Deployment, and containerd runs the artifact via the Spin shim rather than launching a conventional Linux container image.

---

## Cloud Deployments

The cloud deployment packs use the same Spin OCI artifact and Kubernetes application model as the local setup. The repository includes several provider-specific deploy folders that follow this pattern:

1. Push `thecalculatorspin` to `ghcr.io`
2. Provision a Kubernetes cluster for the target cloud
3. Install ingress (Traefik or Envoy Gateway), SpinKube, and KEDA with the HTTP Add-on
4. Deploy the `SpinApp`, route ingress through the KEDA interceptor, and verify the HTTP API

Most of the common installation steps are shared through `deploy/lib/spinkube-common.sh`, while each provider-specific folder handles its own cluster provisioning and load balancer integration.

### Hetzner Cloud

Hetzner Cloud does not offer a managed Kubernetes service like EKS or AKS, so the deployment uses a self-managed `k3s` cluster running on Hetzner VMs. The script creates a private network, firewall, one control-plane node, and a configurable number of worker nodes, then installs `k3s` with the external cloud provider enabled.

After the cluster is online, the deploy flow installs the Hetzner Cloud Controller Manager so a Kubernetes `Service` of type `LoadBalancer` can provision a native Hetzner load balancer for Traefik. That keeps the application path consistent with the local setup:

```
internet
  → Hetzner Load Balancer
    → Traefik
      → KEDA HTTP interceptor proxy
        → thecalculatorspin
```

The entry point is:

```sh
bash deploy/thecalculatordepl-hetzner/deploy.sh
```

The teardown script deletes the VMs, firewall, and network again:

```sh
bash deploy/thecalculatordepl-hetzner/teardown.sh
```

### Hetzner Cloud kubeadm

There is now also a second Hetzner deployment path inspired directly by the
Hetzner community Kubernetes tutorial. Instead of `k3s`, it bootstraps raw
Ubuntu servers with containerd, kubeadm, kubelet, and kubectl, initializes the
control plane with `kubeadm init`, joins workers with `kubeadm join`, then
installs the Hetzner Cloud Controller Manager, flannel, and the Hetzner CSI
driver.

On top of that upstream-style cluster, the repository installs Envoy Gateway,
SpinKube, KEDA, and the calculator app:

```sh
bash deploy/thecalculatordepl-hetzner-kubeadm/deploy.sh
```

The public entrypoint is exposed through a Hetzner Load Balancer attached to
Envoy:

```sh
curl -H 'Host: thecalculatorspin.local' \
  "http://<hetzner-envoy-endpoint>/?calculate=add(2,3)"
```

And cleanup removes the created servers, firewall, and network:

```sh
bash deploy/thecalculatordepl-hetzner-kubeadm/teardown.sh
```

### AWS EKS

For AWS, the repository uses `eksctl` to provision an Amazon EKS cluster with a managed node group. Once kubeconfig is updated, the same SpinKube and KEDA stack is installed on top. Traefik is exposed through a Kubernetes `LoadBalancer` service, which lets EKS allocate the cloud-side load balancer and public address.

The deploy folder contains both the shell script and the `eksctl` cluster manifest:

```sh
bash deploy/thecalculatordepl-aws/deploy.sh
```

That script renders `eksctl-cluster.yaml`, creates the cluster if needed, installs the WASM runtime stack, and finally prints the load balancer hostname so the app can be called with:

```sh
curl -H 'Host: thecalculatorspin.local' \
  "http://<eks-load-balancer>/?calculate=add(2,3)"
```

Cleanup is equally direct:

```sh
bash deploy/thecalculatordepl-aws/teardown.sh
```

### Azure AKS

The Azure variant uses the `az` CLI to create a resource group and an AKS cluster, then refreshes kubeconfig and installs the same Traefik + SpinKube + KEDA stack. AKS already integrates with the Azure load balancer for `Service` resources of type `LoadBalancer`, so Traefik gets a cloud-managed public endpoint without any extra ingress controller glue.

The full deployment is:

```sh
bash deploy/thecalculatordepl-azure/deploy.sh
```

And verification follows the same request shape as the other clouds:

```sh
curl -H 'Host: thecalculatorspin.local' \
  "http://<aks-load-balancer>/?calculate=multiply(6,7)"
```

Teardown removes the entire resource group:

```sh
bash deploy/thecalculatordepl-azure/teardown.sh
```

### Telekom / T Cloud Public CCE

The Telekom/T-Systems cloud path targets OpenTelekomCloud Cloud Container
Engine (CCE). Unlike the shell-based AWS and Azure flows, this deployment uses
a bash wrapper with embedded Terraform: Terraform creates or reuses the CCE
cluster and retrieves kubeconfig, then the wrapper installs Envoy Gateway,
SpinKube, KEDA, and the calculator application on top.

Because the first version expects existing networking, the operator provides
the VPC, subnet, availability zone, and SSH key pair up front. Envoy is
exposed with OpenTelekomCloud ELB annotations, so `Service type=LoadBalancer`
creates or binds a cloud load balancer for the public endpoint.

The entry point is:

```sh
bash deploy/thecalculatordepl-telekom/deploy.sh
```

And verification follows the same request shape as the other cloud paths:

```sh
curl -H 'Host: thecalculatorspin.local' \
  "http://<telekom-envoy-endpoint>/?calculate=add(2,3)"
```

Teardown removes the Terraform-managed CCE resources but leaves externally
provided networking in place:

```sh
bash deploy/thecalculatordepl-telekom/teardown.sh
```

### Why this matters

The interesting part is not that Kubernetes can run an HTTP service — that is routine. The interesting part is that the deployment unit is still the exact same Spin OCI artifact containing the `.wasm` application. The cloud-specific logic is almost entirely about provisioning the cluster and integrating the load balancer; the SpinKube and KEDA layers are effectively portable across providers.

The calculator is written across multiple languages, composed into one WASM application, and packaged once. The deployment packs show how that artifact can use the same runtime model on a laptop, on Hetzner VMs with `k3s` or kubeadm, on Amazon EKS, on Azure AKS, or on Telekom CCE. These are supported deployment paths in the repository, not a claim that all the clusters are currently running.

---

## Load Testing and Scale Behaviour

The [`calculatorstresstest`](tests/calculatorstresstest/Program.cs) .NET console app sends concurrent HTTP requests for a configurable duration and prints throughput and latency. Its built-in workload covers the five non-complex providers, and it counts successful HTTP status codes, not correct calculation results. Use the composed calculator tests and ingress checks above to verify complex arithmetic.

### Running the stress test

For kind, make `thecalculatorspin.local` resolve to `127.0.0.1` on the test machine so Traefik sees the expected hostname. The client has no separate Host-header option. For a direct `spin up` instance, use its loopback URL instead.

```sh
dotnet run --project tests/calculatorstresstest -c Release -- \
  --url         http://thecalculatorspin.local:3000 \
  --concurrency 10 \
  --duration    60 \
  --ramp        5
```

The `--ramp` flag staggers worker startup over the first 5 seconds — this avoids a thundering-herd spike and gives KEDA time to begin scaling before the full load arrives. Output during the run looks like:

```
╔══════════════════════════════════════════════════════════╗
║          calculatorstresstest — HTTP load test           ║
╠══════════════════════════════════════════════════════════╣
║  URL          : http://thecalculatorspin.local:3000      ║
║  Concurrency  : 10                                       ║
║  Duration     : 60s (ramp 5s)                            ║
╚══════════════════════════════════════════════════════════╝

  [ 12s /  60s]    847 req/s  total:   9821  errors:     0  remaining:  48s
```

### Watching Kubernetes scale in parallel

While the stress test runs, the KEDA HTTP interceptor counts in-flight requests and KEDA scales the operator-managed Deployment. With `kubectl` already set to the intended context, the monitor shows load-test metrics alongside Kubernetes status:

```sh
URL=http://thecalculatorspin.local:3000 bash tests/calculatorstresstest/run-with-k8s-monitor.sh
```

Every 3 seconds the script prints the current Kubernetes state alongside the live stress-test metrics:

```
┌── k8s status @ 10:25:04 (poll #4) ──────────────────────┐
│  SpinApp replicas  : desired=3 ready=3                    │
│  Running pods      : 3                                    │
│    thecalculatorspin-7d8f-aaa  true  Running  0          │
│    thecalculatorspin-7d8f-bbb  true  Running  0          │
│    thecalculatorspin-7d8f-ccc  true  Running  0          │
│  KEDA HTTPScaled   : ready=True scaleTarget=thecalcul... │
└──────────────────────────────────────────────────────────┘
```

To watch pod lifecycle in a dedicated terminal:

```sh
# Watch pods scale up during load, then back down after idle
kubectl get pods -n default -l core.spinkube.dev/app=thecalculatorspin -w

# Watch the Deployment's replica count
kubectl get deployment thecalculatorspin -n default -w

# Watch KEDA scaler state
kubectl get httpscaledobject thecalculatorspin -n default -w
```

### Historical k3d result

This earlier five-component run measured end-to-end HTTP latency through Traefik and the KEDA interceptor on local k3d with two agent nodes. It does not isolate WASM execution time or cold-start latency.

```
╔══════════════════════════════════════════════════════════╗
║                     Test Summary                         ║
╠══════════════════════════════════════════════════════════╣
║  Duration     : 15.0s                                    ║
║  Concurrency  : 10                                       ║
║  Total req    : 14 689                                   ║
║  Success      : 14 689                                   ║
║  Errors       : 0                                        ║
║  Throughput   : 977.1 req/s                              ║
╠══════════════════════════════════════════════════════════╣
║  Latency avg  : 8.7 ms                                   ║
║  Latency p50  : 8.3 ms                                   ║
║  Latency p95  : 13.0 ms                                  ║
║  Latency p99  : 15.5 ms                                  ║
╚══════════════════════════════════════════════════════════╝
```

These numbers are not a benchmark of the current six-component build, the kind deployment, or the Dash-instrumented app.

---

## CI/CD Pipeline

The [GitHub Actions workflow](.github/workflows/ci-cd.yml) builds the component chain and publishes the Spin OCI artifact to `ghcr.io` on pushes to `master`, `topic/**`, and `feature/**`. On qualifying non-master branches, a separate job attempts to open or update a pull request to `master`.

### The workflow in one diagram

```
push to master, topic/**, or feature/**
        │
        ▼
┌─────────────────────────────────┐
│  Job: build-and-push            │
│  ─────────────────────────────  │
│  1. Install tools               │
│     Rust 1.98.1 · wasm32-wasip2 │
│     .NET 10    · Node 22        │
│     Python 3.12· componentize   │
│     wac-cli    · Spin 4.3.1     │
│     wasm-tools · Wasmtime      │
│  2. Build all sub-components    │
│     cargo build (Rust)          │
│     npm run build (TypeScript)  │
│     dotnet build (C#)           │
│     componentize-py (Python)    │
│     build.sh (complex + checks) │
│  3. Compose the-calculator.wasm │
│     Test composed calculator   │
│  4. spin build → composed .wasm │
│  5. spin registry push          │
│     :topic-my-feature-abc1234   │
│     :latest                     │
└────────────────┬────────────────┘
                 │  non-master only
                 ▼
┌─────────────────────────────────┐
│  Job: open-pr                   │
│  ─────────────────────────────  │
│  1. Create or update PR         │
│  2. Request Copilot review      │
│  3. Enable auto-merge           │
└─────────────────────────────────┘
```

### Publishing is separate from rollout

Each successful run publishes a branch-and-short-commit tag (such as `topic-my-feature-abc1234`) and also updates `latest`. Because non-master builds also move `latest`, it is not a reviewed-release pointer. The PR body records the build tag and commit; the workflow does not write back the deployment manifest or roll out to Kubernetes. The local kind update instead resolves the image to a digest and explicitly patches the live SpinApp.

### Copilot code review and auto-merge

The PR job attempts to request Copilot review and enable auto-merge. Whether those actions succeed depends on repository settings, permissions, and required checks. Known token permission errors when opening or updating a PR are handled as a skip, not as a failure of the preceding image build.

### Caching for fast builds

The workflow caches dependencies and tools to minimise per-run build time:

| Cache | Key |
|-------|-----|
| Cargo registry + target | Cargo.lock hash |
| npm download cache | package-lock.json hash |
| NuGet packages | *.csproj hash |
| pip (componentize-py) | componentize-py version |
| wac, Wasm tools, Wasmtime, Spin | tool versions |

## Using `the-calculator` as a Plugin

The CLI and Spin approaches both embed `the-calculator` at *build time* via `wac plug` — the composed binary is sealed before it runs. A different pattern treats the WASM component as a *runtime plugin*: the host application loads whatever path the user supplies at startup, wires up WASI, and calls into the component through a stable WIT interface. The component can be swapped without recompiling the host.

This is the classic plugin architecture — think scripting language extensions or VSCode language servers — but realised entirely through the WASM Component Model. The host and plugin share nothing except a versioned WIT contract.

### The Rust host — `calculatorrustapp`

`calculatorrustapp` is a native Rust binary that embeds `wasmtime` as a library. It accepts `--plugin <path>` and runs a similar REPL to `thecalculatorcli`, but loads the component from disk at runtime. Its startup banner lists only the original real-valued commands; the loaded component handles dispatch.

```rust
wasmtime::component::bindgen!({
    path: "wit",
    world: "the-calculator",
});

fn main() -> Result<()> {
    let cli = Cli::parse();         // --plugin path/to/the-calculator.wasm

    let mut config = Config::new();
    config.wasm_component_model(true);
    let engine = Engine::new(&config)?;

    let component = Component::from_file(&engine, &cli.plugin)?;  // runtime load

    let mut linker: Linker<HostState> = Linker::new(&engine);
    wasmtime_wasi::p2::add_to_linker_sync(&mut linker)?;          // full WASI P2

    let wasi = WasiCtxBuilder::new().inherit_stderr().build();
    let state = HostState {
        wasi,
        table: wasmtime::component::ResourceTable::new(),
    };
    let mut store = Store::new(&engine, state);
    let calc = TheCalculator::instantiate(&mut store, &component, &linker)?;
    let calculator = calc.buildbyhansen_the_calculator_calculator();

    loop {
        // ... read line, call calculator.call_calculate(&mut store, input)
    }
}
```

`bindgen!` generates a typed Rust wrapper from the WIT file at *compile time*, so every call to `call_calculate` is type-checked against the interface — even though the concrete WASM binary is not known until runtime.

#### Build

```sh
cd applications/calculatorrustapp
cargo build --release        # native binary, not WASM
```

#### Run

```sh
./target/release/calculatorrustapp \
  --plugin ../../components/the-calculator/the-calculator.wasm
```

```
Scientific Calculator — wasmtime plugin host
Plugin: ../../components/the-calculator/the-calculator.wasm
Type 'q' to quit.
Supported syntax: func(arg1, arg2, ...)
Functions:  add  subtract  multiply  divide  sin  cos  tan  arctan  mod  div  e  ln  sum  avg

calculate: add(3,4)
7
calculate: sum(1,2,3,4,5)
15
calculate: divide(22,7)
3.142857142857143
calculate: q
```

Because the host implements the full `WasiView` trait — providing `WasiCtx` and `ResourceTable` — it supports every component in the polyglot composition, including the .NET logarithmic calculator and the componentize-py statistics calculator.

### The Python host — `calculatorpythonapp`

The same plugin pattern works in Python using the `wasmtime` pip package. The Python host exposes an identical `--plugin` / REPL interface.

```python
config = Config()
config.wasm_component_model = True
engine = Engine(config)

comp = component.Component.from_file(engine, args.plugin)   # runtime load
linker = component.Linker(engine)
linker.add_wasip2()
store = Store(engine, WasiConfig())
instance = linker.instantiate(store, comp)

iface_idx = comp.get_export_index("buildbyhansen:the-calculator/calculator@0.1.0")
calc_idx  = instance.get_export_index(store, "calculate", iface_idx)
calculate = instance.get_func(store, calc_idx)

result = calculate(store, expr)
calculate.post_return(store)   # required for string-returning functions
```

#### Run

```sh
cd applications/calculatorpythonapp
pip install -r requirements.txt
python main.py --plugin ../../components/the-calculator/the-calculator.wasm
```

#### Polyglot limitation in the Python host

The Python wasmtime package is a thin C-extension wrapper around the same `libwasmtime` used by the Rust host, but it does not fully implement the WASI CLI host callbacks (`wasi:cli/stdout` etc.) for background threads. The .NET logarithmic component and the componentize-py statistics component both spawn worker threads that call back into the store via those interfaces — and the C API panics because the Python-side store context is not thread-safe in the same way.

The Python host isolates each calculation in a child subprocess. If the worker fails and stderr contains a recognized panic or abort message, the parent returns a descriptive error instead of crashing:

```
calculate: ln(2.71828)
Error: 'ln' uses a polyglot component (.NET or Python runtime) that requires
WASI CLI stdio from a background thread — not supported by the Python
wasmtime C API. Use calculatorrustapp for full support.
```

Functions backed by pure Rust or JavaScript components (`add`, `subtract`, `multiply`, `divide`, `sin`, `cos`, `tan`, `arctan`, `mod`, `div`) work correctly in both hosts.

### Plugin vs. composition — when to use each

| | Composed (wac plug) | Plugin (wasmtime host) |
|---|---|---|
| Component loaded | Build time | Runtime — swappable |
| Distribution | Single WASM binary | Host binary + separate `.wasm` |
| Language of host | WASM component | Any language with wasmtime binding |
| WASI support | Provided by outer runtime (wasmtime run, Spin) | Host must supply its plugin's WASI imports |
| Use case | Serverless, edge, portable CLI | Desktop apps, IDEs, extensible tools |

Both approaches use the same `the-calculator.wasm` and the same WIT interface. The Component Model's value is that neither the components nor their polyglot origins change — only how they are packaged and delivered.

---

## Deploy to AWS and Azure

The repository now contains **two deployment styles** for both AWS and Azure.
The first is a direct shell-driven path that provisions the cluster with the
cloud CLI (`eksctl` on AWS, `az aks` on Azure) and then installs the SpinKube
stack. The second is a **Terraform-based path** that manages the cluster
infrastructure, installs Envoy Gateway, SpinKube, KEDA, and the calculator
application as one declarative system.

What was done in practice:

- added an **AWS EKS Terraform stack** under
  `deploy/thecalculatordepl-aws/terraform/`
- added an **Azure AKS Terraform stack** under
  `deploy/thecalculatordepl-azure/terraform/`
- added wrapper scripts that bootstrap remote Terraform state, write local
  ignored `terraform.auto.tfvars`, run `terraform init/plan/apply`, refresh
  kubeconfig, and verify the public endpoint
- kept the original shell-based deploy paths in place for users who want a
  simpler imperative workflow

### Deploy on AWS

For AWS there are now two supported paths.

The original shell-based deployment:

```sh
bash deploy/thecalculatordepl-aws/deploy.sh
```

This path uses `eksctl` to create or reuse an EKS cluster, installs Traefik,
SpinKube, KEDA, and deploys the `thecalculatorspin` Spin application.

The Terraform-based deployment:

```sh
export GHCR_TOKEN=...
bash deploy/thecalculatordepl-aws/terraform/deploy.sh
```

That wrapper bootstraps the S3 backend if needed, applies the EKS
infrastructure, installs AWS Load Balancer Controller, Envoy Gateway,
SpinKube, KEDA, and the app, then runs the verification request.

Typical verification:

```sh
curl -H 'Host: thecalculatorspin.example.internal' \
  "http://<eks-envoy-endpoint>/?calculate=add(2,3)"
```

### Deploy on Azure

Azure also has both an imperative and a Terraform-managed path.

The original shell-based deployment:

```sh
bash deploy/thecalculatordepl-azure/deploy.sh
```

This creates or reuses a resource group and AKS cluster with the Azure CLI,
then installs Traefik, SpinKube, KEDA, and the calculator application.

The Terraform-based deployment:

```sh
export GHCR_TOKEN=...
bash deploy/thecalculatordepl-azure/terraform/deploy.sh
```

This wrapper bootstraps the Azure Storage backend if needed, applies the AKS
infrastructure, installs Envoy Gateway, SpinKube, KEDA, and the app, then
refreshes kubeconfig and verifies the HTTP endpoint.

Typical verification:

```sh
curl -H 'Host: thecalculatorspin.example.internal' \
  "http://<aks-envoy-endpoint>/?calculate=multiply(6,7)"
```

### Why the cloud work matters

The important result is not just that the calculator runs in Kubernetes. It is
that the **same composed WASM application** can move unchanged between local
development, imperative cloud deployments, and fully declarative Terraform
stacks. The provider-specific logic is mostly cluster provisioning and
load-balancer integration; the actual WebAssembly deployment model stays the
same.

That is a strong demonstration of the Component Model story: one polyglot WASM
application, packaged once, deployed repeatedly across AWS and Azure with the
same SpinKube runtime architecture.
