wit_bindgen::generate!({
    path: "wit",
    world: "the-calculator",
    generate_all,
});

use buildbyhansen::arithmetic_calculator::arithmetic as arith;
use buildbyhansen::complex_calculator::complex as cx;
use buildbyhansen::euclidian_calculator::moddiv as md;
use buildbyhansen::logaritmic_calculator::logaritmic as log;
use buildbyhansen::statistics_calculator::statistics as stats;
use buildbyhansen::trigonometric_calculator::trigonometric as trig;

struct Component;

impl exports::buildbyhansen::the_calculator::calculator::Guest for Component {
    fn calculate(expr: String) -> String {
        match parse_and_dispatch(&expr) {
            Ok(result) => result,
            Err(e) => format!("Error: {e}"),
        }
    }
}

fn parse_and_dispatch(expr: &str) -> Result<String, String> {
    let expr = expr.trim();

    let paren = expr.find('(').ok_or("Invalid expression: expected '('")?;
    let func = expr[..paren].trim().to_lowercase();

    let close = expr.rfind(')').ok_or("Invalid expression: expected ')'")?;
    let args_str = expr[paren + 1..close].trim();

    let args: Vec<f64> = if args_str.is_empty() {
        vec![]
    } else {
        args_str
            .split(',')
            .map(|a| {
                a.trim()
                    .parse::<f64>()
                    .map_err(|_| format!("Invalid number: '{}'", a.trim()))
            })
            .collect::<Result<Vec<_>, _>>()?
    };

    let result = match func.as_str() {
        // ── Arithmetic ──────────────────────────────────────────────────────
        "add" => {
            need(&args, 2, "add")?;
            arith::add(args[0], args[1]).to_string()
        }
        "subtract" => {
            need(&args, 2, "subtract")?;
            arith::subtract(args[0], args[1]).to_string()
        }
        "multiply" => {
            need(&args, 2, "multiply")?;
            arith::multiply(args[0], args[1]).to_string()
        }
        "divide" => {
            need(&args, 2, "divide")?;
            arith::divide(args[0], args[1]).map_err(|e| e)?.to_string()
        }

        // ── Trigonometric ────────────────────────────────────────────────────
        "sin" => {
            need(&args, 1, "sin")?;
            trig::sin(args[0]).to_string()
        }
        "cos" => {
            need(&args, 1, "cos")?;
            trig::cos(args[0]).to_string()
        }
        "tan" => {
            need(&args, 1, "tan")?;
            trig::tan(args[0]).to_string()
        }
        "arctan" => {
            need(&args, 1, "arctan")?;
            trig::arctan(args[0]).to_string()
        }

        // ── ModDiv ───────────────────────────────────────────────────────────
        "mod" => {
            need(&args, 2, "mod")?;
            md::mod_(args[0], args[1]).to_string()
        }
        "div" => {
            need(&args, 2, "div")?;
            md::div(args[0], args[1]).to_string()
        }

        // ── Logarithmic ──────────────────────────────────────────────────────
        "e" => {
            need(&args, 0, "e")?;
            log::e().to_string()
        }
        "ln" => {
            need(&args, 1, "ln")?;
            log::ln(args[0]).to_string()
        }

        // ── Statistics ───────────────────────────────────────────────────────
        "sum" => {
            if args.is_empty() {
                return Err("sum requires at least one number".into());
            }
            stats::sum(&args).to_string()
        }
        "avg" => {
            if args.is_empty() {
                return Err("avg requires at least one number".into());
            }
            stats::avg(&args).to_string()
        }

        _ => return dispatch_complex(&func, &args),
    };

    Ok(result)
}

fn dispatch_complex(func: &str, args: &[f64]) -> Result<String, String> {
    let number = |offset: usize| cx::ComplexNumber {
        re: args[offset],
        im: args[offset + 1],
    };
    let unary = || {
        need(args, 2, func)?;
        Ok::<_, String>(number(0))
    };
    let binary = || {
        need(args, 4, func)?;
        Ok::<_, String>((number(0), number(2)))
    };
    let checked = |result: Result<cx::ComplexNumber, cx::MathError>| {
        result.map(format_complex).map_err(complex_error)
    };

    Ok(match func {
        "cadd" | "csub" | "cmul" | "cdiv" | "cpow" | "clog" => {
            let (a, b) = binary()?;
            match func {
                "cadd" => format_complex(cx::add(a, b)),
                "csub" => format_complex(cx::subtract(a, b)),
                "cmul" => format_complex(cx::multiply(a, b)),
                "cdiv" => checked(cx::divide(a, b))?,
                "cpow" => checked(cx::pow(a, b))?,
                _ => checked(cx::log(a, b))?,
            }
        }
        "cneg" => format_complex(cx::negate(unary()?)),
        "conj" => format_complex(cx::conjugate(unary()?)),
        "crecip" => checked(cx::reciprocal(unary()?))?,
        "cabs" => cx::modulus(unary()?).to_string(),
        "carg" => cx::argument(unary()?).to_string(),
        "cre" => cx::real(unary()?).to_string(),
        "cim" => cx::imag(unary()?).to_string(),
        "cpolar" => {
            let point = cx::to_polar(unary()?);
            format!("({}, {})", point.radius, point.angle)
        }
        "cfrompolar" => {
            need(args, 2, func)?;
            checked(cx::from_polar(args[0], args[1]))?
        }
        "csquare" => format_complex(cx::square(unary()?)),
        "ccube" => format_complex(cx::cube(unary()?)),
        "cpowreal" => {
            need(args, 3, func)?;
            checked(cx::pow_real(number(0), args[2]))?
        }
        "csqrt" => format_complex(cx::sqrt(unary()?)),
        "cnthroot" => {
            need(args, 3, func)?;
            let degree = args[2];
            if !(0.0..=f64::from(u32::MAX)).contains(&degree) || degree.fract() != 0.0 {
                return Err(complex_error(cx::MathError::InvalidRootDegree));
            }
            let roots = cx::nth_root(number(0), degree as u32).map_err(complex_error)?;
            let roots: Vec<_> = roots.into_iter().map(format_complex).collect();
            format!("[{}]", roots.join(", "))
        }
        "cexp" => format_complex(cx::exp(unary()?)),
        "cln" => checked(cx::ln(unary()?))?,
        "clog10" => checked(cx::log10(unary()?))?,
        "csin" => format_complex(cx::sin(unary()?)),
        "ccos" => format_complex(cx::cos(unary()?)),
        "ctan" => format_complex(cx::tan(unary()?)),
        "casin" => format_complex(cx::asin(unary()?)),
        "cacos" => format_complex(cx::acos(unary()?)),
        "catan" => format_complex(cx::atan(unary()?)),
        "csinh" => format_complex(cx::sinh(unary()?)),
        "ccosh" => format_complex(cx::cosh(unary()?)),
        "ctanh" => format_complex(cx::tanh(unary()?)),
        "casinh" => format_complex(cx::asinh(unary()?)),
        "cacosh" => format_complex(cx::acosh(unary()?)),
        "catanh" => format_complex(cx::atanh(unary()?)),
        "cisfinite" => cx::is_finite(unary()?).to_string(),
        "cisinfinite" => cx::is_infinite(unary()?).to_string(),
        "cisnan" => cx::is_nan(unary()?).to_string(),
        _ => return Err(format!("Unknown function: '{func}'")),
    })
}

fn format_complex(z: cx::ComplexNumber) -> String {
    if z.im.is_nan() {
        format!("{}+NaNi", z.re)
    } else {
        format!("{}{:+}i", z.re, z.im)
    }
}

fn complex_error(error: cx::MathError) -> String {
    match error {
        cx::MathError::DivisionByZero => "division by zero",
        cx::MathError::UndefinedAtZero => "operation is undefined at zero",
        cx::MathError::InvalidLogBase => "log base must be finite and different from 0 and 1",
        cx::MathError::InvalidRootDegree => "root degree must be an integer from 1 to 1024",
        cx::MathError::InvalidPolarCoordinates => {
            "polar coordinates require a finite nonnegative radius and finite angle"
        }
    }
    .into()
}

fn need(args: &[f64], n: usize, func: &str) -> Result<(), String> {
    if args.len() == n {
        Ok(())
    } else {
        Err(format!(
            "{func} expects {n} argument(s), got {}",
            args.len()
        ))
    }
}

export!(Component);
