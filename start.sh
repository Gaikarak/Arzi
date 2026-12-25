# Starts Arzi in its image. A host mounts its disk as root, so hand that folder to Arzi's own user first and then go on
# without root's rights.
set -e
if [ "$(id -u)" = 0 ]; then
  folder="$(dirname "$ARZI_DB")"
  mkdir -p "$folder"
  chown -R arzi "$folder"
  exec setpriv --reuid=arzi --regid=arzi --clear-groups sh "$0"
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-7860}" --no-server-header --timeout-graceful-shutdown 10
