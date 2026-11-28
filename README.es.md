# xampp-panel

[English](README.md)

Panel de control para XAMPP en Linux (GTK 4 + libadwaita, Python): inicia/detiene Apache, MySQL y ProFTPD, activa el inicio automatico y muestra el log de MySQL.

Requisitos: XAMPP en `/opt/lampp`, Python 3 con PyGObject, GTK 4 y libadwaita, polkit y systemd.

Instalar: `git clone https://github.com/thunderfruit/xampp-panel.git && cd xampp-panel && ./install.sh`

**Estado:** herramienta personal, probada en un solo equipo. `install.sh` pide permisos de administrador (pkexec) para instalar el servicio y la política de polkit.

No está afiliada a Apache Friends ni al proyecto XAMPP.

## Licencia

[MIT](LICENSE).
