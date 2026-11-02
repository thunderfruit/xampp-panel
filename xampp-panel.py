#!/usr/bin/env python3
"""Panel de control de XAMPP al estilo del de Windows (GTK4, escala con GNOME)."""
import os
import subprocess
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

CTL = "/usr/local/libexec/xampp-ctl"
L = "/opt/lampp"
MYSQL_LOG = None  # solo legible por root: se lee vía xampp-ctl mysqllog
MODULES = [
    {"name": "Apache", "key": "apache", "pattern": "^/opt/lampp/bin/httpd", "ports": [80, 443],
     "admin": "http://localhost/",
     "configs": [("httpd.conf", f"{L}/etc/httpd.conf"),
                 ("httpd-ssl.conf", f"{L}/etc/extra/httpd-ssl.conf"),
                 ("httpd-xampp.conf", f"{L}/etc/extra/httpd-xampp.conf"),
                 ("php.ini", f"{L}/etc/php.ini")],
     "logs": [("error_log", f"{L}/logs/error_log"),
              ("access_log", f"{L}/logs/access_log"),
              ("php_error_log", f"{L}/logs/php_error_log"),
              ("ssl_request_log", f"{L}/logs/ssl_request_log")]},
    {"name": "MySQL", "key": "mysql", "pattern": "^/opt/lampp/sbin/mysqld", "ports": [3306],
     "admin": "http://localhost/phpmyadmin/",
     "configs": [("my.cnf", f"{L}/etc/my.cnf"),
                 ("phpMyAdmin config.inc.php", f"{L}/phpmyadmin/config.inc.php")],
     "logs": [("mysql_error.log", MYSQL_LOG)]},
    {"name": "ProFTPD", "key": "ftp", "pattern": "^proftpd", "ports": [21],
     "admin": None,
     "configs": [("proftpd.conf", f"{L}/etc/proftpd.conf")],
     "logs": [("start.err", f"{L}/var/proftpd/start.err")]},
]
ORANGE = "#fb7a24"
CSS = f"""
:root {{ --accent-bg-color: {ORANGE}; --accent-color: #e8661a; }}
@define-color accent_bg_color {ORANGE};
@define-color accent_color #e8661a;
.xampp {{ font-size: 1.15em; }}
.xampp headerbar {{ background: {ORANGE}; color: white; box-shadow: none; }}
.xampp headerbar button {{ color: white; }}
.module {{ padding: 6px 14px; border-radius: 6px; font-weight: bold; }}
.module.running {{ background: alpha(#2ec27e, 0.28); }}
.dot-on {{ color: #2ec27e; }}
.dot-off {{ color: #c01c28; }}
.dim {{ opacity: 0.7; }}
""".encode()


def sh(*argv):
    return subprocess.run(argv, capture_output=True, text=True).stdout


def first_line(*argv):
    try:
        return sh(*argv).splitlines()[0]
    except (OSError, IndexError):
        return "?"


def versions():
    apache = first_line(f"{L}/bin/httpd", "-v").split("/")[-1].split()[0]
    php = first_line(f"{L}/bin/php", "-v").split()[1]
    maria = first_line(f"{L}/bin/mysql", "--version").split("Distrib ")[-1].split("-")[0]
    return f"Apache {apache} · PHP {php} · MariaDB {maria}"


def listening():
    """[(puerto, dirección, proceso)] de los puertos TCP en escucha."""
    rows = []
    for line in sh("ss", "-ltnpH").splitlines():
        cols = line.split()
        if len(cols) >= 4:
            addr, port = cols[3].rsplit(":", 1)
            rows.append((int(port), addr, cols[5] if len(cols) > 5 else ""))
    return rows


def service_state(key):
    return sh("systemctl", "is-enabled", f"xampp@{key}.service").strip()


def text_view():
    view = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                        wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=12,
                        right_margin=12, top_margin=10, bottom_margin=10)
    return view, Gtk.ScrolledWindow(child=view, vexpand=True)


def menu_button(label, items, callback):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    pop = Gtk.Popover(child=box)
    for text, value in items:
        b = Gtk.Button(label=text, css_classes=["flat"])
        b.get_child().set_xalign(0)
        b.connect("clicked", lambda _, t=text, v=value: (pop.popdown(), callback(t, v)))
        box.append(b)
    return Gtk.MenuButton(label=label, popover=pop)


class Panel(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="XAMPP Control Panel",
                         default_width=1150, default_height=760)
        self.add_css_class("xampp")
        self.busy = False

        header = Adw.HeaderBar(title_widget=Adw.WindowTitle(
            title="XAMPP Control Panel", subtitle=versions()))
        header.pack_start(Gtk.Image(icon_name="xampp", pixel_size=28))
        menu = Gio.Menu()
        menu.append("Acerca de", "win.about")
        menu.append("Salir", "app.quit")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu))
        about = Gio.SimpleAction(name="about")
        about.connect("activate", lambda *_: self.show_about())
        self.add_action(about)

        tools = Gtk.Box(spacing=8, margin_top=14, margin_start=18, margin_end=18)
        for label, cb, css in [("Iniciar todo", self.start_all, "suggested-action"),
                               ("Detener todo", self.stop_all, None)]:
            b = Gtk.Button(label=label, css_classes=[css] if css else [])
            b.connect("clicked", lambda _, f=cb: f())
            tools.append(b)
        tools.append(Gtk.Box(hexpand=True))
        for label, icon, cb in [("Netstat", "network-wired-symbolic", self.show_netstat),
                                ("Shell", "utilities-terminal-symbolic", self.open_shell),
                                ("htdocs", "folder-symbolic", lambda: self.open_uri(f"{L}/htdocs"))]:
            b = Gtk.Button(child=Adw.ButtonContent(label=label, icon_name=icon))
            b.connect("clicked", lambda _, f=cb: f())
            tools.append(b)

        grid = Gtk.Grid(column_spacing=16, row_spacing=12, margin_top=14, margin_bottom=14,
                        margin_start=18, margin_end=18)
        heads = ["Servicio", "", "Módulo", "PID(s)", "Puerto(s)", "RAM", "Acciones"]
        for col, text in enumerate(heads):
            grid.attach(Gtk.Label(label=text, xalign=0, css_classes=["heading"]),
                        col, 0, 4 if text == "Acciones" else 1, 1)

        self.rows = []
        for r, m in enumerate(MODULES, start=1):
            row = dict(m, pids=[])
            row["service"] = Gtk.CheckButton(
                halign=Gtk.Align.CENTER,
                tooltip_text="Iniciar este módulo automáticamente al encender el PC")
            row["service_handler"] = row["service"].connect("toggled", self.on_service, row)
            row["dot"] = Gtk.Label(label="●")
            row["module"] = Gtk.Label(label=m["name"], xalign=0, width_chars=9,
                                      css_classes=["module"])
            row["pid_lbl"] = Gtk.Label(xalign=0, width_chars=12)
            row["ram_lbl"] = Gtk.Label(xalign=0, width_chars=8, css_classes=["dim"])
            row["toggle"] = Gtk.Button(width_request=120)
            row["toggle"].connect("clicked", self.on_toggle, row)
            admin = Gtk.Button(label="Admin", sensitive=m["admin"] is not None)
            admin.connect("clicked", lambda _, u=m["admin"]: self.open_uri(u))
            config = menu_button("Config", m["configs"], lambda _, p: self.edit_config(p))
            logs = menu_button("Logs", m["logs"], self.show_log)
            ports = Gtk.Label(label=", ".join(map(str, m["ports"])), xalign=0)
            for col, w in enumerate([row["service"], row["dot"], row["module"], row["pid_lbl"],
                                     ports, row["ram_lbl"], row["toggle"], admin, config, logs]):
                grid.attach(w, col, r, 1, 1)
            self.rows.append(row)

        table = Adw.Bin(child=grid, css_classes=["card"], margin_start=18, margin_end=18,
                        margin_top=12)
        self.logview, scroller = text_view()
        self.log_scroller = scroller
        log_card = Adw.Bin(child=scroller, css_classes=["card"], margin_start=18,
                           margin_end=18, margin_top=14, margin_bottom=18, vexpand=True)
        buf = self.logview.get_buffer()
        for tag, color in [("time", "#888888"), ("ok", "#2ec27e"), ("error", "#e01b24"),
                           ("warn", ORANGE)]:
            buf.create_tag(tag, foreground=color)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w in (tools, table, log_card):
            box.append(w)
        view = Adw.ToolbarView(content=box)
        view.add_top_bar(header)
        self.set_content(view)

        self.log("Panel de XAMPP listo")
        if not os.path.exists(CTL):
            self.log(f"Falta {CTL}: instala los archivos de sistema del panel", "error")
        self.refresh()
        self.refresh_services()
        GLib.timeout_add_seconds(2, self.refresh)

    # --- estado ---
    def refresh(self):
        for row in self.rows:
            row["pids"] = sh("pgrep", "-f", row["pattern"]).split()
            on = bool(row["pids"])
            row["dot"].set_css_classes(["dot-on" if on else "dot-off"])
            row["module"].set_css_classes(["module", "running"] if on else ["module"])
            extra = f" (+{len(row['pids']) - 1})" if len(row["pids"]) > 1 else ""
            row["pid_lbl"].set_label(row["pids"][0] + extra if on else "")
            rss = sh("ps", "-o", "rss=", "-p", ",".join(row["pids"])).split() if on else []
            row["ram_lbl"].set_label(f"{sum(map(int, rss)) / 1024:.0f} MB" if rss else "")
            if row["toggle"].get_sensitive():
                row["toggle"].set_label("Detener" if on else "Iniciar")
                row["toggle"].set_css_classes(["destructive-action"] if on else ["suggested-action"])
        return True

    def refresh_services(self):
        for row in self.rows:
            state = service_state(row["key"])
            with row["service"].handler_block(row["service_handler"]):
                row["service"].set_active(state == "enabled")
            row["service"].set_sensitive(state in ("enabled", "disabled"))

    # --- acciones ---
    def on_toggle(self, button, row):
        if row["pids"]:
            self.run([CTL, "stop" + row["key"]], row["name"], button)
            return
        if self.ports_free(row):
            self.run([CTL, "start" + row["key"]], row["name"], button)

    def ports_free(self, row):
        busy = {p: proc for p, _, proc in listening()}
        taken = [p for p in row["ports"] if p in busy]
        for p in taken:
            who = busy[p] or "otro programa (de root)"
            self.log(f"{row['name']}: el puerto {p} ya está en uso por {who}", "error")
        return not taken

    def on_service(self, check, row):
        action = ("enable" if check.get_active() else "disable") + row["key"]
        self.run([CTL, action], row["name"], check, on_done=self.refresh_services)

    def start_all(self):
        self.run_chain([([CTL, "start" + r["key"]], r["name"]) for r in self.rows
                        if not r["pids"] and self.ports_free(r)])

    def stop_all(self):
        self.run_chain([([CTL, "stop" + r["key"]], r["name"]) for r in self.rows if r["pids"]])

    def run_chain(self, jobs):
        if jobs:
            argv, label = jobs[0]
            self.run(argv, label, on_done=lambda: self.run_chain(jobs[1:]))

    def run(self, argv, label, widget=None, on_done=None, quiet=False, on_output=None):
        if not quiet:
            self.log(f"{label}: {argv[1]}...")
        if widget:
            widget.set_sensitive(False)
        try:
            proc = Gio.Subprocess.new(["pkexec", *argv], Gio.SubprocessFlags.STDOUT_PIPE
                                      | Gio.SubprocessFlags.STDERR_MERGE)
        except GLib.Error as e:
            self.log(f"{label}: {e.message}", "error")
            if widget:
                widget.set_sensitive(True)
            return

        def done(p, res):
            _, out, _ = p.communicate_utf8_finish(res)
            if on_output:
                on_output(out or "")
            else:
                for line in (out or "").splitlines():
                    line = line.strip()
                    if line and "egrep" not in line:  # XAMPP usa egrep obsoleto
                        kind = "error" if "fail" in line or "rror" in line else \
                               "ok" if line.endswith("ok.") or "already" in line else None
                        self.log(f"{label}: {line}", kind)
            if not p.get_successful():
                self.log(f"{label}: falló (código {p.get_exit_status()})", "error")
            if widget:
                widget.set_sensitive(True)
            self.refresh()
            if on_done:
                on_done()

        proc.communicate_utf8_async(None, None, done)

    # --- herramientas ---
    def open_uri(self, target):
        uri = target if "://" in target else Gio.File.new_for_path(target).get_uri()
        try:
            Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error as e:
            self.log(f"No se pudo abrir {target}: {e.message}", "error")

    def spawn(self, *argv):
        try:
            Gio.Subprocess.new(list(argv), Gio.SubprocessFlags.NONE)
        except GLib.Error as e:
            self.log(f"No se pudo ejecutar {argv[0]}: {e.message}", "error")

    def edit_config(self, path):
        # admin:// pide la contraseña al guardar, porque los archivos son de root
        self.spawn("gnome-text-editor", "admin://" + path)
        self.log(f"Abriendo {path} (reinicia el módulo tras guardar cambios)")

    def open_shell(self):
        self.spawn("ptyxis", "--new-window", "-d", f"{L}/htdocs", "--",
                   "env", f"PATH={L}/bin:{os.environ.get('PATH', '')}", "bash")

    def text_dialog(self, title, text, actions=()):
        view, scroller = text_view()
        view.get_buffer().set_text(text)
        header = Adw.HeaderBar()
        for icon, tip, cb in actions:
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", lambda _, f=cb: f(view))
            header.pack_start(b)
        tv = Adw.ToolbarView(content=scroller)
        tv.add_top_bar(header)
        dialog = Adw.Dialog(title=title, child=tv, content_width=1000, content_height=650)
        dialog.present(self)
        GLib.idle_add(lambda: view.scroll_to_iter(view.get_buffer().get_end_iter(), 0, False, 0, 0)
                      and False)
        return view

    def show_log(self, name, path):
        def load(view):
            if path is None:
                self.run([CTL, "mysqllog"], "MySQL", quiet=True,
                         on_output=lambda out: view.get_buffer().set_text(out or "(vacío)"))
                return
            try:
                with open(path, errors="replace") as f:
                    view.get_buffer().set_text("".join(f.readlines()[-300:]) or "(vacío)")
            except OSError as e:
                view.get_buffer().set_text(str(e))

        actions = [("view-refresh-symbolic", "Recargar", load)]
        if path:
            actions.append(("document-open-symbolic", "Abrir en el editor",
                            lambda _: self.open_uri(path)))
        load(self.text_dialog(name, "Cargando…", actions))

    def show_netstat(self):
        xampp = {p: m["name"] for m in MODULES for p in m["ports"]}
        lines = [f"{'Puerto':>7}  {'Dirección':<22} {'Módulo XAMPP':<14} Proceso"]
        for port, addr, proc in sorted(set(listening())):
            lines.append(f"{port:>7}  {addr:<22} {xampp.get(port, ''):<14} {proc}")
        lines.append("\n(Los procesos de root aparecen sin nombre.)")
        self.text_dialog("Netstat: puertos en escucha", "\n".join(lines))

    def show_about(self):
        Adw.AboutDialog(application_name="XAMPP Control Panel", application_icon="xampp",
                        version="8.2.12", developer_name="Panel para Linux (GTK4)",
                        comments=versions(), website="https://www.apachefriends.org",
                        license_type=Gtk.License.GPL_2_0).present(self)

    def log(self, msg, kind=None):
        buf = self.logview.get_buffer()
        buf.insert_with_tags_by_name(buf.get_end_iter(), time.strftime("%H:%M:%S  "), "time")
        end = buf.get_end_iter()
        if kind:
            buf.insert_with_tags_by_name(end, msg + "\n", kind)
        else:
            buf.insert(end, msg + "\n")
        adj = self.log_scroller.get_vadjustment()
        GLib.idle_add(lambda: adj.set_value(adj.get_upper()))


def main():
    app = Adw.Application(application_id="org.apachefriends.XamppPanel")

    def activate(a):
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(
            os.path.expanduser("~/.local/share/icons/hicolor"))
        (a.get_active_window() or Panel(a)).present()

    quit_action = Gio.SimpleAction(name="quit")
    quit_action.connect("activate", lambda *_: app.quit())
    app.add_action(quit_action)
    app.set_accels_for_action("app.quit", ["<Control>q"])
    app.connect("activate", activate)
    app.run()


if __name__ == "__main__":
    main()
