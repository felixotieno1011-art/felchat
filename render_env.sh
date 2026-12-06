#!/usr/bin/env bash
read -rsp "Render API key: " KEY; echo
read -rp  "Service ID (srv-...): " SID
read -rp  "Redis internal URL: " REDIS
JWT=$(openssl rand -hex 32)

setvar () {
  code=$(curl -s -o /tmp/out.txt -w "%{http_code}" -X PUT \
    "https://api.render.com/v1/services/$SID/env-vars/$1" \
    -H "Authorization: Bearer $KEY" \
    -H "Content-Type: application/json" \
    -d "{\"value\":\"$2\"}")
  echo "$1 -> HTTP $code"
  if [ "$code" -ge 300 ]; then cat /tmp/out.txt; echo; fi
  return 0
}

setvar PYTHON_VERSION 3.12.7
setvar ENVIRONMENT production
setvar JWT_SECRET "$JWT"
setvar REDIS_URL "$REDIS"

echo "Starting deploy..."
curl -s -X POST "https://api.render.com/v1/services/$SID/deploys" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" -d '{}' | head -c 300; echo
