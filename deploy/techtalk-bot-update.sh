#!/usr/bin/env bash
# Wird als root durch systemd ausgefuehrt. BOT_USER bei Bedarf anpassen.
set -euo pipefail

BOT_USER="pi5torben"
PROJECT_DIRECTORY="/home/${BOT_USER}/TechTalk_Bot_"
BOT_SERVICE="techtalk-bot.service"

run_as_bot() {
    runuser -u "${BOT_USER}" -- "$@"
}

cd "${PROJECT_DIRECTORY}"
run_as_bot git fetch --quiet origin main

LOCAL_COMMIT="$(run_as_bot git rev-parse HEAD)"
REMOTE_COMMIT="$(run_as_bot git rev-parse origin/main)"

if [ "${LOCAL_COMMIT}" = "${REMOTE_COMMIT}" ]; then
    echo "TechTalk Bot ist bereits aktuell (${LOCAL_COMMIT:0:7})."
    exit 0
fi

# Nur sichere Fast-Forward-Updates erlauben. Lokale Aenderungen werden nie ueberschrieben.
if ! run_as_bot git merge-base --is-ancestor "${LOCAL_COMMIT}" "${REMOTE_COMMIT}"; then
    echo "Update abgebrochen: Lokaler und Remote-Stand haben unterschiedliche Historien."
    exit 1
fi

run_as_bot git pull --ff-only origin main
run_as_bot "${PROJECT_DIRECTORY}/.venv/bin/python" -m pip install --quiet -r requirements.txt
systemctl restart "${BOT_SERVICE}"
echo "TechTalk Bot wurde auf ${REMOTE_COMMIT:0:7} aktualisiert und neu gestartet."
