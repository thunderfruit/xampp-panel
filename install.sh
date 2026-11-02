#!/bin/sh
# Instala el panel en el usuario actual y las piezas de root con pkexec. Requiere XAMPP en /opt/lampp.
set -e
D=$(cd "$(dirname "$0")" && pwd)
pkexec sh -c "install -m755 '$D/xampp-ctl' /usr/local/libexec/xampp-ctl &&
  install -m644 '$D/org.apachefriends.xampp.policy' /usr/share/polkit-1/actions/ &&
  install -m644 '$D/xampp@.service' /etc/systemd/system/ && systemctl daemon-reload"
mkdir -p ~/.local/share/applications ~/.local/share/icons/hicolor/64x64/apps
install -m644 "$D/xampp.png" ~/.local/share/icons/hicolor/64x64/apps/xampp.png
sed "s|XAMPP_PANEL_PATH|$D/xampp-panel.py|" "$D/org.apachefriends.XamppPanel.desktop" > ~/.local/share/applications/org.apachefriends.XamppPanel.desktop
echo "Listo: busca 'XAMPP Control Panel' en el menu."
