# xampp-panel

[Español](README.es.md)

A control panel for XAMPP on Linux (GTK 4 + libadwaita, Python): start and stop Apache, MySQL and ProFTPD, enable start at boot and read the MySQL log. The interface is in Spanish.

**Status:** personal tool, tested on a single machine. Not affiliated with Apache Friends or the XAMPP project.

## Requirements

XAMPP in `/opt/lampp`, Python 3 with PyGObject, GTK 4 and libadwaita, polkit and systemd.

## Install

```bash
git clone https://github.com/thunderfruit/xampp-panel.git && cd xampp-panel && ./install.sh
```

`install.sh` asks for administrator rights (pkexec) to install the service and the polkit policy.

## License

[MIT](LICENSE).
