sudo apt update
apt list --upgradable
sudo apt upgrade --fix-missing --fix-broken

sudo apt autoremove --purge
sudo apt autoclean
sudo apt purge pname

sudo dpkg -i pfile.deb

deno upgrade

pnpm self-update
pnpm update -g
pnpm update -g --latest
pnpm approve-builds -g

pnpm add -g pname

fuser -k PORT/tcp

~/topkit/devices/touchpad-toggle.sh

sudo systemctl start warp-svc.service

python3 ~/topkit/dev/git-repo-lite.py update .

ath11k_pci
sudo modprobe ath11k_pci
