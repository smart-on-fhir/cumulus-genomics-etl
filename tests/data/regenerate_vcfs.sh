#!/usr/bin/env bash
set -euo pipefail

for vcf in *.vcf; do
  [ -e "$vcf" ] || continue

  gz="${vcf}.gz"
  tbi="${gz}.tbi"

  rm -f "$gz" "$tbi"
  bgzip -c "$vcf" > "$gz"
  tabix -p vcf "$gz"
done
