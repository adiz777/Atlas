// The ATLAS desktop application.
//
// The release build is a Windows GUI subsystem binary so that no console
// window appears behind the application; the debug build keeps the console
// so that `cargo run` shows the log output.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    atlas_desktop_lib::run()
}
