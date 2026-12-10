#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

for tool in cargo npm dotnet python3 wac wasm-tools wasmtime; do
  command -v "$tool" >/dev/null || { echo "Required build tool not found: $tool" >&2; exit 1; }
done

if command -v componentize-py >/dev/null; then
  python_component=(componentize-py)
elif command -v uvx >/dev/null; then
  python_component=(uvx --from componentize-py==0.25.0 componentize-py)
else
  echo 'Install componentize-py==0.25.0 or uv (uvx) to build the statistics component.' >&2
  exit 1
fi

euclidian=components/euclidian-calculator
if [[ ! -x "$euclidian/node_modules/.bin/tsc" || ! -x "$euclidian/node_modules/.bin/jco" ]]; then
  echo "Missing TypeScript build dependencies. Run: npm ci --prefix $euclidian" >&2
  exit 1
fi

cargo build --locked --release --target wasm32-wasip2
npm run --prefix "$euclidian" build
dotnet build -c Release components/logaritmic-calculator
(
  cd components/statistics-calculator
  "${python_component[@]}" --wit-path wit/component.wit --world statistics-calculator \
    componentize app -o statistics-calculator.wasm
)
components/complex-calculator/build.sh

wac plug \
  --plug target/wasm32-wasip2/release/arithmetic_calculator.wasm \
  --plug target/wasm32-wasip2/release/trigonometric_calculator.wasm \
  --plug "$euclidian/euclidian-calculator.wasm" \
  --plug components/logaritmic-calculator/bin/Release/net10.0/wasi-wasm/publish/logaritmic-calculator.wasm \
  --plug components/statistics-calculator/statistics-calculator.wasm \
  --plug components/complex-calculator/complex-calculator.wasm \
  target/wasm32-wasip2/release/the_calculator.wasm \
  -o components/the-calculator/the-calculator.wasm
components/complex-calculator/test.sh --composed
