// Framejamb: loads ~/.config/framejamb/frame.css into Cinnamon's window
// manager, on top of the current theme.
//
// Muffin draws window frames with GTK style contexts, which take CSS from
// every style provider on the screen as well as from the theme.  This adds the
// file as such a provider and asks Muffin to restyle its frames (by emitting
// style-updated on its MetaFrames widget, which is what a theme change does)
// whenever the file changes.  When the theme changes, the stylesheet has to be
// rebuilt from the new theme's colours, so "framejamb refresh" is run.
//
// At login it is silent: it loads the frame, or, if the user chose not to
// apply the frame at login, runs "framejamb suspend" instead.
//
// Copyright (C) 2026 Eerst Consulting B.V. (https://www.eerstconsulting.com)
// GPL-3.0-or-later.

const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const GObject = imports.gi.GObject;
const Gdk = imports.gi.Gdk;
const Gtk = imports.gi.Gtk;

const CSS_NAME = "frame.css";
const PRIORITY = Gtk.STYLE_PROVIDER_PRIORITY_USER + 100;

let meta = null;
let provider = null;
let monitor = null;
let monitorId = 0;
let ifaceSettings = null;
let themeId = 0;
let timers = {};

function cssDir() {
    return Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_config_dir(), "framejamb"]));
}

function log(msg) {
    global.log("framejamb: " + msg);
}

function later(key, ms, fn) {
    if (timers[key])
        GLib.source_remove(timers[key]);
    timers[key] = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
        timers[key] = 0;
        fn();
        return GLib.SOURCE_REMOVE;
    });
}

// Make Muffin rebuild its frame styles and re-measure every frame.
function restyle() {
    for (let w of Gtk.Window.list_toplevels()) {
        if (GObject.type_name_from_instance(w) === "MetaFrames")
            w.emit("style-updated");
    }
}

function unload() {
    if (provider) {
        Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), provider);
        provider = null;
    }
}

function load() {
    unload();
    let file = cssDir().get_child(CSS_NAME);
    if (file.query_exists(null)) {
        let p = new Gtk.CssProvider();
        try {
            p.load_from_file(file);
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, PRIORITY);
            provider = p;
        } catch (e) {
            log("could not load " + file.get_path() + ": " + e.message);
        }
    }
    restyle();
}

function framejambBin() {
    let bin = meta && meta["framejamb-bin"];
    if (bin && GLib.file_test(bin, GLib.FileTest.IS_EXECUTABLE))
        return bin;
    return GLib.find_program_in_path("framejamb");
}

function run(command) {
    let bin = framejambBin();
    if (!bin) {
        log("framejamb not found; cannot run '" + command + "'");
        return;
    }
    try {
        GLib.spawn_async(null, [bin, command], null, GLib.SpawnFlags.DEFAULT, null);
    } catch (e) {
        log("could not run " + bin + ": " + e.message);
    }
}

// Rebuild the stylesheet for the current theme; the file monitor reloads it.
function refresh() {
    run("refresh");
}

function readText(path) {
    let [ok, bytes] = GLib.file_get_contents(path);
    return ok ? imports.byteArray.toString(bytes) : "";
}

// Seconds since the epoch at which this Cinnamon process started.
function cinnamonStartedAt() {
    let stat = readText("/proc/self/stat");
    let fields = stat.slice(stat.lastIndexOf(")") + 2).split(" ");
    let startTicks = parseInt(fields[19]);           // field 22: starttime
    let btime = parseInt(readText("/proc/stat").match(/^btime (\d+)$/m)[1]);
    return btime + startTicks / 100;                 // USER_HZ is 100 on Linux
}

// True when Cinnamon is starting a new login session (not restarting inside
// one) and the frame was set up before it: the user did not just apply it.
function isLogin(file) {
    if (global.session_running)
        return false;
    try {
        let info = file.query_info("time::modified", Gio.FileQueryInfoFlags.NONE, null);
        return info.get_attribute_uint64("time::modified") < cinnamonStartedAt();
    } catch (e) {
        return false;
    }
}

function wantedAtLogin() {
    try {
        let path = GLib.build_filenamev([GLib.get_user_config_dir(), "framejamb", "state.json"]);
        let settings = JSON.parse(readText(path)).settings || {};
        return settings.at_login !== false;
    } catch (e) {
        return true;
    }
}

function init(metadata) {
    meta = metadata;
}

function enable() {
    let dir = cssDir();
    try {
        dir.make_directory_with_parents(null);
    } catch (e) {
        // it exists
    }
    monitor = dir.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
    monitorId = monitor.connect("changed", (m, file, other) => {
        if (file.get_basename() === CSS_NAME || (other && other.get_basename() === CSS_NAME))
            later("load", 100, load);
    });

    ifaceSettings = new Gio.Settings({ schema_id: "org.cinnamon.desktop.interface" });
    themeId = ifaceSettings.connect("changed::gtk-theme", () => {
        refresh();
        // Muffin may restyle with the theme name it read before XSETTINGS
        // caught up; restyle again once it has.
        later("restyle", 1000, restyle);
    });

    let file = cssDir().get_child(CSS_NAME);
    if (file.query_exists(null) && isLogin(file) && !wantedAtLogin()) {
        run("suspend");     // the user opens Framejamb to turn the frame on
        return;
    }
    load();
    refresh();      // in case the theme changed while Cinnamon was not running
}

function disable() {
    for (let key in timers) {
        if (timers[key])
            GLib.source_remove(timers[key]);
    }
    timers = {};
    if (monitor) {
        monitor.disconnect(monitorId);
        monitor.cancel();
        monitor = null;
    }
    if (ifaceSettings) {
        ifaceSettings.disconnect(themeId);
        ifaceSettings = null;
    }
    unload();
    restyle();
}
