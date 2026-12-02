# Deploying Postflight (Docker + Caddy on an Azure Ubuntu VM)

One Docker container runs FastAPI and serves the built frontend. Caddy sits in front for HTTPS and forwards to `127.0.0.1:8001`. Replace `postflight.example.com` below with your real hostname.

## 1. Azure portal (once)

1. **DNS name label:** VM → Overview → Public IP address → Configuration → *DNS name label* → e.g. `postflight` → Save. Your hostname is `postflight.<region>.cloudapp.azure.com`.
   - If that label is taken, use `postflight.<VM-IP>.sslip.io` instead (e.g. `postflight.20.1.2.3.sslip.io`). No setup needed; it resolves to the IP in the name.
2. **Open ports:** VM → Networking → Add inbound port rule: TCP **80** and TCP **443**, source Any, action Allow. (Port 22 should already be open for SSH.)

## 2. Install Docker and Caddy on the VM (once)

SSH in, then:

```bash
# Docker
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER      # then log out and back in

# Caddy (official apt repo)
sudo apt-get install -y debian-keyring debian-archive-keyring apt-transport-https
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt-get update && sudo apt-get install -y caddy
```

Check: `docker run --rm hello-world` and `caddy version`.

## 3. Get the code and configure Caddy (once)

```bash
git clone https://github.com/adarshnandina/post-flight.git postflight
cd postflight
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
sudo nano /etc/caddy/Caddyfile      # replace postflight.example.com with your hostname
sudo systemctl reload caddy
```

Caddy gets and renews the HTTPS certificate on its own. It needs ports 80 and 443 open and the DNS name resolving to the VM.

## 4. Deploy (first time and every update)

From the repo folder on the VM:

```bash
./deploy/update.sh
```

It pulls, builds the image, replaces the container, and checks `http://127.0.0.1:8001/api/health`. It exits with an error and prints recent logs if the check fails. Then open `https://<your-hostname>`.

## Logs and restarts

```bash
docker logs -f postflight        # app logs (Ctrl-C to stop following)
docker restart postflight        # restart the app
sudo journalctl -u caddy -n 50   # Caddy logs
sudo systemctl reload caddy      # after editing the Caddyfile
```

## Alternative: nginx already uses ports 80/443 (e.g. NetBench)

Caddy cannot bind 80/443 then. Skip the Caddy install and use nginx plus certbot.

```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo nano /etc/nginx/sites-available/postflight
```

```nginx
server {
    listen 80;
    server_name postflight.example.com;   # your hostname
    client_max_body_size 50M;

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/postflight /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d postflight.example.com
```

Certbot adds the HTTPS server block and a renewal timer. Then run `./deploy/update.sh` as in step 4.

## Notes

- The container listens on `127.0.0.1:8001` only, so it is reachable only through the reverse proxy.
- Uploads are capped at 50 MB, both in the proxy and in the API. Nothing is stored; logs are processed in memory.
