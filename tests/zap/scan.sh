#!/usr/bin/env bash
# Signs in as a made-up facilitator and points OWASP ZAP at the site. Needs Docker.
# Fails on any medium or high alert, and when the scan makes the site crash on a request.
set -euo pipefail
cd "$(dirname "$0")/../.."
out="$PWD/reports/zap"; mkdir -p "$out"; chmod 777 "$out"
export KHANYA_ENV=development KHANYA_HOSTS=localhost KHANYA_DATABASE_URL="sqlite:///$out/zap.db"
rm -f "$out"/zap.db*
uv run python -m khanya migrate
demo=$(uv run python -m khanya demo)
user=$(grep -oE 'demo-facilitator-[a-z0-9]+' <<<"$demo" | head -1)
password=${demo##*: }
uv run python -m tests.open_server 8100 > "$out/server.log" 2>&1 & server=$!
trap 'kill $server' EXIT
curl --silent --retry 20 --retry-connrefused --retry-delay 1 http://localhost:8100/health >/dev/null
cookie=$(curl --silent --include --header 'Sec-Fetch-Site: same-origin' --data-urlencode "username=$user" \
  --data-urlencode "password=$password" http://localhost:8100/signin | grep -ioE 'khanya_session=[^;]+')
sed "s|SESSION|$cookie|" tests/zap/plan.yaml > "$out/plan.yaml"
status=0
docker run --rm --network host --volume "$out:/zap/wrk" "${ZAP_IMAGE:-zaproxy/zap-stable}" zap.sh -cmd -autorun /zap/wrk/plan.yaml || status=$?
rm -f "$out/plan.yaml"
python3 - "$out/report.json" <<'PY'
import json, sys
for site in json.load(open(sys.argv[1]))["site"]:
    for alert in site["alerts"]:
        print(f"{alert['riskdesc']}: {alert['name']}")
        for i in alert["instances"][:5]:
            print(f"    {i['method']} {i['uri']}  {i['param']}  {i['attack'][:80]}  {i.get('otherinfo', '')[:200]}")
PY
if grep -A60 Traceback "$out/server.log"; then echo 'The site crashed on a request. See above.'; exit 1; fi
# ZAP's own status is 0 for clean and 2 for alerts below the level that fails the scan.
[ "$status" -eq 0 ] || [ "$status" -eq 2 ]
