#!/bin/bash
# Paste this whole file into EC2 > Launch instance > Advanced details > User data.
# CHANGE THE NEXT LINE to your own GitHub repository first.
REPO="https://github.com/YOUR-USERNAME/YOUR-REPO.git"

set -ex
exec > /var/log/dashboard_setup.log 2>&1

# Extra memory, because the free server is small
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo "/swapfile none swap sw 0 0" >> /etc/fstab

apt-get update
apt-get install -y git python3-venv

git clone "$REPO" /opt/dashboard
cd /opt/dashboard
python3 -m venv venv
# The notebook package is only needed on your laptop
grep -v notebook requirements.txt > /tmp/server_requirements.txt
venv/bin/pip install --no-cache-dir -r /tmp/server_requirements.txt
chown -R ubuntu:ubuntu /opt/dashboard

# Keep the dashboard running, also after a restart
cat > /etc/systemd/system/dashboard.service <<'SERVICE'
[Unit]
Description=Streamlit dashboard
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/opt/dashboard
ExecStart=/opt/dashboard/venv/bin/streamlit run app.py --server.port 80 --server.address 0.0.0.0 --server.headless true
AmbientCapabilities=CAP_NET_BIND_SERVICE
Restart=always

[Install]
WantedBy=multi-user.target
SERVICE

systemctl daemon-reload
systemctl enable --now dashboard
