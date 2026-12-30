#!/usr/bin/env bash
set -euo pipefail
helm lint --strict chart
helm template tasks chart --set versionLabel=v2 >/dev/null
docker build -t tasks:1.0 .
export TASK_TOKEN="$(openssl rand -hex 24)"
id=$(docker run -d --read-only --cap-drop ALL -e TASK_TOKEN -p 127.0.0.1::8080 tasks:1.0)
trap 'docker rm -f "$id" >/dev/null' EXIT
url="http://$(docker port "$id" 8080/tcp)"
curl -fsS --retry 5 --retry-connrefused --retry-all-errors "$url/healthz" | grep -q '"ok"'
curl -fsS "$url/" | grep -q '"v1"'
test "$(curl -sS -o /dev/null -w '%{http_code}' "$url/tasks")" = 401
curl -fsS -H "Authorization: Bearer $TASK_TOKEN" "$url/tasks" | grep -q '"rollback"'
test "$(curl -sS -o /dev/null -w '%{http_code}' "$url/missing")" = 404
echo 'API checks passed'
