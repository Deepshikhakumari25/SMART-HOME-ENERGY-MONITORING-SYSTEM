# Generates a local CA + server certificate for the optional Mosquitto TLS
# listener (port 8883). For development/LAN use. For production, replace
# with CA-issued certificates.
#
# Output: infrastructure/mosquitto/certs/{ca.crt,server.crt,server.key}
# The ca.crt must be copied to ESP32/HA/backend clients that verify TLS.
#
# Requires OpenSSL on PATH (verified: OpenSSL 3.5.7 present on dev machine).

$ErrorActionPreference = "Stop"
$certDir = Join-Path $PSScriptRoot "..\infrastructure\mosquitto\certs"
New-Item -ItemType Directory -Force -Path $certDir | Out-Null
Set-Location $certDir

# --- CA ---
if (-not (Test-Path ca.key)) {
    openssl genrsa -out ca.key 4096
    openssl req -x509 -new -nodes -key ca.key -days 3650 `
        -subj "/CN=EnergyMonitor-Local-CA" `
        -addext "basicConstraints=critical,CA:TRUE" `
        -addext "keyUsage=critical,keyCertSign,cRLSign" `
        -out ca.crt
    Write-Host "CA created: ca.crt / ca.key"
} else {
    Write-Host "CA already exists - reusing"
}

# --- Server cert (SAN covers localhost + common LAN hostnames) ---
$san = "DNS:localhost,DNS:energy-mosquitto,IP:127.0.0.1"
openssl genrsa -out server.key 2048 | Out-Null
openssl req -new -key server.key -subj "/CN=energy-mosquitto" -out server.csr
@"
subjectAltName=$san
extendedKeyUsage=serverAuth
"@ | Out-File -Encoding ascii san.ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial `
    -out server.crt -days 825 -sha256 -extfile san.ext
Remove-Item server.csr, san.ext -ErrorAction SilentlyContinue

# Lock down private key permissions note (Windows: restrict via icacls if needed)
Write-Host ""
Write-Host "TLS certs ready in $certDir"
Write-Host "Next steps:"
Write-Host "  1. Uncomment the 'listener 8883' block in mosquitto.conf"
Write-Host "  2. Uncomment '- ""8886:8883""' in docker-compose.yml"
Write-Host "  3. docker compose --profile infra up -d   (recreates mosquitto)"
Write-Host "  4. Point clients at tls://<host>:8886 with ca.crt"
