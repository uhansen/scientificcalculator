use std::time::Instant;

use anyhow::Result;
use spin_sdk::http::{IntoResponse, Request, Response};
use spin_sdk::http_service;

wit_bindgen::generate!({
    path: "wit",
    world: "calculator-import",
    generate_all,
});

/// HTTP handler: GET /?calculate=<expression>
/// Delegates to the-calculator composed component and returns the result.
#[http_service]
async fn handle(req: Request) -> Result<impl IntoResponse> {
    let start = Instant::now();
    if req.method() != "GET" {
        log_request(start, 405, "none", "method_not_allowed");
        return Ok(text_response(405, "Only GET is supported\n"));
    }

    let expr = get_expr(&req);

    if expr.is_empty() {
        log_request(start, 200, "none", "missing_expression");
        return Ok(text_response(
            200,
            "Missing expression.\n\
             Usage: GET /?calculate=<expression>\n\
             Examples:\n\
             - add(2,3)    subtract(10,4)    multiply(3,7)    divide(10,2)\n\
             - sin(30)     cos(45)           tan(60)          arctan(1)\n\
             - mod(10,3)   div(10,3)\n\
             - e()         ln(2.718)\n\
             - sum(1,2,3)  avg(4,5,6)\n\
             - cadd(1,2,3,4)  -> 4+6i    cmul(1,2,3,4)  -> -5+10i\n\
             - csqrt(-4,0)    -> 0+2i    cnthroot(4,0,2) -> [2+0i, -2-0i]\n\
             - cabs(3,4)     -> 5       cpolar(5,0)     -> (5, 0)\n\
             - cln(1,0)      cexp(0,1)   csin(1,2) (complex angles in radians)\n",
        ));
    }

    let function = function_label(&expr);
    let result = buildbyhansen::the_calculator::calculator::calculate(&expr);
    let outcome = if result.starts_with("Error: ") {
        "calculation_error"
    } else {
        "ok"
    };
    log_request(start, 200, function, outcome);
    Ok(text_response(200, result))
}

fn log_request(start: Instant, status: u16, function: &str, outcome: &str) {
    // Spin exports each stderr write as a separate OTel log record.
    let line = format!(
        "calculator.request http_status={status} function={function} outcome={outcome} duration_us={}\n",
        start.elapsed().as_micros()
    );
    eprint!("{line}");
}

fn function_label(expr: &str) -> &'static str {
    let Some((name, _)) = expr.split_once('(') else {
        return "unknown";
    };

    // Only known operations may appear in telemetry, never arbitrary query text.
    const FUNCTIONS: &[&str] = &[
        "add",
        "subtract",
        "multiply",
        "divide",
        "sin",
        "cos",
        "tan",
        "arctan",
        "mod",
        "div",
        "e",
        "ln",
        "sum",
        "avg",
        "cadd",
        "csub",
        "cmul",
        "cdiv",
        "cpow",
        "clog",
        "cneg",
        "conj",
        "crecip",
        "cabs",
        "carg",
        "cre",
        "cim",
        "cpolar",
        "cfrompolar",
        "csquare",
        "ccube",
        "cpowreal",
        "csqrt",
        "cnthroot",
        "cexp",
        "cln",
        "clog10",
        "csin",
        "ccos",
        "ctan",
        "casin",
        "cacos",
        "catan",
        "csinh",
        "ccosh",
        "ctanh",
        "casinh",
        "cacosh",
        "catanh",
        "cisfinite",
        "cisinfinite",
        "cisnan",
    ];
    let name = name.trim();
    FUNCTIONS
        .iter()
        .copied()
        .find(|function| function.eq_ignore_ascii_case(name))
        .unwrap_or("unknown")
}

fn get_expr(req: &Request) -> String {
    let query = req.uri().query().unwrap_or("");
    for pair in query.split('&') {
        if let Some(value) = pair.strip_prefix("calculate=") {
            return urlencoded_decode(value);
        }
    }
    String::new()
}

fn urlencoded_decode(s: &str) -> String {
    let mut result = String::new();
    let mut chars = s.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '+' {
            result.push(' ');
        } else if c == '%' {
            let h1 = chars.next().unwrap_or('0');
            let h2 = chars.next().unwrap_or('0');
            let hex = format!("{}{}", h1, h2);
            if let Ok(byte) = u8::from_str_radix(&hex, 16) {
                result.push(byte as char);
            }
        } else {
            result.push(c);
        }
    }
    result
}

fn text_response(status: u16, body: impl Into<String>) -> Response<String> {
    Response::builder()
        .status(status)
        .header("content-type", "text/plain; charset=utf-8")
        .body(body.into())
        .expect("building text response")
}

#[cfg(test)]
mod tests {
    use super::function_label;

    #[test]
    fn telemetry_labels_use_only_known_operations() {
        assert_eq!(function_label("  CMul (1,2,3,4) "), "cmul");
        assert_eq!(function_label("add(invalid,3)"), "add");
        assert_eq!(function_label("private-input(1)"), "unknown");
        assert_eq!(function_label("add"), "unknown");
    }
}
