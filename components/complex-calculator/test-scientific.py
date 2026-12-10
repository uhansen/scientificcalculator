import cmath
import math
import re
import subprocess
import sys


def record(z):
    return f"{{re: {z.real}, im: {z.imag}}}"


def close(a, b):
    return math.isclose(a, b, rel_tol=2e-13, abs_tol=5e-324)


def check(component, invocation, expected):
    actual = subprocess.check_output(
        ["wasmtime", "run", "--invoke", invocation, component], text=True
    ).strip()
    if isinstance(expected, str):
        valid = actual == expected
    elif isinstance(expected, float):
        valid = math.isclose(float(actual), expected, rel_tol=2e-13, abs_tol=1e-15)
    elif isinstance(expected, list):
        records = re.findall(r"\{re: ([^,]+), im: ([^}]+)\}", actual)
        valid = actual.startswith("ok([") and actual.endswith("])")
        valid = valid and len(records) == len(expected) and all(
            math.isclose(float(re_), z.real, rel_tol=2e-13, abs_tol=1e-15)
            and math.isclose(float(im), z.imag, rel_tol=2e-13, abs_tol=1e-15)
            for (re_, im), z in zip(records, expected)
        )
    else:
        fallible, expected = expected
        case = r"\{re: ([^,]+), im: ([^}]+)\}"
        match = re.fullmatch(r"ok\(" + case + r"\)" if fallible else case, actual)
        valid = match and all(
            close(float(a), b)
            for a, b in zip(match.groups(), (expected.real, expected.imag))
        )
    if not valid:
        raise AssertionError(f"{component}: {invocation}: expected {expected}, got {actual}")


def test(component):
    a, b = 3 + 4j, 1 + 2j
    for name, expected, fallible in (
        ("subtract", a - b, False),
        ("multiply", a * b, False),
        ("divide", a / b, True),
        ("pow", a**b, True),
        ("log", cmath.log(a, b), True),
    ):
        check(component, f"{name}({record(a)}, {record(b)})", (fallible, expected))

    for name, expected, fallible in (
        ("negate", -a, False),
        ("conjugate", a.conjugate(), False),
        ("reciprocal", 1 / a, True),
        ("square", a * a, False),
        ("cube", a**3, False),
        ("ln", cmath.log(a), True),
        ("log10", cmath.log10(a), True),
    ):
        check(component, f"{name}({record(a)})", (fallible, expected))

    for name, expected in (("modulus", abs(a)), ("argument", cmath.phase(a)),
                           ("real", a.real), ("imag", a.imag)):
        check(component, f"{name}({record(a)})", expected)
    check(component, "to-polar({re: 2, im: 0})", "{radius: 2, angle: 0}")
    check(component, "from-polar(5, 0.75)", (True, cmath.rect(5, 0.75)))
    check(component, f"pow-real({record(a)}, 0.25)", (True, a**0.25))

    z = 0.4 - 0.7j
    for name in ("sqrt", "exp", "sin", "cos", "tan", "asin", "acos", "atan",
                 "sinh", "cosh", "tanh", "asinh", "acosh", "atanh"):
        check(component, f"{name}({record(z)})", (False, getattr(cmath, name)(z)))
    for name, z in (("asin", complex(2, -0.0)), ("acos", complex(-2, -0.0)),
                    ("atan", complex(-0.0, 2)), ("asinh", complex(-0.0, 2)),
                    ("acosh", complex(-2, -0.0)), ("atanh", complex(2, -0.0)),
                    ("tan", complex(1, 1000)), ("tanh", complex(-1000, 1)),
                    ("acosh", complex(1.7e308, 1.7e308)),
                    ("sqrt", complex(1.7e308, 1.7e308))):
        check(component, f"{name}({record(z)})", (False, getattr(cmath, name)(z)))

    check(component, "sqrt({re: -4, im: -0.0})", "{re: 0, im: -2}")
    check(component, "sqrt({re: 4, im: -0.0})", "{re: 2, im: -0}")
    check(component, "nth-root({re: -4, im: -0.0}, 2)",
          "ok([{re: 0, im: -2}, {re: -0, im: 2}])")
    check(component, "nth-root({re: 0, im: 0}, 3)",
          "ok([{re: 0, im: 0}, {re: 0, im: 0}, {re: 0, im: 0}])")
    check(component, "nth-root({re: 8, im: 0}, 3)",
          [2 + 0j, complex(-1, math.sqrt(3)), complex(-1, -math.sqrt(3))])
    check(component, "divide({re: 1e300, im: 1e300}, {re: 1e300, im: 1e300})",
          (True, 1 + 0j))
    check(component, "reciprocal({re: 1e300, im: 1e300})",
          (True, complex(5e-301, -5e-301)))
    check(component, "divide({re: 1e308, im: 1e-100}, {re: 0, im: 1})",
          (True, complex(1e-100, -1e308)))
    check(component, "ln({re: 1.7e308, im: 1.7e308})",
          (True, cmath.log(complex(1.7e308, 1.7e308))))
    check(component, "pow({re: 0, im: 0}, {re: 0, im: 0})", "ok({re: 1, im: 0})")
    check(component, "pow-real({re: 0, im: 1}, 2)", "ok({re: -1, im: 0})")
    check(component, "asin({re: 0.5, im: 0})", (False, cmath.asin(0.5)))
    for invocation, expected in (
        ("is-finite({re: 1, im: 2})", "true"),
        ("is-infinite({re: inf, im: 1})", "true"),
        ("is-nan({re: inf, im: nan})", "true"),
        ("is-infinite({re: inf, im: nan})", "false"),
        ("divide({re: 3, im: 4}, {re: 0, im: -0.0})", "err(division-by-zero)"),
        ("reciprocal({re: 0, im: 0})", "err(division-by-zero)"),
        ("pow-real({re: 0, im: 0}, -1)", "err(undefined-at-zero)"),
        ("ln({re: 0, im: 0})", "err(undefined-at-zero)"),
        ("log({re: 3, im: 4}, {re: 1, im: 0})", "err(invalid-log-base)"),
        ("from-polar(-1, 0)", "err(invalid-polar-coordinates)"),
        ("nth-root({re: 1, im: 0}, 0)", "err(invalid-root-degree)"),
        ("nth-root({re: 1, im: 0}, 1025)", "err(invalid-root-degree)"),
    ):
        check(component, invocation, expected)


for path in sys.argv[1:]:
    test(path)
