#!/bin/sh
# Starts as root only to hand over the folder of the secret, which older versions
# and a restored backup leave to root. The program itself runs without any right.
set -eu
chown -R app:app /keys
chmod 700 /keys
exec setpriv --reuid=app --regid=app --init-groups --no-new-privs --inh-caps=-all --bounding-set=-all "$@"
