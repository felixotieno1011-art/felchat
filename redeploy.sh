#!/usr/bin/env bash
read -rsp "Render API key: " KEY; echo
curl -s -X POST "https://api.render.com/v1/services/srv-dca5klu8bjmc73910odg/deploys" \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"clearCache":"do_not_clear"}' | head -c 400
echo
