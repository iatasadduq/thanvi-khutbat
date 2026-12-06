#!/bin/bash
# Download the reference texts used by tools/arabic.py into reference/ (not committed; ~60 MB).
# The Qur'an text put on the site is Quran.com's Indo-Pak text (below). The fawazahmed0/quran-api simple-script
# text gives the word division, and Tanzil's text is a second check; nine hadith collections come from the
# public-domain fawazahmed0/hadith-api. curl -f: a refused or rate-limited download stops the script.
set -e
cd "$(dirname "$0")/.." && mkdir -p reference && cd reference
for e in ara-quranindopak ara-quransimple; do
  curl -fsSL -o $e.json https://raw.githubusercontent.com/fawazahmed0/quran-api/1/editions/$e.json
done
for b in bukhari muslim abudawud tirmidhi nasai ibnmajah malik nawawi qudsi; do
  curl -fsSL -o ara-$b.json https://raw.githubusercontent.com/fawazahmed0/hadith-api/1/editions/ara-$b.json
done
# Tanzil Qur'an text (tanzil.net; tools/verify_ayat.py checks every ayah on the site against it)
mkdir -p tanzil
for t in uthmani simple; do
  curl -fsSL -o tanzil/quran-$t.txt "https://tanzil.net/pub/download/index.php?marks=true&sajdah=true&rub=false&alef=false&tatweel=true&quranType=$t&outType=txt-2&agree=true"
done
# Quran.com Indo-Pak text (api.quran.com): the ayat on the site (tools/arabic.py, tools/refresh_ayat.py)
mkdir -p qurancom
curl -fsSL -o qurancom/indopak.json https://api.quran.com/api/v4/quran/verses/indopak
curl -fsSL -o qurancom/indopak_nastaleeq.json https://api.quran.com/api/v4/quran/verses/indopak_nastaleeq
ls -la . tanzil qurancom
