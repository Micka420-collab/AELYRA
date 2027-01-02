fn main() {
    let files = ["toy.cpp", "../../../native/net/zone_link.cpp"];
    for f in files.iter().chain(&["../../../native/net/zone_link.h", "../../../native/net/wire.h", "../../../native/net/contract.h", "../../../tests/net/toy_zone.h"]) {
        println!("cargo:rerun-if-changed={f}");
    }
    cc::Build::new().cpp(true).std("c++17").opt_level(2).flag("-fno-exceptions").flag("-fno-rtti").files(files).compile("toy");
}
