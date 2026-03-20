$ErrorActionPreference = "Stop"

$containerName = "pm-mvp-app"

if (docker ps -a --format '{{.Names}}' | Select-String -SimpleMatch $containerName) {
  Write-Host "Stopping and removing container: $containerName"
  docker rm -f $containerName | Out-Null
} else {
  Write-Host "Container not found: $containerName"
}
