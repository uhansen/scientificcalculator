# Solutions and troubleshooting

[Workbook](README.md) · [Hands-on labs](labs.md)

## Lab 1: Core Wasm

The export takes two core `i32` values and returns one. `local.get` loads each parameter, and `i32.add` produces the result. `7 + 5` gives `12`. The module uses neither imports nor linear memory; the host still has to instantiate it and call the export. Core Wasm support does not imply support for WASI or the component model, so a browser's core engine is not automatically a host for this calculator CLI.

**If invocation fails:** Use the core-module form `wasmtime run --invoke add artifact.wasm 2 3`. Don't use the quoted WAVE call syntax from Lab 3 for the core module.

## Lab 2: WASI

`wasi:cli/run` is the command's **export**: the host calls it. Streams are host-provided **imports**, which you can see in the component's WIT. Changing the piped line changes the input supplied by the host, not the artifact. Reading a file by path would additionally need compatible filesystem imports and access to that path as configured by the host; stdio alone is not filesystem access.

**If the target is missing:** Check `rustup target list --installed` and install `wasm32-wasip2` for the active Rust toolchain. If `component wit` reports a core module, check that you compiled for `wasm32-wasip2`, not a native target or `wasm32-wasip1`. Compare interface versions if a runtime cannot instantiate the command.

## Lab 3: WIT and the Canonical ABI

The arithmetic interface's `divide` returns the error case of `result<f64, string>`; the Wasm call completed normally. A trap would mean the call did not return its WIT value. In the legacy example, the two fields exceed the single flat result allowed for this canonical lift, so the core function writes a 16-byte record to memory and returns its address. `canon lift` uses that address and the core memory to recover `{re: 4, im: 6}`. Both standalone variants export `complex@0.1.0`; the scientific provider imports that version for addition and exports `complex@0.2.0`.

**If the WAT won't assemble:** Check that the legacy WIT file and **core** WAT go to `component embed`; the full **component** WAT goes directly to `parse`. Invoke `add` with named record fields and keep the WAVE expression in single quotes so the shell passes it as one argument.

## Lab 4: Polyglot composition

`div` is TypeScript, `sum` is Python, and the three complex expressions go through the scientific provider. `cadd` then calls the legacy WAT export; `cmul` and `cdiv` stay in Rust. `avg()` does not reach the Python provider because the dispatcher requires at least one operand. The uncomposed shell imports the six provider interfaces; the composed artifact retains `buildbyhansen:the-calculator/calculator@0.1.0` and unresolved host-facing WASI imports, but no external calculator-provider imports. Composition resolves contracts, not host capabilities.

The bare shell fails to instantiate because Wasmtime does not provide the calculator interfaces it imports. That failure happens before `calculate` can run; it is not a bad expression or a math error.

**If composition fails:** Inspect the consumer and providers with `wasm-tools component wit`. Check the interface name, version, and signatures; a standalone `complex@0.1.0` addition artifact is not a substitute for scientific `complex@0.2.0`. If a build tool is missing, fix that provider's setup first: `npm ci` installs the local TypeScript tools, `dotnet --list-sdks` checks for .NET 10, and `uvx` or the pinned `componentize-py` provides the Python builder. Rebuild instead of pointing at stale artifacts.

## Lab 5: CLI

The CLI reads stdin and prints text. The calculator shell still parses the expression and chooses the provider. The REPL's authored WIT has a calculator import; the built command exports `wasi:cli/run`. Its composed version contains the calculator and therefore does not need its separate file to execute.

**If the linked CLI is missing:** Check that Lab 4 produced `components/the-calculator/the-calculator.wasm`, run the compile and `wac` commands from `applications/thecalculatorcli`, then run the `-composed.wasm` file rather than the intermediate in `target/`.

## Lab 6: Spin

| Request | Status | Body | Log outcome |
| --- | --- | --- | --- |
| GET with `cmul(1,2,3,4)` | 200 | `-5+10i` | `ok` |
| GET with `cdiv(1,2,0,0)` | 200 | `Error: division by zero` | `calculation_error` |
| GET without a calculation | 200 | Usage help | `missing_expression` |
| POST | 405 | `Only GET is supported` | `method_not_allowed` |

Detect a calculation failure from the response body or `outcome=calculation_error`, not status alone. The custom log uses an allowlisted operation label, not the raw expression or its operands. The HTTP trace is a separate signal and can include the query string. Spin provides the listener and host environment; the typed calculator import is wired into the component, not sent to a different HTTP service.

**If Spin won't start:** Check the listen port and verify the composed artifact at the `source` path in `spin.toml`. Run `spin build` after changing the embedded calculator. If the request returns only usage, check the `calculate` parameter spelling and use `--data-urlencode` so the expression reaches the handler intact. A missing Dash UI is not a calculator failure; verify the app with curl first.

## Lab 7: SpinKube

The Ingress matches `thecalculatorspin.local` and references an `ExternalName` Service to the KEDA interceptor. The `HTTPScaledObject` names the real app Service and targets the operator-managed Deployment. The Spin shim selected by `wasmtime-spin-v2` executes the Spin pod. The configured concurrency target is 10 and the replica range is 1–5. Reading these settings does not measure throughput or prove the workload scaled.

The operator reconciles the Deployment from the `SpinApp` resource, so update the `SpinApp` rather than hand-editing the Deployment. The artifact hash labels the build tag; the registry's OCI manifest digest identifies the packaged app, not just the Wasm bytes. The updater pins that digest, waits for reconciliation, and checks known responses. That rollout changes the pinned image reference but not the ingress contract or the underlying cluster setup.

| Symptom | Inspect first |
| --- | --- |
| Refused reuse or port collision | Check the printed lab names, `kind get clusters`, `docker ps -a`, and the port error. Don't delete pre-existing resources. If a deploy partly ran, use the lab's opt-in cleanup and retry with a new lab directory. |
| Push failure | Check `docker ps -a` and `curl -fsS "http://127.0.0.1:$lab_registry_port/v2/"`. If `kind` never starts, the registry can still exist because push precedes cluster creation. |
| Pod pending or failing to pull | Run `lab_kube -n default get events --sort-by=.metadata.creationTimestamp` and `lab_kube -n default describe pod <lab-pod-name>` with the actual pod name. Check the image reference, registry connectivity from kind and RuntimeClass readiness. |
| Ingress 404 or unavailable | Check the request's Host header, loopback port, Ingress backend, app Endpoints, and KEDA interceptor. Use `lab_kube -n default get ingress,service,endpoints` to locate the first missing link. |
| Updater rejects the image or prior rollout | Compare the SpinApp and Deployment image references, verify you're reading the isolated context, and run `lab_calc 'add(2,3)'` before retrying. The script requires an existing `localhost:<port>` registry image and a healthy, reconciled workload. |
| Rollback patch rejected | The saved patch checks the app UID and image. Inspect the live state rather than removing those guards or forcing the patch. |

## Capstone

| Boundary | Successful multiply | Divide by zero |
| --- | --- | --- |
| Scientific provider | Two records in; `{re: -5, im: 10}` out | Typed `err(division-by-zero)` |
| Calculator dispatcher | Input expression parsed into records; `-5+10i` returned as a string | `Error: division by zero` returned as a string |
| CLI | Stdin to stdout, with Wasmtime as host; same answer | Same calculator error printed to stdout |
| Local Spin | HTTP request to a Spin listener; internal calculator call stays in-process | HTTP 200, error body, `calculation_error` log |
| SpinKube | HTTP request through Traefik and KEDA to the Spin workload; same body | Same status, error body, and operation outcome, even after the update |

A version mismatch is a dependency problem: compare WIT. A busy port is a listener startup problem: check Spin's startup output. A wrong hostname is a routing problem: read the Ingress host rule and retest. None is equivalent to a well-formed request whose calculation returns a typed domain error.
