# Deploying CareDesk India on a Hostinger Ubuntu VPS

> Requires **Hostinger VPS Hosting** (Ubuntu KVM). Standard Shared/WordPress hosting does not run persistent FastAPI/`uvicorn` processes.

Replace `caredeskindia.com` below with your exact purchased domain (for example `.com` or `.in`).

---

## 1. Point Your Domain to the VPS
In Hostinger DNS settings, add **A records** pointing to your VPS IP address:
- `@` → `<YOUR_VPS_IP>`
- `www` → `<YOUR_VPS_IP>`

---

## 2. Install System Packages (SSH into VPS)
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip nginx certbot python3-certbot-nginx sqlite3 ufw
```

---

## 3. Create App User & Directory
```bash
sudo adduser --system --group --home /var/www/caredeskindia caredeskindia
sudo mkdir -p /var/www/caredeskindia/uploads
sudo chown -R caredeskindia:caredeskindia /var/www/caredeskindia
```

Upload your project files into `/var/www/caredeskindia` (for example using `git clone` or `scp`/`sftp`). Exclude local `.venv/`, `carevya.db*`, and local test files from `uploads/`.

Then create the virtual environment and install dependencies:
```bash
sudo -u caredeskindia python3 -m venv /var/www/caredeskindia/.venv
sudo -u caredeskindia /var/www/caredeskindia/.venv/bin/pip install --upgrade pip
sudo -u caredeskindia /var/www/caredeskindia/.venv/bin/pip install -r /var/www/caredeskindia/requirements.txt
```

---

## 4. Configure Production Environment Variables
```bash
sudo cp /var/www/caredeskindia/deploy/hostinger/caredeskindia.env.example /etc/caredeskindia.env
sudo nano /etc/caredeskindia.env
# Set a strong ADMIN_PASSWORD, your real WHATSAPP_NUMBER, and CONCIERGE_EMAIL!
sudo chown root:caredeskindia /etc/caredeskindia.env
sudo chmod 640 /etc/caredeskindia.env
```

---

## 5. Start the App with `systemd`
```bash
sudo cp /var/www/caredeskindia/deploy/hostinger/caredeskindia.service /etc/systemd/system/caredeskindia.service
sudo systemctl daemon-reload
sudo systemctl enable --now caredeskindia
sudo systemctl status caredeskindia
```

Check local health:
```bash
curl http://127.0.0.1:8000/api/health
# Expected: {"status":"ok","service":"caredeskindia"}
```

---

## 6. Configure Nginx & HTTPS (Let's Encrypt)
```bash
sudo cp /var/www/caredeskindia/deploy/hostinger/nginx.caredeskindia.conf /etc/nginx/sites-available/caredeskindia
sudo nano /etc/nginx/sites-available/caredeskindia   # verify domain name
sudo ln -s /etc/nginx/sites-available/caredeskindia /etc/nginx/sites-enabled/caredeskindia
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

# Enable firewall (only SSH, HTTP, HTTPS)
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable

# Issue free HTTPS certificate (auto-renewed by Certbot)
sudo certbot --nginx -d caredeskindia.com -d www.caredeskindia.com
```

---

## 7. Data Storage & Backups
While running SQLite on your VPS:
- **Database:** `/var/www/caredeskindia/carevya.db`
- **Uploaded reports:** `/var/www/caredeskindia/uploads/`

Enable Hostinger VPS automated backups **and** schedule a daily safe SQLite backup:
```bash
sudo mkdir -p /var/backups/caredeskindia
sudo chmod 700 /var/backups/caredeskindia
```
Example nightly cron (`sudo crontab -e`):
```cron
0 2 * * * sqlite3 /var/www/caredeskindia/carevya.db ".backup '/var/backups/caredeskindia/carevya-$(date +\%F).db'" && tar -czf /var/backups/caredeskindia/uploads-$(date +\%F).tar.gz -C /var/www/caredeskindia uploads && find /var/backups/caredeskindia -type f -mtime +14 -delete
```

---

## 8. Updating the App Later
After uploading new code to `/var/www/caredeskindia`:
```bash
sudo systemctl restart caredeskindia
sudo journalctl -u caredeskindia -n 50 --no-pager
```

> **Security reminder for real patient data:** Before serving real patients at scale, switch `DATABASE_URL` to PostgreSQL, move `uploads/` to encrypted private object storage (e.g., S3 or Cloudflare R2), add rate limiting and proper session auth/2FA for `/admin`, and review privacy obligations (e.g., India's DPDP Act).
