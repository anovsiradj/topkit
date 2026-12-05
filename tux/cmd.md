sudo apt update
apt list --upgradable
sudo apt upgrade --fix-missing --fix-broken

sudo apt autoremove --purge
sudo apt autoclean
sudo apt purge pname

sudo dpkg -i pfile.deb

fuser -k PORT/tcp

~/topkit/devices/touchpad-toggle.sh

sudo systemctl start warp-svc.service

py ~/topkit/dev/git-repo-lite.py update .

ath11k_pci
sudo modprobe ath11k_pci
