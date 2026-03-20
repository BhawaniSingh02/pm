$ErrorActionPreference = "Stop"

$imageName = "pm-mvp"
$containerName = "pm-mvp-app"
$port = "8000"
$envFile = Join-Path (Get-Location) ".env"

Write-Host "Building Docker image: $imageName"
docker build -t $imageName .
if ($LASTEXITCODE -ne 0) {
  throw "Docker build failed."
}

if (docker ps -a --format '{{.Names}}' | Select-String -SimpleMatch $containerName) {
  Write-Host "Removing existing container: $containerName"
  docker rm -f $containerName | Out-Null
}

Write-Host "Starting container: $containerName"
if (Test-Path $envFile) {
  Write-Host "Using environment file: $envFile"
  docker run -d --name $containerName --env-file "$envFile" -p "${port}:8000" $imageName | Out-Null
} else {
  Write-Host "No .env file found at project root. OPENROUTER_API_KEY may be missing."
  docker run -d --name $containerName -p "${port}:8000" $imageName | Out-Null
}
if ($LASTEXITCODE -ne 0) {
  throw "Docker run failed."
}

Write-Host "Server is up at http://localhost:$port"
Write-Host "Try:"
Write-Host "  http://localhost:$port/"
Write-Host "  http://localhost:$port/api/hello"
