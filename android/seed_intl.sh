#!/usr/bin/env bash
# Run once by setup.sh intl, inside Ubuntu: the world robot's first settings, from the India robot's.
#   seed_intl.sh /root/clinicgrowth /root/clinicgrowth-intl
# Shared: the Google Sheet, the sender's name, business, phone, postal address, where replies go, the Google key.
# Never copied: mailboxes and passwords (the world robot has its own Gmail), LIVE and MARKETS.
FROM=$1
TO=$2
[ -f "$TO/settings.txt" ] && exit 0                    # already set up: left exactly as it is
cp "$TO/settings-example.txt" "$TO/settings.txt"
chmod 600 "$TO/settings.txt"
set_line() {   # set_line KEY VALUE: replace KEY=... or add it at the end
  local tmp="$TO/settings.txt.tmp"
  if grep -q "^$1=" "$TO/settings.txt"; then
    awk -v k="$1" -v v="$2" 'index($0, k "=") == 1 { print k "=" v; next } { print }' "$TO/settings.txt" > "$tmp"
    mv "$tmp" "$TO/settings.txt"
  else
    printf '%s=%s\n' "$1" "$2" >> "$TO/settings.txt"
  fi
  chmod 600 "$TO/settings.txt"
}
if [ -f "$FROM/settings.txt" ]; then
  for key in WR_SHEET_ID SENDER_NAME SENDER_BUSINESS SENDER_PHONE SENDER_WEBSITE POSTAL_ADDRESS NOTIFY_EMAIL; do
    value=$(grep "^$key=" "$FROM/settings.txt" | tail -n 1 | cut -d= -f2-)
    [ -n "$value" ] && set_line "$key" "$value"
  done
fi
set_line ROBOT intl
set_line MARKETS us,gb
set_line LIVE no
mkdir -p "$TO/secrets"
for f in "$FROM"/secrets/*.json; do
  [ -f "$f" ] && cp "$f" "$TO/secrets/" && chmod 600 "$TO/secrets/$(basename "$f")"
done
if [ -d "$FROM/marketing/own" ]; then
  mkdir -p "$TO/marketing/own" && cp -n "$FROM"/marketing/own/*.pdf "$TO/marketing/own/" 2>/dev/null
fi
echo "The world robot took the Google Sheet, your name and the Google key from the India robot."
echo "Its own mailbox is not set yet:  cgw settings"
true
