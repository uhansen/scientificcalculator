#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

cargo build --locked --release --target wasm32-wasip2 -p complex-calculator
implementation=../../target/wasm32-wasip2/release/complex_calculator.wasm

wasm-tools component embed wit/deps/legacy/world.wit complex.core.wat -o complex.core.wasm
wasm-tools component new complex.core.wasm -o complex-add.core-component.wasm
wasm-tools parse complex.component.wat -o complex-add.direct-component.wasm
wac plug --plug complex-add.core-component.wasm "$implementation" -o complex-calculator.wasm
wac plug --plug complex-add.direct-component.wasm "$implementation" -o complex-calculator.component.wasm

./test.sh
