#!/usr/bin/env bash
# Mở <tên miền> -> 127.0.0.1:8774. Chạy: sudo bash scripts/cai-nginx.sh [gs2.mm.net.vn]   Gỡ: thêm --undo ở cuối
# DNS (Cloudflare): AAAA gs2 -> 2405:4800:1f00:b00::3d, Proxied
set -euo pipefail
HOST=${1:-gs2.mm.net.vn}
[[ $HOST =~ ^[a-z0-9-]+\.mm\.net\.vn$ ]] || { echo "Tên miền phải thuộc mm.net.vn"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Cần chạy bằng sudo"; exit 1; }
AV=/etc/nginx/sites-available/$HOST; EN=/etc/nginx/sites-enabled/$HOST
if [ "${2:-}" = --undo ]; then grep -q '# gstt-mo' "$AV" && rm -f "$EN" "$AV" && nginx -t && systemctl reload nginx && echo "Đã gỡ"; exit; fi
if [ -e "$AV" ] || [ -e "$EN" ]; then echo "$HOST đã có cấu hình, không ghi đè"; exit 1; fi
cat > "$AV" <<EOF
# gstt-mo
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name $HOST;
    ssl_certificate     /etc/ssl/cloudflare/mm.net.vn.pem;
    ssl_certificate_key /etc/ssl/cloudflare/mm.net.vn.key;
    ssl_protocols       TLSv1.2 TLSv1.3;
    access_log /var/log/nginx/gstt-access.log;
    error_log  /var/log/nginx/gstt-error.log;
    client_max_body_size 21m;
    add_header X-Robots-Tag "noindex, nofollow" always;
    location / {
        proxy_pass http://127.0.0.1:8774;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_read_timeout 180s;
    }
}
EOF
ln -s "$AV" "$EN"
if ! nginx -t; then rm -f "$EN" "$AV"; echo "Lỗi cấu hình, đã hoàn tác"; exit 1; fi
systemctl reload nginx; sleep 1
curl -ks -o /dev/null -w "$HOST: %{http_code} (đúng là 200, trang đăng nhập)\n" --resolve "$HOST:443:[2405:4800:1f00:b00::3d]" "https://$HOST/"
