# setup-mosquitto.ps1 - generate mosquitto.passwd from .env credentials.
# Run once before `docker compose --profile infra up`.
# Requires Docker. Passwords are read from .env (git-ignored).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path .env)) {
    Write-Error ".env not found. Copy .env.example to .env and fill in values first."
    exit 1
}

# Load simple KEY=VALUE pairs from .env
$envVars = @{}
Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*([^#=]+?)\s*=\s*(.*)$') {
        $envVars[$Matches[1].Trim()] = $Matches[2].Trim()
    }
}

$users = @(
    @{ name = "energy_node";     pass = $envVars["MQTT_PASSWORD"] },
    @{ name = "energy_backend";  pass = $envVars["MQTT_PASSWORD"] },
    @{ name = "telegraf";        pass = $envVars["MQTT_PASSWORD"] },
    @{ name = "homeassistant";   pass = $envVars["MQTT_PASSWORD"] },
    @{ name = "admin";           pass = $envVars["MOSQUITTO_ADMIN_PASSWORD"] }
)

$outFile = "infrastructure/mosquitto/config/mosquitto.passwd"
$workDir = (Resolve-Path "infrastructure/mosquitto/config").Path
$first = $true

foreach ($u in $users) {
    if (-not $u.pass) {
        Write-Warning "No password for $($u.name); skipping (set it in .env)"
        continue
    }
    # -c creates/truncates (first user only); subsequent users append.
    $flag = if ($first) { "-c" } else { "" }
    docker run --rm -v "${workDir}:/work" eclipse-mosquitto:2 `
        mosquitto_passwd $flag -b /work/mosquitto.passwd $u.name $u.pass
    if ($LASTEXITCODE -ne 0) { throw "mosquitto_passwd failed for $($u.name)" }
    $first = $false
    Write-Host "Added user: $($u.name)"
}

Write-Host "mosquitto.passwd generated at $outFile (git-ignored)."
