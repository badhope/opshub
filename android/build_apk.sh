#!/usr/bin/env bash
# OpsHub Android WebView 壳 APK 构建脚本（零第三方依赖，仅用 Android SDK build-tools 35.0.0 + JDK 11）
# 用法：OPSHUB_KS=/path/opshub-android.keystore OPSHUB_KS_PASS=*** \
#       [OPSHUB_SITE_URL=https://ops.example.com/ OPSHUB_SITE_HOST=ops.example.com] \
#       ./build_apk.sh [/path/to/OpsHub-v1.23.0.apk]
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_HOME:-$HOME/Android/Sdk}"
BT="$SDK/build-tools/35.0.0"
PLATFORM="$SDK/platforms/android-35/android.jar"
OUT="${1:-$PWD/../OpsHub-v1.23.0.apk}"

if [ -z "${OPSHUB_KS:-}" ] || [ -z "${OPSHUB_KS_PASS:-}" ]; then
  echo "需要设置 OPSHUB_KS（签名 keystore 路径）与 OPSHUB_KS_PASS（签名密码）；别名可选用 OPSHUB_KS_ALIAS（默认 opshub）" >&2
  exit 1
fi
[ -f "$BT/aapt2" ] || { echo "找不到 $BT/aapt2" >&2; exit 1; }
[ -f "$PLATFORM" ] || { echo "找不到 $PLATFORM" >&2; exit 1; }

rm -rf build
mkdir -p build/gen build/classes build/dex
cp -R res build/res-src

# 可选：构建时注入站点地址（真实域名不要写进公开仓库的 res/values/strings.xml）
if [ -n "${OPSHUB_SITE_URL:-}" ] || [ -n "${OPSHUB_SITE_HOST:-}" ]; then
  if [ -z "${OPSHUB_SITE_URL:-}" ] || [ -z "${OPSHUB_SITE_HOST:-}" ]; then
    echo "OPSHUB_SITE_URL 与 OPSHUB_SITE_HOST 需要同时设置" >&2
    exit 1
  fi
  case "$OPSHUB_SITE_URL" in https://*) ;; *) echo "OPSHUB_SITE_URL 必须以 https:// 开头" >&2; exit 1;; esac
  echo "$OPSHUB_SITE_HOST" | grep -Eq '^[A-Za-z0-9.-]+$' || { echo "OPSHUB_SITE_HOST 含非法字符" >&2; exit 1; }
  echo "$OPSHUB_SITE_URL" | grep -Eq '^https://[A-Za-z0-9.:/_-]+$' || { echo "OPSHUB_SITE_URL 含非法字符" >&2; exit 1; }
  sed -i "s|<string name=\"site_url\">[^<]*</string>|<string name=\"site_url\">${OPSHUB_SITE_URL}</string>|" build/res-src/values/strings.xml
  sed -i "s|<string name=\"site_host\">[^<]*</string>|<string name=\"site_host\">${OPSHUB_SITE_HOST}</string>|" build/res-src/values/strings.xml
fi

echo "[1/6] aapt2 compile/link"
"$BT/aapt2" compile --dir build/res-src -o build/res.zip
"$BT/aapt2" link -o build/app-unsigned.apk \
  -I "$PLATFORM" \
  --manifest AndroidManifest.xml \
  -R build/res.zip \
  --java build/gen \
  --auto-add-overlay

echo "[2/6] compile java"
if command -v javac >/dev/null 2>&1; then
  javac -encoding UTF-8 -source 8 -target 8 -Xlint:-options \
    -bootclasspath "$PLATFORM" \
    -d build/classes \
    $(find src build/gen -name '*.java')
else
  [ -n "${ECJ_JAR:-}" ] || { echo "缺少 javac，也未设置 ECJ_JAR（指向 Eclipse ECJ jar）" >&2; exit 1; }
  java -jar "$ECJ_JAR" -source 8 -target 8 -bootclasspath "$PLATFORM" -encoding UTF-8 -nowarn \
    -d build/classes \
    $(find src build/gen -name '*.java')
fi

echo "[3/6] d8"
"$BT/d8" --release --lib "$PLATFORM" --min-api 26 \
  --output build/dex \
  $(find build/classes -name '*.class')

echo "[4/6] package classes.dex"
( cd build/dex && zip -qj ../app-unsigned.apk classes.dex )

echo "[5/6] zipalign"
"$BT/zipalign" -f -p 4 build/app-unsigned.apk build/app-aligned.apk

echo "[6/6] apksigner sign + verify"
"$BT/apksigner" sign \
  --ks "$OPSHUB_KS" \
  --ks-key-alias "${OPSHUB_KS_ALIAS:-opshub}" \
  --ks-pass env:OPSHUB_KS_PASS \
  --key-pass env:OPSHUB_KS_PASS \
  --out "$OUT" \
  build/app-aligned.apk
"$BT/apksigner" verify --verbose --print-certs "$OUT"
echo "APK 输出：$OUT"
