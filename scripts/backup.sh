#!/bin/sh
# Saves or restores the database, together with the secret that decrypts it.
#
#   docker compose run --rm backup
#   docker compose stop backend worker
#   docker compose run --rm backup restore FILE
set -eu
export PGOPTIONS='-c client_min_messages=warning'

KEY=/keys/app-secret
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

stop() {
    echo "$1" >&2
    exit 1
}

save() {
    [ -f "$KEY" ] || stop "No secret found. Start the application once before you save it."
    name="trading-$(date -u +%Y-%m-%d-%H%M%S).tar"
    pg_dump --format=custom --no-owner --file="$work/database.dump"
    cp "$KEY" "$work/app-secret"
    # A failure must not leave half a file that looks like a backup.
    tar -cf "/backups/.$name" -C "$work" database.dump app-secret
    chmod 600 "/backups/.$name"
    mv "/backups/.$name" "/backups/$name"
    echo "Saved: backups/$name"
    echo "This file holds the data and the secret that decrypts it. Keep it in a safe place."
}

restore() {
    file="/backups/$(basename "$1")"
    [ -f "$file" ] || stop "No file named $(basename "$1") in the backups folder."
    tar -xf "$file" -C "$work" database.dump app-secret || stop "This file is not a backup."
    others=$(psql -XAt -d postgres -v name="$PGDATABASE" <<'SQL'
SELECT count(*) FROM pg_stat_activity WHERE datname = :'name'
SQL
)
    [ "$others" = 0 ] || stop "The application is running. First: docker compose stop backend worker"

    # The current data is replaced only once the backup is entirely loaded.
    dropdb --if-exists --maintenance-db=postgres "${PGDATABASE}_new"
    createdb --maintenance-db=postgres "${PGDATABASE}_new"
    pg_restore --exit-on-error --no-owner --dbname="${PGDATABASE}_new" "$work/database.dump"
    psql -Xq -d postgres -v ON_ERROR_STOP=1 -v name="$PGDATABASE" \
        -v new="${PGDATABASE}_new" -v old="${PGDATABASE}_old" <<'SQL'
DROP DATABASE IF EXISTS :"old";
BEGIN;
ALTER DATABASE :"name" RENAME TO :"old";
ALTER DATABASE :"new" RENAME TO :"name";
COMMIT;
SQL
    cp "$work/app-secret" "$KEY"
    chmod 600 "$KEY"
    dropdb --maintenance-db=postgres "${PGDATABASE}_old"
    echo "Restored: $(basename "$file"). Start the application: docker compose up -V"
}

case "${1:-save}" in
    save) save ;;
    restore) [ $# -eq 2 ] || stop "Which file? docker compose run --rm backup restore FILE"; restore "$2" ;;
    *) stop "Unknown command: $1. Use save or restore." ;;
esac
