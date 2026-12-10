"""Run with Python 3.10+ and presentations/requirements.txt installed."""

from pathlib import Path
from textwrap import dedent

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WIDTH, HEIGHT = 13.333333, 7.5
BG, PANEL, TILE = "101B2E", "172740", "20344F"
WHITE, MUTED, TEAL, BORDER = "F4F8FF", "B8CBE2", "65E9CE", "344D6C"

WASM = "01 / WHY WASM"
WASI = "02 / WASI"
MODEL = "03 / COMPONENT MODEL"
COMP = "04 / CALCULATOR COMPONENTS"
CLI = "05 / WASI CLI"
SPIN = "06 / SPIN HTTP"
KUBE = "07 / SPINKUBE"

ARITH = "components/arithmetic-calculator"
TRIG = "components/trigonometric-calculator"
MOD = "components/euclidian-calculator"
LOG = "components/logaritmic-calculator"
STATS = "components/statistics-calculator"
COMPLEX = "components/complex-calculator"
SHELL = "components/the-calculator"
REPL = "applications/thecalculatorcli"
HTTP = "applications/thecalculatorspin"
KIND = "deploy/thecalculatordepl-kind"


def source(path, first, last):
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    if not 1 <= first <= last <= len(lines):
        raise ValueError(f"Invalid source range: {path}:{first}-{last}")
    return dedent("\n".join(lines[first - 1:last])), f"{path}:{first}-{last}"


def excerpt(path, first, last, label):
    code, citation = source(path, first, last)
    return ("CODE / " + label, "code", code, citation)


def command(label, code):
    return ("DEMO / " + label, "code", dedent(code).strip(), None)


def diagram(label, *steps):
    return (label, "flow", steps, None)


def matrix(label, *rows):
    return (label, "matrix", rows, None)


# One idea per panel; the notes supply the explanation and source trail.
SLIDES = [
    (WASM, "Why WebAssembly?", "A scientific calculator that goes from the terminal to Kubernetes.",
     (("The experiment", "Compose six calculators written in different languages."),
      ("The payoff", "Reuse the same calculation logic without putting an HTTP service behind each function.")),
     diagram("THE JOURNEY", ("01  COMPONENTS", "Six implementations share typed contracts"),
             ("02  APPLICATIONS", "One calculator powers a CLI and an HTTP service"),
             ("03  OPERATIONS", "The Spin app runs locally and on Kubernetes")),
     "Open with cmul(1,2,3,4). The arithmetic takes one line to explain; the interesting part is keeping the same answer across delivery environments. This is a worked architecture example, not a performance comparison.",
     ("README.md:1-31", "blogpost.md:3-5")),
    (WASM, "Reuse breaks at language boundaries", "A function that works in one codebase is not automatically reusable in another.",
     (("Rewrite it?", "Duplicate implementation and tests, then keep both versions in sync."),
      ("Put it behind an API?", "Keep one implementation but add a network and an operational dependency.")),
     diagram("A THIRD OPTION", ("AGREE ON A CONTRACT", "Specify the data and functions that cross the boundary"),
             ("PACKAGE THE IMPLEMENTATION", "Ship a Wasm component instead of a language-specific library"),
             ("COMPOSE WHERE NEEDED", "Bundle the dependency into each application")),
     "The choices are not mutually exclusive. An HTTP boundary is useful for independent deployment and ownership; a component boundary addresses local reuse across different guest languages. Here we use both: components inside the app, HTTP outside it.",
     ("blogpost.md:186-192", "blogpost.md:249-261", "README.md:33-52")),
    (WASM, "What actually runs?", "WebAssembly is a portable instruction format, not a runtime or an operating system.",
     (("The guest", "Code compiles to a binary with functions and, typically, isolated linear memory."),
      ("The host", "A runtime validates and executes the code, supplying any external capabilities the guest needs.")),
     diagram("FROM SOURCE TO EXECUTION", ("SOURCE", "Rust, C#, TypeScript, Python or hand-written WAT"),
             ("WASM ARTIFACT", "An instruction format independent of the host CPU"),
             ("COMPATIBLE HOST", "Browser engine, Wasmtime or a Wasm application runtime")),
     "Wasm originated in browsers; outside the browser the host is still needed. WAT is the text representation of Wasm, not another general-purpose guest language. A portable instruction format does not guarantee that arbitrary imports are available.",
     ("blogpost.md:19-25", "https://webassembly.org/")),
    (WASM, "Why choose Wasm here?", "The strongest argument is independently built logic that can travel with its consumers.",
     (("Keep language choice", "Use the toolchain that fits each part rather than rewriting for the host language."),
      ("Make access explicit", "Choose which capabilities the host exposes instead of assuming native OS access.")),
     matrix("WHAT WE CAN SEPARATE", ("Logic", "Language and implementation"),
            ("Contract", "Functions and data exchanged"),
            ("Execution", "Host and granted capabilities")),
     "This project demonstrates that the same versioned calculator component can be embedded by both applications. Sandboxing helps limit what a guest can reach, but security also depends on runtime correctness and host policy. Treat cold-start and memory savings as hypotheses to measure in your workload.",
     ("blogpost.md:29-52", "blogpost.md:249-261")),
    (WASM, "The cost of portability", "A common binary format does not make all runtimes, dependencies, or tooling interchangeable.",
     (("Compatibility is a requirement", "Check that the chosen host implements the interfaces and versions the artifact needs."),
      ("Size depends on the build", "Managed-language components can ship parts of the language runtime alongside the code.")),
     matrix("REPOSITORY SIZE EXAMPLES", ("Rust trig", "27 KB in the README build"),
            ("TypeScript / Python", "About 12 MB / 18 MB"),
            ("Composed calculator", "About 32 MB in the README build")),
     "These are illustrative file sizes documented in the README, not runtime memory, compressed OCI size, or startup benchmarks. Toolchain or dependency changes can move them. Debugging multiple guest runtimes also raises the cost of diagnosing failures.",
     ("blogpost.md:53-68", "README.md:1059-1072")),
    (WASI, "WASI gives guests a way to ask", "The WebAssembly System Interface specifies how a guest interacts with its host.",
     (("A request, not permission", "A guest can import an interface. The host decides what it implements and which resources it makes available."),
      ("In this project", "Wasmtime supplies command-line streams; Spin supplies the HTTP application environment.")),
     diagram("THE HOST BOUNDARY", ("GUEST CODE", "Read input, write output or handle a request"),
             ("WASI INTERFACE", "A standardized contract for the interaction"),
             ("HOST IMPLEMENTATION", "Provides actual streams, clocks or HTTP integration")),
     "Use a CLI stdin example: the command reads the stream the host supplies, not a file descriptor from an unrestricted host OS. WASI is not a single permission grant, nor is it the component model itself. Spin's manifest separately restricts guest outbound HTTP hosts.",
     ("blogpost.md:58-59", "blogpost.md:286-290", f"{HTTP}/spin.toml:11-17", "https://wasi.dev/")),
    (WASI, "Names that sound alike", "Distinguish a WASI generation, a compiler target, and the interfaces on a binary.",
     (("Preview 1 and Preview 2", "Preview 1 commonly uses core-module imports. Preview 2 defines component-model interfaces."),
      ("This project mixes layers", "Rust targets wasm32-wasip2. Spin SDK 8 supplies the app's WASI HTTP 0.3.2 handler bindings.")),
     matrix("HOW TO READ THE LABELS", ("wasm32-wasip2", "Rust compilation target"),
            ("wasi:cli/run", "WASI command entry point"),
            ("wasi:http/handler", "HTTP entry point for Spin")),
     "Do not infer every interface version from the compiler target. This Spin build uses the SDK's newer HTTP binding while continuing to compose with the existing Preview 2 calculator build chain. Inspect actual imports and exports with wasm-tools component wit.",
     ("README.md:168-174", "README.md:421-445", "blogpost.md:286-290", "https://wasi.dev/")),
    (MODEL, "Numbers are easy; strings are not", "A core Wasm function can take an f64, but where does a string live?",
     (("Core function boundary", "Core Wasm has low-level values. Strings and records are not native core function signatures."),
      ("The hidden questions", "Which memory holds a string? How is it encoded? Who owns or frees that memory?")),
     matrix("FROM LOW-LEVEL TO EXPRESSIVE", ("Core value", "i32 address or f64 number"),
            ("Intent", "String, list, record or error"),
            ("Required agreement", "Layout, encoding and ownership")),
     "Core Wasm also has reference and vector types; the contrast is specifically about application-level data such as strings or records. Without agreed conventions, two libraries can both compile to Wasm and still be unable to exchange high-level values safely.",
     ("blogpost.md:72-81", "https://component-model.bytecodealliance.org/")),
    (MODEL, "Components make the contract explicit", "The component model defines typed imports and exports on top of core Wasm.",
     (("WIT describes the boundary", "Name the package, types, functions and dependencies."),
      ("The binary carries the interface", "A compatible tool can inspect the component and connect matching imports and exports.")),
     diagram("WHAT DIFFERENT LANGUAGES SHARE", ("IMPLEMENTATION A", "Exports a WIT interface"),
             ("TYPED COMPONENT CONTRACT", "Signatures describe values, not raw pointers"),
             ("IMPLEMENTATION B", "Imports the same interface")),
     "WIT is an interface definition language, not source code for the behavior. A versioned matching contract makes wiring possible, but replacement also requires agreeing on behavior and compatibility. The arithmetic implementation and its consumers demonstrate both sides.",
     ("blogpost.md:72-101", f"{SHELL}/wit/world.wit:1-16")),
    (MODEL, "Read a WIT contract", "An interface groups related functions. A world declares what the component exposes or needs.",
     (("Read the signature", "divide accepts two f64 values and returns either an f64 or an error string."),
      ("Read the world", "This provider exports arithmetic. The calculator shell will import that interface.")),
     excerpt(f"{ARITH}/wit/world.wit", 3, 12, "WIT INTERFACE + WORLD"),
     "The omitted first line names the package buildbyhansen:arithmetic-calculator@0.1.0. The Rust binding generator converts the result into a Rust Result. Other languages can implement a compatible WIT interface without adopting that Rust type internally.",
     (f"{ARITH}/wit/world.wit:1-12", "blogpost.md:82-101")),
    (MODEL, "The Canonical ABI connects the two", "WIT describes what travels. The Canonical ABI defines how those values cross the boundary.",
     (("Lower", "Represent a typed value using core parameters and/or bytes in linear memory."),
      ("Lift", "Read the core result and reconstruct the value promised by the WIT signature.")),
     diagram("ONE TYPED CALL", ("COMPONENT VALUES", "Two complex-number records"),
             ("CORE WASM CALL", "Four f64 parameters; an i32 result address"),
             ("COMPONENT RESULT", "Lift the two fields into one complex-number record")),
     "Generated bindings usually hide this machinery. The hand-written addition example exposes the indirect result because two f64 fields exceed the single flat result limit for this lift. More complicated values may need allocation or cleanup.",
     ("blogpost.md:103-164", f"{COMPLEX}/complex.core.wat:4-15",
      "https://github.com/WebAssembly/component-model/blob/main/design/mvp/CanonicalABI.md")),
    (MODEL, "Composition is not a network call", "Resolve component dependencies at build time. The result is one artifact for that application.",
     (("Composition", "Connect a consumer's import to a provider's export before execution."),
      ("HTTP is still useful", "Use a network boundary when clients need remote access or services must deploy independently.")),
     diagram("TWO DIFFERENT BOUNDARIES", ("OUTSIDE THE APP", "HTTP client calls the Spin service"),
             ("INSIDE THE APP", "The Spin handler calls the composed calculator"),
             ("INSIDE THE CALCULATOR", "The shell calls the typed math components")),
     "There is no HTTP hop between the handler and calculator or between the shell and its math components. All six calculator imports are satisfied by composition. WASI host imports still have to be provided at runtime; one artifact does not mean zero host dependencies.",
     ("blogpost.md:186-247", f"{SHELL}/build.sh:29-38", f"{HTTP}/spin.toml:15-20")),
    (COMP, "The calculator in one picture", "Keep the math small and put input, output and deployment outside it.",
     (("One public contract", "calculate(string) returns a string; the shell owns parsing, dispatch and formatting."),
      ("Two application wrappers", "The CLI reads a line; Spin reads a query parameter. Neither implements the math.")),
     diagram("LAYERS OF THE APPLICATION", ("CLI + SPIN", "Separate wrappers for terminal and HTTP"),
             ("THE-CALCULATOR", "One interface: calculate(expr)"),
             ("SIX MATH COMPONENTS", "Arithmetic, trig, remainder/division, logs, stats, complex")),
     "The same versioned interface connects the composed calculator to both wrappers. SpinKube runs the Spin app rather than introducing a third calculator wrapper. The separate Rust and Python host examples load the calculator as a plugin; they are an alternative to build-time composition.",
     ("README.md:33-52", "blogpost.md:904-915", "applications/calculatorrustapp/src/main.rs:44-56",
      "applications/calculatorpythonapp/main.py:18-34")),
    (COMP, "Six components, one ecosystem", "These implementations meet at WIT, not in a shared language runtime.",
     (("Contract first", "Versioned imports and exports make the compiler language an implementation detail."),
      ("Tooling is not identical", "Each component has its own build path. Composition is where the paths converge.")),
     matrix("COMPONENT / BUILD ROUTE", ("Arithmetic", "Rust + wit-bindgen"),
            ("Trigonometry", "Rust + wit-bindgen"), ("Euclidian", "TypeScript + jco"),
            ("Logarithmic", "C# / .NET 10 component build"), ("Statistics", "Python + componentize-py"),
            ("Complex", "Rust + WAT + wasm-tools")),
     "The TypeScript code is compiled to JavaScript before jco componentization. Rust is used for two small providers, the complex scientific implementation and the application glue. Repository identifiers use euclidian and logaritmic spellings; use those names when working with paths.",
     ("README.md:3-14", "README.md:179-250", f"{SHELL}/build.sh:22-38")),
    (COMP, "Rust arithmetic: errors are typed", "The Rust function can represent division by zero without an exception crossing the boundary.",
     (("Bindings", "wit-bindgen generates the Guest trait and the export adapter."),
      ("Behavior", "The provider returns Err for a zero divisor. The outer shell formats the error for people.")),
     excerpt(f"{ARITH}/src/lib.rs", 25, 31, "RUST / ARITHMETIC"),
     "Point out the symmetry between WIT result<f64, string> and Rust Result<f64, String>. Addition, subtraction and multiplication are straight f64 operations. At the string API the error becomes Error: division by zero; that string is not the underlying WIT type.",
     (f"{ARITH}/src/lib.rs:1-32", f"{ARITH}/wit/world.wit:3-12", f"{SHELL}/src/lib.rs:16-22")),
    (COMP, "Rust trig: the API chooses units", "A familiar language can still hide a behavioral mismatch. The contract needs units as well as types.",
     (("User input", "sin, cos and tan take degrees. arctan returns degrees."),
      ("Implementation", "Convert to radians before invoking Rust's floating-point trig methods.")),
     excerpt(f"{TRIG}/src/lib.rs", 15, 21, "RUST / TRIGONOMETRY"),
     "Walk through sin(30), which is approximately 0.5, not necessarily the exact string 0.5. Contrast this with complex operations, which use radians. This is a useful example of behavior that an f64 type alone cannot enforce.",
     (f"{TRIG}/src/lib.rs:14-30", "README.md:61-66", "README.md:95-105")),
    (COMP, "TypeScript: small code, bigger runtime", "Generated types check the object exported by the JavaScript component.",
     (("Simple implementation", "mod uses JavaScript remainder; div is floating-point division, not integer division."),
      ("Toolchain", "Compile TypeScript, then use jco to turn JavaScript and its WIT contract into a component.")),
     excerpt(f"{MOD}/euclidian-calculator.ts", 5, 13, "TYPESCRIPT / MODDIV"),
     "For div(7,3) the implementation returns the ordinary quotient, about 2.333; the function name does not imply integer semantics. With negative operands JavaScript % is a remainder operation, not always a nonnegative Euclidean modulus. The component carries a JavaScript runtime, which explains the size tradeoff.",
     (f"{MOD}/euclidian-calculator.ts:1-13", "README.md:202-212", "README.md:1059-1072")),
    (COMP, "C#: reuse the .NET math library", "Generated exports let the implementation stay idiomatic C#.",
     (("The provider", "E and Ln wrap Math.E and Math.Log behind a WIT interface."),
      ("The build", "The .NET 10 project builds a WASI Wasm component for the shell to import.")),
     excerpt(f"{LOG}/Component.cs", 5, 13, "C# / LOGARITHMIC"),
     "The class implements the generated ILogaritmicExports interface. The project spells the directory logaritmic-calculator. This provider doesn't use a typed result for ln domain errors: Math.Log determines its floating-point behavior.",
     (f"{LOG}/Component.cs:1-14", "README.md:213-221")),
    (COMP, "Python: pass a list across a boundary", "WIT list<f64> lets Python receive many numbers through one typed parameter.",
     (("The provider", "sum and avg iterate over an ordinary Python list."),
      ("The boundary", "componentize-py connects the class to WIT and bundles the Python runtime.")),
     excerpt(f"{STATS}/app.py", 11, 17, "PYTHON / STATISTICS"),
     "The statistics provider itself returns 0.0 for an empty average, but the outer shell rejects avg() and sum() without elements. The two layers have deliberately different contracts. Show avg(4,5,6), which produces 5.",
     (f"{STATS}/app.py:1-17", f"{STATS}/wit/component.wit:1-10", f"{SHELL}/src/lib.rs:106-119")),
    (COMP, "WAT: see the boundary in memory", "Complex addition is the only math in the original hand-written Wasm module.",
     (("Four numbers in", "Two complex records become four f64 parameters."),
      ("One pointer out", "The result is written to a 16-byte area: real at byte 0, imaginary at byte 8.")),
     excerpt(f"{COMPLEX}/complex.core.wat", 7, 15, "WAT / CORE ADDITION"),
     "The pointer happens to be zero: this is a valid address in the module's own exported linear memory, not a host null pointer. The wrapper lifts the two stored values back into a record. The alternative WAT component explicitly declares canon lift; both variants are tested against the same scientific wrapper.",
     (f"{COMPLEX}/complex.core.wat:1-17", f"{COMPLEX}/build.sh:5-14", "blogpost.md:134-183")),
    (COMP, "Complex math extends the WAT example", "Keep the small WAT demonstration and add a scientific API in Rust.",
     (("Version 0.1.0", "WAT implements add and exports a two-field complex-number record."),
      ("Version 0.2.0", "Rust delegates add to 0.1.0 and exposes powers, roots, logs, trig and more.")),
     diagram("COMPOSITION INSIDE COMPOSITION", ("WAT ADDITION", "complex@0.1.0"),
             ("RUST SCIENTIFIC COMPONENT", "complex@0.2.0; records, lists and typed errors"),
             ("CALCULATOR SHELL", "Imports the scientific interface at 0.2.0")),
     "Typed errors cover cases such as division by zero and invalid root degree. Complex angles are radians. Principal branches and signed zero matter: csqrt(-4,0) and csqrt(-4,-0) have opposite imaginary signs. The repo tests both WAT variants; the core-module-based one supplies the production composition.",
     (f"{COMPLEX}/wit/world.wit:1-64", f"{COMPLEX}/src/lib.rs:152-173", f"{COMPLEX}/build.sh:5-14",
      "README.md:83-126")),
    (COMP, "The shell has one public entry point", "The component graph is rich inside, but the caller sees one string function.",
     (("Imports", "Six versioned math interfaces used by the Rust dispatcher."),
      ("Export", "calculate(expr: string) -> string. CLI and Spin both import it.")),
     excerpt(f"{SHELL}/wit/world.wit", 3, 16, "WIT / CALCULATOR WORLD"),
     "The arithmetic providers keep typed APIs; only the outer calculator shell flattens user input and output to strings. That makes a demo and human-facing wrappers easy, but downstream programs that need typed results would benefit from a richer public contract.",
     (f"{SHELL}/wit/world.wit:1-16", f"{SHELL}/src/lib.rs:16-47")),
    (COMP, "Trace one result: -5+10i", "The function name selects an implementation. The shell owns the user-facing format.",
     (("Parse and validate", "Normalize the function name, parse four f64 values and form two complex records."),
      ("Dispatch and format", "Call the complex multiply export and turn its returned fields into a string.")),
     diagram("cmul(1,2,3,4)", ("PARSE", "Input records: (1, 2) and (3, 4)"),
             ("MULTIPLY", "Real: 1*3 - 2*4. Imaginary: 1*4 + 2*3."),
             ("FORMAT", "Return -5+10i")),
     "cmul is implemented in Rust, not in WAT. cadd is the path that reaches the WAT core module. Compare cdiv(1,2,0,0): a WIT math error passes back through the dispatcher and becomes Error: division by zero.",
     (f"{SHELL}/src/lib.rs:16-47", f"{SHELL}/src/lib.rs:124-150", f"{SHELL}/src/lib.rs:207-226",
      f"{COMPLEX}/src/lib.rs:152-173")),
    (COMP, "Build separately, wire once", "The build is polyglot. The final wiring uses one composition tool.",
     (("Build the providers", "Cargo, npm/jco, dotnet and componentize-py produce the individual Wasm components."),
      ("Connect at build time", "wac plug satisfies the six math imports and writes the reusable calculator artifact.")),
     command("REPOSITORY ROOT", r"""
         npm ci --prefix components/euclidian-calculator
         bash components/the-calculator/build.sh

         # Inspect the resulting interface:
         wasm-tools component wit \
           components/the-calculator/the-calculator.wasm
     """),
     "The build script checks dependencies, builds every provider, composes with the Rust shell, and runs the composed tests. Highlight the exact wac plug inputs in the script rather than reading six full paths aloud. The same plug operation is used again by CLI and Spin.",
     (f"{SHELL}/build.sh:1-43", "blogpost.md:237-247", "README.md:266-298", "README.md:661-674")),
    (COMP, "Verify the binary and the behavior", "A valid component can still give a wrong answer. Test at more than one layer.",
     (("Contract checks", "Validate the Wasm and inspect the exposed WIT with wasm-tools."),
      ("Behavior checks", "Exercise both WAT variants, scientific edge cases, and the final shell dispatch.")),
     command("COMPOSED COMPONENT", r"""
         wasm-tools validate \
           components/the-calculator/the-calculator.wasm

         wasmtime run \
           --invoke 'calculate("cadd(1,2,3,4)")' \
           components/the-calculator/the-calculator.wasm
         # "4+6i"
     """),
     "The scientific test suite checks behavior beyond successful addition, including errors and floating-point edge cases. Direct invocation isolates the composed component before introducing terminal I/O, HTTP handling or Kubernetes routing.",
     (f"{COMPLEX}/build.sh:8-14", f"{COMPLEX}/test.sh", f"{COMPLEX}/test-scientific.py",
      "README.md:323-366", ".github/workflows/ci-cd.yml:196-209")),
    (CLI, "The CLI is only a wrapper", "The REPL owns terminal interaction; the calculator still owns the answer.",
     (("Read", "Prompt, read stdin, trim the input and handle EOF or quit."),
      ("Delegate", "Call the WIT import and print the returned string. No HTTP server is involved.")),
     excerpt(f"{REPL}/src/main.rs", 34, 43, "RUST / REPL LOOP"),
     "The calculator-cli world imports the same calculator@0.1.0 interface used by Spin. Rust's WASI command entry point provides wasi:cli/run. The terminal is a host capability, not part of the reusable math component.",
     (f"{REPL}/src/main.rs:1-45", f"{REPL}/wit/world.wit:1-5", "blogpost.md:282-290")),
    (CLI, "Run the CLI with Wasmtime", "Compose a terminal interface around the same calculator binary, then run it directly.",
     (("Build", "Compile the CLI for wasm32-wasip2, then plug in the composed calculator."),
      ("Try it", "Use ordinary arithmetic first, then the complex example to carry into the HTTP demo.")),
     command("TERMINAL WALKTHROUGH", r"""
         cd applications/thecalculatorcli
         cargo build --target wasm32-wasip2 --release
         wac plug --plug \
           ../../components/the-calculator/the-calculator.wasm \
           target/wasm32-wasip2/release/thecalculatorcli.wasm \
           -o thecalculatorcli-composed.wasm
         wasmtime run thecalculatorcli-composed.wasm

         calculate: cmul(1,2,3,4)
         -5+10i
     """),
     "The final two lines are example interaction, not shell commands. At the prompt, try add(2,3) and then cmul(1,2,3,4); enter q to exit. The composed artifact includes the calculator inside it and does not need its six provider files at runtime.",
     ("README.md:368-419", "blogpost.md:334-387")),
    (SPIN, "Spin puts the calculator behind HTTP", "Replace stdin with an HTTP request, but keep the same calculate import.",
     (("Framework responsibility", "Spin owns the listener, routing and Wasm execution environment."),
      ("Application responsibility", "The handler reads calculate from the query and returns the result as plain text.")),
     excerpt(f"{HTTP}/src/lib.rs", 44, 52, "RUST / DELEGATE AN HTTP REQUEST"),
     "The repository uses Spin 4.3.1 tooling and spin-sdk 8. The handler uses the SDK's async #[http_service] entry point, but calculate is still a synchronous component call. The HTTP wrapper preserves the string API and adds no network hop between the handler and calculator.",
     ("README.md:421-445", f"{HTTP}/src/lib.rs:13-52", f"{HTTP}/wit/world.wit:1-5",
      "blogpost.md:395-453")),
    (SPIN, "Two files define the HTTP app", "Rust defines the behavior. spin.toml wires the route to the artifact.",
     (("Handler contract", "Non-GET: 405. Empty GET: usage. Calculation errors: HTTP 200."),
      ("Build and run", "spin build compiles and composes the app; spin up serves it. Guest outbound hosts are empty.")),
     excerpt(f"{HTTP}/spin.toml", 11, 17, "TOML / TRIGGER + COMPONENT"),
     "Show #[http_service] on the async Rust function in src/lib.rs. Lines 44-52 call the imported calculate function and build the response. spin.toml's build command uses the same wac plug technique as the CLI. An empty outbound allowlist is a guest policy, not a limit on Spin runtime telemetry.",
     (f"{HTTP}/src/lib.rs:13-52", f"{HTTP}/spin.toml:11-20", "README.md:436-455",
      "README.md:482-516")),
    (SPIN, "Observe requests with Dash", "The dashboard shows runtime HTTP signals alongside application-level operation logs.",
     (("HTTP traces and metrics", "Spin exports runtime telemetry to Dash's local OTLP receiver."),
      ("Operation details", "An allowlisted function and outcome explain the result, even when a calculation error returns HTTP 200.")),
     diagram("TELEMETRY SOURCES", ("APPLICATION", "calculator.request: function=cmul, outcome=ok"),
             ("SPIN RUNTIME", "HTTP traces and metrics; forwards application logs"),
             ("DASH", "Local developer UI backed by an OTLP receiver")),
     "Run bash applications/thecalculatorspin/run-dashboard.sh --no-open after installing the plugin as documented. The handler records HTTP status, normalized function, outcome and duration in microseconds, without operands. It writes one line in one stderr call because Spin exports each write as a log record. Built-in HTTP traces can still include the query string. Dash's UI and receiver bind all interfaces; use a trusted or isolated network.",
     (f"{HTTP}/src/lib.rs:44-70", f"{HTTP}/run-dashboard.sh:1-6", "blogpost.md:506-523",
      "README.md:457-480")),
    (KUBE, "SpinKube schedules the same Spin app", "Kubernetes supplies orchestration; the Spin runtime still executes the WebAssembly.",
     (("Declare a SpinApp", "Reference an OCI artifact and choose an executor."),
      ("Use the Wasm runtime", "The operator reconciles the workload and the containerd shim invokes Spin to execute it.")),
     excerpt(f"{KIND}/spinapp.yaml", 1, 8, "YAML / SPINAPP TEMPLATE"),
     "The OCI registry is a packaging and distribution mechanism; the resulting workload is not an ordinary Linux container image running a compiled calculator executable. The placeholders in the snippet are filled by the deploy script. The kind pack installs the shim and configures the runtime class; a local OCI registry is its default.",
     (f"{KIND}/spinapp.yaml:1-10", "README.md:618-659", "blogpost.md:539-564")),
    (KUBE, "Follow a cluster request", "The HTTP path and the scaling control loop are related, but they are not the same thing.",
     (("Request path", "Traefik routes by host. KEDA's HTTP interceptor forwards to the application service."),
      ("Scaling target", "The HTTPScaledObject targets concurrency 10 and allows 1 to 5 replicas.")),
     diagram("kind-uha-cluster / HTTP", ("CLIENT :3000", "Host: thecalculatorspin.local"),
             ("TRAEFIK INGRESS", "Host rule routes to the interceptor proxy"),
             ("KEDA HTTP INTERCEPTOR", "Routes traffic and supplies scaling signals"),
             ("SPINAPP WORKLOAD", "Service to Spin pod, using the containerd Spin shim")),
     "The ExternalName proxy Service points ingress at the KEDA interceptor. The HTTPScaledObject references the application Deployment and service. Minimum one replica is configured, so do not describe this demo as scale-to-zero. The diagram shows traffic, not the path the operator uses to reconcile resources.",
     (f"{KIND}/spinapp.yaml:11-38", f"{KIND}/httpscaledobject.yaml:6-21", "README.md:622-631",
      "README.md:733-739")),
    (KUBE, "Ship the app, not the cluster", "Rebuild and publish a fresh artifact, then update the existing SpinApp by digest.",
     (("Publish", "The local update script builds and validates the app, pushes a content-derived tag and resolves its digest."),
      ("Roll out", "Patch only spec.image, wait for reconciliation, and smoke-test through ingress.")),
     diagram("DELIVERY PATH", ("BUILD + VERIFY", "Compose calculator and Spin wrapper; validate Wasm"),
             ("PUBLISH OCI ARTIFACT", "CI publishes to GHCR; local rollout uses the kind registry"),
             ("PATCH + ROLL OUT", "Guard the image change, print rollback, check live results")),
     "The artifact hash labels the OCI tag; the registry's manifest digest is what the SpinApp uses. The script guards the patch with the resource UID and previous image, then checks exact calculator outputs. CI publishes a branch-and-commit tag and also moves latest, including on non-master builds. It records the build tag in the PR body without writing back the manifest or rolling out to Kubernetes.",
     (f"{KIND}/update-app.sh:25-44", f"{KIND}/update-app.sh:55-119", ".github/workflows/ci-cd.yml:196-245",
      ".github/workflows/ci-cd.yml:248-274", "blogpost.md:574-581", "blogpost.md:884-886")),
    (KUBE, "What changes outside the laptop?", "Keep the app artifact and interface. Adapt delivery and operations to the target environment.",
     (("Infrastructure varies", "Registry credentials, runtime classes, ingress and network policy depend on the cluster."),
      ("Telemetry needs a destination", "Use an app-specific executor and a reachable trusted collector for sustained OTLP export.")),
     matrix("DEPLOYMENT OPTIONS IN THE REPO", ("Local", "kind and k3d"),
            ("Cloud", "Hetzner, AWS EKS, Azure AKS and Telekom CCE"),
            ("Invariant", "Spin app plus versioned calculator contract")),
     "The repository includes several deployment packs with different infrastructure and ingress choices. Do not imply all are currently deployed. The live local app produces operation logs even without a collector. The Dash cluster test temporarily exported via a dedicated executor and restored the standard executor afterward.",
     ("blogpost.md:583-607", "README.md:678-705", "README.md:741-760", "README.md:987-1009")),
    (KUBE, "One result. Three places to try it.", "Use one calculation to verify that the component contract survived each delivery boundary.",
     (("The technical takeaway", "WASI supplies host access. WIT and the Canonical ABI make the typed component calls possible."),
      ("The business takeaway", "Keep one implementation and test suite while offering multiple ways to use it.")),
     matrix("cmul(1,2,3,4) RETURNS -5+10i", ("Wasmtime CLI", "Type the expression at the prompt"),
            ("Local Spin", "Send it in the calculate query parameter"),
            ("SpinKube", "Send the same GET through the kind ingress")),
     "For a live sequence, use the CLI first, then the local Dash-backed app on port 3002, then curl -fsSG -H 'Host: thecalculatorspin.local' --data-urlencode 'calculate=cmul(1,2,3,4)' http://127.0.0.1:3000/. Follow with cdiv(1,2,0,0) to show the same error behavior. For reading afterward: README.md is the current build and deployment guide; blogpost.md explains the design background.",
     ("README.md:368-419", "README.md:457-480", "README.md:708-713", "blogpost.md:269-278")),
]


def color(value):
    return RGBColor.from_string(value)


def shape(slide, x, y, w, h, fill, outline=None, kind=MSO_SHAPE.RECTANGLE):
    obj = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    obj.fill.solid()
    obj.fill.fore_color.rgb = color(fill)
    if outline:
        obj.line.color.rgb = color(outline)
    else:
        obj.line.fill.background()
    return obj


def text(slide, x, y, w, h, value, size, rgb=WHITE, *, bold=False, mono=False,
         align=PP_ALIGN.LEFT):
    frame = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = not mono
    frame.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(value.split("\n")):
        p = frame.add_paragraph() if i else frame.paragraphs[0]
        p.text = line
        p.alignment = align
        p.space_before = p.space_after = Pt(0)
        p.line_spacing = 1.13
        p.font.name = "Liberation Mono" if mono else "Liberation Sans"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color(rgb)


def render_panel(slide, panel):
    label, kind, payload, citation = panel
    x, y, w, h = 5.50, 2.33, 7.18, 4.42
    shape(slide, x, y, w, h, PANEL, BORDER)
    text(slide, x + .28, y + .21, w - .56, .25, label, 12, TEAL, bold=True)
    if kind == "code":
        lines = payload.splitlines()
        size = min(15, 770 / max(map(len, lines)), 160 / len(lines))
        text(slide, x + .28, y + .68, w - .56, 3.28, payload, size, mono=True)
        if citation:
            text(slide, x + .28, y + 4.04, w - .56, .22, citation, 9, MUTED, mono=True)
    elif kind == "matrix":
        row_h = min(.94, 3.45 / len(payload))
        for i, (key, value) in enumerate(payload):
            ry = y + .65 + i * row_h
            shape(slide, x + .25, ry, w - .50, row_h - .08, TILE)
            text(slide, x + .43, ry + .12, 2.06, row_h - .16, key, 14, TEAL, bold=True)
            text(slide, x + 2.62, ry + .12, w - 3.05, row_h - .16, value, 14)
    else:
        gap = .22
        row_h = (3.36 - (len(payload) - 1) * gap) / len(payload)
        for i, (key, value) in enumerate(payload):
            ry = y + .65 + i * (row_h + gap)
            shape(slide, x + .25, ry, w - .50, row_h, TILE)
            text(slide, x + .46, ry + .10, w - .92, .24, key, 13, TEAL, bold=True)
            text(slide, x + .46, ry + .38, w - .92, row_h - .39, value, 15)
            if i + 1 < len(payload):
                shape(slide, x + w / 2 - .09, ry + row_h + .015, .18, .19, TEAL,
                      kind=MSO_SHAPE.DOWN_ARROW)


def build():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(WIDTH), Inches(HEIGHT)
    prs.core_properties.title = "Why WebAssembly? From components to SpinKube"
    prs.core_properties.subject = "The polyglot scientific calculator"
    prs.core_properties.author = "Scientific Calculator project"
    if len(SLIDES) != 35:
        raise ValueError("Expected 35 slides")

    for index, (section, title, subtitle, ideas, panel, notes, citations) in enumerate(SLIDES, 1):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color(BG)
        shape(slide, .65, .47, .40, .055, TEAL)
        text(slide, 1.19, .36, 11.48, .3, section, 13, TEAL, bold=True)
        text(slide, .65, .90, 12.03, .91 if index == 1 else .75, title,
             47 if index == 1 else 39, bold=True)
        text(slide, .67, 1.77, 12.01, .40, subtitle, 19, MUTED)

        for i, (heading, body) in enumerate(ideas):
            y = 2.52 + 1.91 * i
            shape(slide, .67, y + .035, .04, 1.46, BORDER)
            text(slide, .91, y, 4.24, .40, heading, 20, TEAL, bold=True)
            text(slide, .91, y + .49, 4.24, 1.10, body, 18)

        render_panel(slide, panel)
        shape(slide, .65, 7.02, 12.03, .013, BORDER)
        text(slide, .65, 7.12, 8, .25, "SCIENTIFIC CALCULATOR  /  WEBASSEMBLY", 10, MUTED)
        text(slide, 10.68, 7.12, 2, .25, f"{index:02d} / {len(SLIDES)}", 10, MUTED,
             align=PP_ALIGN.RIGHT)

        refs = dict.fromkeys((*citations, panel[3]) if panel[3] else citations)
        slide.notes_slide.notes_text_frame.text = notes + "\n\nSources:\n" + "\n".join(refs)

    prs.save(HERE / "scientificcalculator.pptx")


if __name__ == "__main__":
    build()
