use num_complex::Complex64;
use std::f64::consts::{FRAC_PI_2, PI};

wit_bindgen::generate!({
    path: "wit",
    world: "scientific-implementation",
    generate_all,
});

use buildbyhansen::complex_calculator0_1_0::complex as legacy;
use exports::buildbyhansen::complex_calculator0_2_0::complex::{
    ComplexNumber, Guest, MathError, PolarNumber,
};

struct Calculator;

impl From<ComplexNumber> for Complex64 {
    fn from(z: ComplexNumber) -> Self {
        Self::new(z.re, z.im)
    }
}

impl From<Complex64> for ComplexNumber {
    fn from(z: Complex64) -> Self {
        Self { re: z.re, im: z.im }
    }
}

fn quotient(a: Complex64, b: Complex64) -> Result<Complex64, MathError> {
    if b == 0.0.into() {
        return Err(MathError::DivisionByZero);
    }
    if !a.is_finite() || !b.is_finite() {
        return Ok(a / b);
    }
    if b.im == 0.0 {
        return Ok(a.unscale(b.re));
    }
    if b.re == 0.0 {
        return Ok(Complex64::new(a.im / b.im, -a.re / b.im));
    }

    // Scale both operands before the dot products to avoid squaring large or tiny inputs.
    let b_scale = b.re.abs().max(b.im.abs());
    let a_scale = a.re.abs().max(a.im.abs());
    if a_scale == 0.0 {
        return Ok(a * b.unscale(b_scale).conj());
    }
    let unit = a.unscale(a_scale) / b.unscale(b_scale);
    let scale = a_scale / b_scale;
    Ok(if scale.is_normal() {
        unit.scale(scale)
    } else {
        unit.scale(a_scale).unscale(b_scale)
    })
}

fn logarithm(z: Complex64) -> Result<Complex64, MathError> {
    if z == 0.0.into() {
        return Err(MathError::UndefinedAtZero);
    }
    Ok(nonzero_logarithm(z))
}

fn nonzero_logarithm(z: Complex64) -> Complex64 {
    let (hi, lo) = (z.re.abs().max(z.im.abs()), z.re.abs().min(z.im.abs()));
    let log_radius = if !z.is_finite() {
        z.norm().ln()
    } else if (0.5..=2.0).contains(&hi) {
        // log1p avoids cancellation for radii near one, including log bases near one.
        0.5 * ((hi - 1.0).mul_add(hi + 1.0, lo * lo)).ln_1p()
    } else {
        hi.ln() + 0.5 * (lo / hi).powi(2).ln_1p()
    };
    Complex64::new(log_radius, z.arg())
}

fn square_root(z: Complex64) -> Complex64 {
    if z.im.is_infinite() {
        return Complex64::new(f64::INFINITY, z.im);
    }
    if z.re.is_infinite() && z.im.is_finite() {
        return if z.re.is_sign_positive() {
            Complex64::new(z.re, 0.0_f64.copysign(z.im))
        } else {
            Complex64::new(0.0, f64::INFINITY.copysign(z.im))
        };
    }
    if !z.is_finite() || z.im == 0.0 {
        return z.sqrt();
    }
    // Scale before hypot; recover the smaller component without subtracting nearly equal values.
    let scale = z.re.abs().max(z.im.abs());
    let unit = z.unscale(scale);
    let large = scale.sqrt() * ((unit.norm() + unit.re.abs()) * 0.5).sqrt();
    let small = z.im / (2.0 * large);
    if z.re >= 0.0 {
        Complex64::new(large, small)
    } else {
        Complex64::new(small.abs(), large.copysign(z.im))
    }
}

fn inverse_sinh(z: Complex64) -> Complex64 {
    if z.im == 0.0 {
        return Complex64::new(z.re.asinh(), z.im);
    }
    if z.re == 0.0 {
        if z.im.abs() > 1.0 {
            return Complex64::new(z.im.abs().acosh().copysign(z.re), FRAC_PI_2.copysign(z.im));
        }
        return Complex64::new(z.re, z.im.asin());
    }
    if z.is_finite() && z.re.abs().max(z.im.abs()) > 1.0e150 {
        let reflected = if z.re.is_sign_negative() { -z } else { z };
        let log = nonzero_logarithm(reflected);
        let value = Complex64::new(log.re + std::f64::consts::LN_2, log.im);
        return if z.re.is_sign_negative() {
            -value
        } else {
            value
        };
    }
    if z.norm() < f64::EPSILON.sqrt() {
        return z;
    }
    if z.re.is_sign_negative() {
        -(-z).asinh()
    } else {
        z.asinh()
    }
}

fn tangent(z: Complex64) -> Complex64 {
    if z.im == 0.0 {
        return Complex64::new(z.re.tan(), z.im);
    }
    if !z.re.is_finite() || z.im.is_nan() {
        return z.tan();
    }
    let (sin, cos) = z.re.sin_cos();
    if z.im.abs() > 20.0 {
        let decay = (-2.0 * z.im.abs()).exp();
        return Complex64::new(4.0 * sin * cos * decay, 1.0_f64.copysign(z.im));
    }
    let sinh = z.im.sinh();
    let denominator = cos * cos + sinh * sinh;
    Complex64::new(sin * cos / denominator, sinh * z.im.cosh() / denominator)
}

impl Guest for Calculator {
    fn add(a: ComplexNumber, b: ComplexNumber) -> ComplexNumber {
        let result = legacy::add(
            legacy::ComplexNumber { re: a.re, im: a.im },
            legacy::ComplexNumber { re: b.re, im: b.im },
        );
        ComplexNumber {
            re: result.re,
            im: result.im,
        }
    }

    fn subtract(a: ComplexNumber, b: ComplexNumber) -> ComplexNumber {
        (Complex64::from(a) - Complex64::from(b)).into()
    }

    fn multiply(a: ComplexNumber, b: ComplexNumber) -> ComplexNumber {
        (Complex64::from(a) * Complex64::from(b)).into()
    }

    fn divide(a: ComplexNumber, b: ComplexNumber) -> Result<ComplexNumber, MathError> {
        quotient(a.into(), b.into()).map(Into::into)
    }

    fn negate(z: ComplexNumber) -> ComplexNumber {
        (-Complex64::from(z)).into()
    }

    fn conjugate(z: ComplexNumber) -> ComplexNumber {
        Complex64::from(z).conj().into()
    }

    fn reciprocal(z: ComplexNumber) -> Result<ComplexNumber, MathError> {
        quotient(1.0.into(), z.into()).map(Into::into)
    }

    fn modulus(z: ComplexNumber) -> f64 {
        Complex64::from(z).norm()
    }

    fn argument(z: ComplexNumber) -> f64 {
        Complex64::from(z).arg()
    }

    fn real(z: ComplexNumber) -> f64 {
        z.re
    }

    fn imag(z: ComplexNumber) -> f64 {
        z.im
    }

    fn to_polar(z: ComplexNumber) -> PolarNumber {
        let (radius, angle) = Complex64::from(z).to_polar();
        PolarNumber { radius, angle }
    }

    fn from_polar(radius: f64, angle: f64) -> Result<ComplexNumber, MathError> {
        if !radius.is_finite() || radius < 0.0 || !angle.is_finite() {
            return Err(MathError::InvalidPolarCoordinates);
        }
        Ok(Complex64::from_polar(radius, angle).into())
    }

    fn square(z: ComplexNumber) -> ComplexNumber {
        let z = Complex64::from(z);
        (z * z).into()
    }

    fn cube(z: ComplexNumber) -> ComplexNumber {
        let z = Complex64::from(z);
        (z * z * z).into()
    }

    fn pow(z: ComplexNumber, exponent: ComplexNumber) -> Result<ComplexNumber, MathError> {
        let z = Complex64::from(z);
        let exponent = Complex64::from(exponent);
        if exponent.im == 0.0 {
            return Self::pow_real(z.into(), exponent.re);
        }
        Ok((exponent * logarithm(z)?).exp().into())
    }

    fn pow_real(z: ComplexNumber, exponent: f64) -> Result<ComplexNumber, MathError> {
        let z = Complex64::from(z);
        let value = if exponent == 0.0 {
            1.0.into()
        } else if z == 0.0.into() {
            if exponent > 0.0 {
                0.0.into()
            } else {
                return Err(MathError::UndefinedAtZero);
            }
        } else if z.im == 0.0 && (z.re > 0.0 || (z.re < 0.0 && exponent.fract() == 0.0)) {
            let real = z.re.powf(exponent);
            let negative = exponent.is_sign_negative()
                ^ real.is_sign_negative()
                ^ z.re.is_sign_negative()
                ^ z.im.is_sign_negative();
            Complex64::new(real, if negative { -0.0 } else { 0.0 })
        } else if exponent.fract() == 0.0 && exponent.abs() <= f64::from(u32::MAX) {
            let base = if exponent < 0.0 {
                quotient(1.0.into(), z)?
            } else {
                z
            };
            base.powu(exponent.abs() as u32)
        } else {
            logarithm(z)?.scale(exponent).exp()
        };
        Ok(value.into())
    }

    fn sqrt(z: ComplexNumber) -> ComplexNumber {
        square_root(z.into()).into()
    }

    fn nth_root(z: ComplexNumber, degree: u32) -> Result<Vec<ComplexNumber>, MathError> {
        if !(1..=1024).contains(&degree) {
            return Err(MathError::InvalidRootDegree);
        }
        let root = match degree {
            1 => return Ok(vec![z]),
            _ if Complex64::from(z) == 0.0.into() => return Ok(vec![z; degree as usize]),
            2 => {
                let principal = square_root(z.into());
                return Ok(vec![principal.into(), (-principal).into()]);
            }
            _ => logarithm(z.into())?.unscale(f64::from(degree)),
        };
        let radius = root.re.exp();
        let step = std::f64::consts::TAU / f64::from(degree);
        Ok((0..degree)
            .map(|k| Complex64::from_polar(radius, root.im + f64::from(k) * step).into())
            .collect())
    }

    fn exp(z: ComplexNumber) -> ComplexNumber {
        if z.im == 0.0 {
            return ComplexNumber {
                re: z.re.exp(),
                im: z.im,
            };
        }
        Complex64::from(z).exp().into()
    }

    fn ln(z: ComplexNumber) -> Result<ComplexNumber, MathError> {
        logarithm(z.into()).map(Into::into)
    }

    fn log10(z: ComplexNumber) -> Result<ComplexNumber, MathError> {
        Ok(logarithm(z.into())?.unscale(std::f64::consts::LN_10).into())
    }

    fn log(z: ComplexNumber, base: ComplexNumber) -> Result<ComplexNumber, MathError> {
        let base = Complex64::from(base);
        if !base.is_finite() || base == 0.0.into() || base == 1.0.into() {
            return Err(MathError::InvalidLogBase);
        }
        quotient(logarithm(z.into())?, logarithm(base)?).map(Into::into)
    }

    fn sin(z: ComplexNumber) -> ComplexNumber {
        Complex64::from(z).sin().into()
    }
    fn cos(z: ComplexNumber) -> ComplexNumber {
        Complex64::from(z).cos().into()
    }
    fn tan(z: ComplexNumber) -> ComplexNumber {
        tangent(z.into()).into()
    }
    fn asin(z: ComplexNumber) -> ComplexNumber {
        let w = inverse_sinh(Complex64::new(-z.im, z.re));
        ComplexNumber {
            re: w.im,
            im: -w.re,
        }
    }
    fn acos(z: ComplexNumber) -> ComplexNumber {
        if z.im == 0.0 && z.re.abs() <= 1.0 {
            return ComplexNumber {
                re: z.re.acos(),
                im: -z.im,
            };
        }
        let w = Self::asin(z);
        ComplexNumber {
            re: FRAC_PI_2 - w.re,
            im: -w.im,
        }
    }
    fn atan(z: ComplexNumber) -> ComplexNumber {
        let w = Self::atanh(ComplexNumber {
            re: -z.im,
            im: z.re,
        });
        ComplexNumber {
            re: w.im,
            im: -w.re,
        }
    }
    fn sinh(z: ComplexNumber) -> ComplexNumber {
        Complex64::from(z).sinh().into()
    }
    fn cosh(z: ComplexNumber) -> ComplexNumber {
        Complex64::from(z).cosh().into()
    }
    fn tanh(z: ComplexNumber) -> ComplexNumber {
        let w = tangent(Complex64::new(-z.im, z.re));
        ComplexNumber {
            re: w.im,
            im: -w.re,
        }
    }
    fn asinh(z: ComplexNumber) -> ComplexNumber {
        inverse_sinh(z.into()).into()
    }
    fn acosh(z: ComplexNumber) -> ComplexNumber {
        if z.im == 0.0 {
            if z.re >= 1.0 {
                return ComplexNumber {
                    re: z.re.acosh(),
                    im: z.im,
                };
            }
            if z.re <= -1.0 {
                return ComplexNumber {
                    re: (-z.re).acosh(),
                    im: PI.copysign(z.im),
                };
            }
            return ComplexNumber {
                re: 0.0,
                im: z.re.acos().copysign(z.im),
            };
        }
        inverse_sinh(square_root(Complex64::new((z.re - 1.0) * 0.5, z.im * 0.5)))
            .scale(2.0)
            .into()
    }
    fn atanh(z: ComplexNumber) -> ComplexNumber {
        if z.im == 0.0 {
            let x = z.re.abs();
            if x > 1.0 {
                let re = 0.5 * (2.0 / (x - 1.0)).ln_1p();
                return ComplexNumber {
                    re: re.copysign(z.re),
                    im: FRAC_PI_2.copysign(z.im),
                };
            }
            return ComplexNumber {
                re: z.re.atanh(),
                im: z.im,
            };
        }
        let value = Complex64::from(z);
        if value.norm() < f64::EPSILON.sqrt() {
            return z;
        }
        value.atanh().into()
    }

    fn is_finite(z: ComplexNumber) -> bool {
        Complex64::from(z).is_finite()
    }
    fn is_infinite(z: ComplexNumber) -> bool {
        Complex64::from(z).is_infinite()
    }
    fn is_nan(z: ComplexNumber) -> bool {
        Complex64::from(z).is_nan()
    }
}

export!(Calculator);
