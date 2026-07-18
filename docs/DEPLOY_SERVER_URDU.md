# Proper Server Par Deploy Karna (VPS) — Roman Urdu Guide

Is guide ke baad app ek asli server par 24/7 chalegi aur aap kisi bhi
browser se `http://aapka-server-ip:8000` khol kar use karenge — password
ke saath mehfooz. Laptop ki bilkul zaroorat nahi rahegi.

## Kya chahiye

- Ek chhota VPS (DigitalOcean, Hetzner, Vultr — $4-6/month, Ubuntu 22/24)
- Us par Docker installed (neeche command hai)

## Steps (15-20 minute)

**1. VPS banayen** — provider ki site se Ubuntu wala server len,
IP address note karein, SSH se login karein.

**2. Docker install karein:**
```
curl -fsSL https://get.docker.com | sh
```

**3. Project upload karein** — apne computer se zip SCP/SFTP (FileZilla)
se server par bhejein aur extract karein, ya git use karein.

**4. `docker-compose.yml` edit karein** (`nano docker-compose.yml`):
- `APP_ENCRYPTION_KEY`: koi lambi random string (40+ characters).
  **Isay likh kar mehfooz rakhein** — yeh kho gayi toh saved Facebook
  tokens dobara connect karne parenge.
- `DASHBOARD_PASSWORD`: mazboot password — yehi browser mein poocha
  jayega.
- `ALLOWED_HOSTS`: `localhost,127.0.0.1,` ke aage apna server IP ya
  domain likhein (warna 403 milega).

**5. Chalayen:**
```
docker compose up -d --build
```
Pehli baar 3-5 minute build hota hai.

**6. Browser mein kholen:** `http://AAPKA-SERVER-IP:8000`
Username khali chhorein (ya kuch bhi), password wohi jo set kiya.

**7. Meta app update karein** — developers.facebook.com par apni app ke
Facebook Login settings mein Valid OAuth Redirect URI:
```
http://AAPKA-SERVER-IP:8000/auth/facebook/callback
```
(Domain + HTTPS ho toh `https://aapkadomain.com/auth/facebook/callback` —
Meta production apps ke liye HTTPS zaroori hota hai, neeche dekhein.)

**8. Media folders** — server par `media/images` waghera folders ban
chuke honge (docker-compose ke saath). Dashboard ke Media Folders mein
paths yeh daalein:
```
/media/images   /media/videos   /media/posted   /media/failed
```
Photos server par bhejne ke liye FileZilla (SFTP) se `media/images`
folder mein upload karein — AutoPilot khud utha lega.

## HTTPS + apna domain (recommended, Meta ke liye)

Meta Live-mode apps OAuth ke liye HTTPS mangti hain. Sab se aasan
tarika: [Caddy](https://caddyserver.com) reverse proxy — 2 line ki
config se muft SSL:
```
aapkadomain.com {
    reverse_proxy localhost:8000
}
```
Phir ALLOWED_HOSTS mein domain add karein aur Meta redirect URI https
wala rakhein.

## Rozmarra commands

```
docker compose logs -f          # live logs
docker compose restart          # restart
docker compose up -d --build    # update ke baad rebuild
```

## Security notes

- DASHBOARD_PASSWORD ke baghair app server par kabhi na chalayen
- `autopost-data` volume mein database hai — `docker compose down -v`
  KABHI na karein (data ur jayega); sirf `down` theek hai
- Backup: `docker run --rm -v autopost-studio_autopost-data:/d -v $(pwd):/b alpine cp /d/autopost.db /b/backup.db`
