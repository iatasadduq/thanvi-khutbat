#!/bin/bash
# Download the reference texts used by tools/arabic.py into reference/ (not committed; ~60 MB).
# Qur'an (Indo-Pak and simple script) and nine hadith collections, from the public-domain
# fawazahmed0/quran-api and fawazahmed0/hadith-api projects.
set -e
cd "$(dirname "$0")/.." && mkdir -p reference && cd reference
for e in ara-quranindopak ara-quransimple; do
  curl -sSL -o $e.json https://raw.githubusercontent.com/fawazahmed0/quran-api/1/editions/$e.json
done
for b in bukhari muslim abudawud tirmidhi nasai ibnmajah malik nawawi qudsi; do
  curl -sSL -o ara-$b.json https://raw.githubusercontent.com/fawazahmed0/hadith-api/1/editions/ara-$b.json
done
# Tanzil Qur'an text (tanzil.net; used by tools/verify_tanzil.py to check every ayah on the site)
mkdir -p tanzil
for t in uthmani simple; do
  curl -sSL -o tanzil/quran-$t.txt "https://tanzil.net/pub/download/index.php?marks=true&sajdah=true&rub=false&alef=false&tatweel=true&quranType=$t&outType=txt-2&agree=true"
done
# Quran.com Indo-Pak text (api.quran.com; the second check in tools/verify_ayat.py)
mkdir -p qurancom
curl -sSL -o qurancom/indopak.json https://api.quran.com/api/v4/quran/verses/indopak
curl -sSL -o qurancom/indopak_nastaleeq.json https://api.quran.com/api/v4/quran/verses/indopak_nastaleeq
ls -la . tanzil qurancom
