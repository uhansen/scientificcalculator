wit_bindgen::generate!({
    path: "wit",
    world: "calculator-cli",
    generate_all,
});

use buildbyhansen::the_calculator::calculator::calculate;

fn main() {
    println!("Scientific Calculator — type 'q' to quit");
    println!("Supported: add  subtract  multiply  divide  sin  cos  tan  arctan");
    println!("           mod  div  e  ln  sum  avg");
    println!("Complex:   cadd  csub  cmul  cdiv  cpow  clog (re1,im1,re2,im2)");
    println!("           cneg  conj  crecip  cabs  carg  cre  cim  cpolar (re,im)");
    println!("           csquare  ccube  csqrt  cexp  cln  clog10 (re,im)");
    println!("           csin  ccos  ctan  casin  cacos  catan (re,im)");
    println!("           csinh  ccosh  ctanh  casinh  cacosh  catanh (re,im)");
    println!("           cisfinite  cisinfinite  cisnan (re,im)");
    println!("           cfrompolar(radius,radians)  cpowreal(re,im,x)  cnthroot(re,im,n)");
    println!("           Complex angles are in radians.");
    println!();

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
