# WebAssembly to SpinKube: a hands-on course

**Start here.** This workbook is for developers new to Wasm who are comfortable with a shell, source control, and simple HTTP requests. No Kubernetes or complex-math background is required. Read each module, do its exercise in the [lab guide](labs.md), then compare your results with the [solutions and troubleshooting](solutions.md).

You will follow one scientific calculator from a core Wasm function to a Kubernetes workload. By the end, you should be able to read a WIT contract, tell which dependencies composition resolves and which the host still supplies, and explain what changes when the same calculation moves from a terminal to Spin and then to SpinKube.

The [blog post](../blogpost.md) provides the narrative behind the code. The existing [PowerPoint](../presentations/scientificcalculator.pptx) and [slide PDF](../presentations/scientificcalculator.pdf) provide diagrams and source excerpts; the ranges below refer to slide numbers, which match the PDF pages. The [project README](../README.md) is the reference for operations and the full expression catalog.

## 1. Core Wasm: code that needs a host

Wasm is an instruction format, not a runtime or an operating system. A *core module* can define functions, declare imports, export functions, and use linear memory, a byte array with bounds enforced by the runtime. WAT is the text notation for Wasm; `.wasm` is the binary representation. Wasmtime is one host that can validate, instantiate, and run a binary. A guest cannot use the operating system directly; the host determines which imports are available and what they expose. Portability doesn't guarantee that two hosts offer the same imports.

**Lab 1:** Write a numeric core export in WAT, assemble it, and invoke it with Wasmtime. Identify what the module asks the host to provide. Read [What is WebAssembly?](../blogpost.md#what-is-webassembly) and see slides **1–5**.

**Check:** Does a browser that supports core Wasm necessarily run the calculator's WASI CLI artifact?

## 2. WASI: standard contracts with the host

WASI defines interfaces through which a guest can interact with a host, including streams, clocks, and filesystem APIs. A declared import is a requirement, not permission to use every host resource. The host decides what to expose. Preview 1 commonly uses a core-module import namespace; Preview 2 defines component-model interfaces. For example, a Preview 2 command can export `wasi:cli/run`; the runtime provides its input and output streams. `wasm32-wasip2` is a Rust compilation target. Later you'll see that the Spin SDK supplies a newer HTTP interface independently of that target.

**Lab 2:** Build a small command that reads stdin, inspect its Wasm interface, then pipe input through Wasmtime. Compare its imports with Lab 1's module. Read [What is WASI CLI?](../blogpost.md#what-is-wasi-cli) and see slides **6–7**.

**Check:** Is `wasi:cli/run` something the host supplies or something the command implements?

## 3. WIT and the component model: types across languages

A core function can take an `f64`, but a string or a record does not fit into a core numeric signature on its own. The component model describes richer values at the boundary; WIT (*WebAssembly Interface Types*) specifies those values and functions. A *package* names and versions the contract, an *interface* groups types and operations, and a *world* declares what a component imports and exports. The arithmetic world's `divide` returns `result<f64, string>`; the Rust implementation uses `Result`. The contract describes the error without prescribing the implementation language.

The Canonical ABI specifies how typed values **lower** to core arguments or memory and **lift** back to component values. The legacy complex addition example takes two records, lowers them to four `f64` parameters, then returns a pointer to two `f64` results at offsets 0 and 8. The lift uses that memory to reconstruct one `{re, im}` record. The scientific Rust component imports this legacy `complex@0.1.0` addition and exports its own `complex@0.2.0` interface.

**Lab 3:** Inspect and invoke the [arithmetic WIT contract](../components/arithmetic-calculator/wit/world.wit) implemented in [Rust](../components/arithmetic-calculator/src/lib.rs), then compare the [core WAT](../components/complex-calculator/complex.core.wat), [direct component WAT](../components/complex-calculator/complex.component.wat), and the [scientific WIT](../components/complex-calculator/wit/world.wit). See [the blog's WAT walkthrough](../blogpost.md#writing-a-component-directly-in-wat) and slides **8–11, 15, 20–21**.

**Check:** Why doesn't the complex addition core function simply return two flat `f64` values at this boundary?

## 4. Polyglot composition: six providers, one public API

| Provider | Implementation | Boundary to inspect |
| --- | --- | --- |
| Arithmetic | [Rust](../components/arithmetic-calculator/src/lib.rs) | A typed division error |
| Trigonometric | [Rust](../components/trigonometric-calculator/src/lib.rs) | Real angles in degrees |
| Euclidian | [TypeScript](../components/euclidian-calculator/euclidian-calculator.ts) | `mod` is remainder; `div` is ordinary floating-point division |
| Logaritmic | [C#/.NET](../components/logaritmic-calculator/Component.cs) | Math functions implemented with the .NET library |
| Statistics | [Python](../components/statistics-calculator/app.py) | `list<f64>` crosses the interface |
| Complex | [Rust and WAT](../components/complex-calculator/) | Records, scientific functions, complex angles in radians |

The [calculator shell](../components/the-calculator/src/lib.rs) parses text, dispatches to a provider, and formats the answer. Its [world](../components/the-calculator/wit/world.wit) imports six interfaces and exports one: `calculate(string) -> string`. [`wac plug`](../components/the-calculator/build.sh) connects matching providers at build time. It does not make HTTP calls or supply the remaining WASI host imports. This is also a packaging choice: a polyglot build can carry language runtimes inside the artifact, so don't infer memory use or cold-start performance from the Wasm format alone.

**Lab 4:** Build all six providers, compare the shell before and after composition, and check math and errors. Read [Composition](../blogpost.md#composition) and see slides **12–14, 16–19, 22–25**.

**Check:** What remains external after the six calculator imports are satisfied? Why is `avg()` rejected by the shell even though the provider defines behavior for an empty list?

## 5. WASI CLI: a terminal wrapper

The [CLI](../applications/thecalculatorcli/src/main.rs) reads one expression at a time, calls its [WIT import](../applications/thecalculatorcli/wit/world.wit), and prints the result. It is another consumer of the same calculator component, not another implementation of multiplication. `wac plug` embeds the calculator in the CLI artifact, while Wasmtime supplies what the command needs from the host.

**Lab 5:** Build and compose the REPL, inspect its command export, and compare the result of a calculation with the direct Wasmtime invocation from Lab 4. Read [An Interactive CLI](../blogpost.md#an-interactive-cli-with-thecalculatorcli) and see slides **26–27**.

**Check:** Which artifact reads stdin, and which artifact owns parsing and dispatch?

## 6. Spin: an HTTP wrapper and signals for debugging

Spin provides the HTTP listener and the execution environment. The [manifest](../applications/thecalculatorspin/spin.toml) binds the route to the composed artifact, and the [SDK 8 async handler](../applications/thecalculatorspin/src/lib.rs) reads `calculate` from the query string. Spin uses the SDK-generated `wasi:http/handler` export; the call into the calculator is still synchronous and in-process. The app returns HTTP 405 for unsupported methods, but a calculation error arrives as `Error: ...` with HTTP 200.

The app writes a `calculator.request` line with status, allowlisted function name, outcome, and duration in microseconds. That line does not contain raw expressions or operands. Spin's HTTP traces can still include query strings. Dash is an optional local viewer for Spin's HTTP traces and metrics and app logs; the plugin's UI and OTLP receiver may listen on all interfaces.

**Lab 6:** Build and serve Spin on loopback, classify four requests using status, body, and logs, and optionally explore Dash. Read [Deploying as a Spin HTTP Application](../blogpost.md#deploying-as-a-spin-http-application) and see slides **28–30**.

**Check:** How would you detect a calculation failure if all you saw was a 200 status?

## 7. SpinKube: orchestrating the same Spin app

The Spin OCI artifact packages the Spin app for registry distribution. The `SpinApp` custom resource references that artifact. The Spin operator reconciles the resource into a Deployment, and the selected executor and RuntimeClass tell Kubernetes how to run the workload through the Spin shim. That is distinct from a regular Linux container image launching a compiled calculator executable.

In the [kind deployment pack](../deploy/thecalculatordepl-kind/), traffic goes from the client to Traefik by host rule, then to KEDA's HTTP interceptor, through the app Service, and on to a Spin pod. The [HTTPScaledObject](../deploy/thecalculatordepl-kind/httpscaledobject.yaml) targets concurrency 10 and allows one to five replicas. The interceptor sits on the request path; the autoscaling control loop is separate. This example does not scale to zero.

**Lab 7:** Bootstrap your own kind cluster and registry, trace the ingress path, verify arithmetic and logs, then run the [app-only updater](../deploy/thecalculatordepl-kind/update-app.sh). Observe its tag-to-digest transition and optionally exercise the printed rollback on this lab cluster. Read [Deploying on Kubernetes with SpinKube](../blogpost.md#deploying-on-kubernetes-with-spinkube) and see slides **31–34**.

**Check:** Why change `SpinApp.spec.image` rather than the managed Deployment? What's the difference between the artifact hash in a tag and the OCI manifest digest?

## 8. Capstone: follow one expression end to end

Make a short evidence table for `cmul(1,2,3,4)` and `cdiv(1,2,0,0)`. Record what enters and leaves each boundary: typed complex provider, calculator dispatcher, CLI, local Spin, and cluster ingress. For each row identify the enclosing runtime, whether the call crosses a network, and which layer defines its error semantics. Compare the results before and after the cluster update and explain what remained the same. See slides **23 and 35**; use the [capstone prompts](labs.md#capstone) and [worked solution](solutions.md#capstone).

You are done when you can tell a missing interface from a math error, an HTTP routing error from an image rollout problem, and show evidence for each distinction.
