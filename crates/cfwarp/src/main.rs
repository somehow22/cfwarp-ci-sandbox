use std::env;

fn main() {
    let argv0 = env::args().next().unwrap_or_default();
    let name = argv0.rsplit('/').next().unwrap_or("cfwarp");
    match name {
        "cfwarp-direct-healthcheck" => std::process::exit(0),
        "cfwarpctl" => println!("cfwarpctl stub {}", option_env!("CFWARP_BUILD_VERSION").unwrap_or("dev")),
        _ => println!("cfwarp stub {}", option_env!("CFWARP_BUILD_VERSION").unwrap_or("dev")),
    }
}
