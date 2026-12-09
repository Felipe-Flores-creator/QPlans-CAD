<#
Instala QPlaner-CAD en el perfil de QGIS del usuario.

  powershell -ExecutionPolicy Bypass -File instalar.ps1                 # QGIS 4, perfil "default"
  powershell -ExecutionPolicy Bypass -File instalar.ps1 -Perfil Otro    # otro perfil
  powershell -ExecutionPolicy Bypass -File instalar.ps1 -Qgis 3         # QGIS 3

Si ya hay una versión instalada de QPlaner-CAD, se reemplaza (solo la carpeta qplaner_cad).
Los dibujos (.gpkg) no se tocan: están donde usted los guardó.
#>
param(
    [ValidateSet('3', '4')][string]$Qgis = '4',
    [string]$Perfil = 'default'
)
$ErrorActionPreference = 'Stop'
$origen = Join-Path $PSScriptRoot 'qplaner_cad'
if (-not (Test-Path (Join-Path $origen 'metadata.txt'))) {
    throw "No se encuentra la carpeta qplaner_cad junto a este script."
}
$perfilDir = Join-Path $env:APPDATA "QGIS\QGIS$Qgis\profiles\$Perfil"
if (-not (Test-Path $perfilDir)) {
    $hay = Get-ChildItem (Join-Path $env:APPDATA "QGIS\QGIS$Qgis\profiles") -Directory -ErrorAction SilentlyContinue | ForEach-Object Name
    throw "No existe el perfil '$Perfil' de QGIS $Qgis. Perfiles disponibles: $($hay -join ', ')"
}
$plugins = Join-Path $perfilDir 'python\plugins'
New-Item -ItemType Directory -Force $plugins | Out-Null
$destino = Join-Path $plugins 'qplaner_cad'
if (Test-Path $destino) {
    Write-Host "Reemplazando la versión instalada en $destino"
    Remove-Item -Recurse -Force $destino
}
Copy-Item -Recurse $origen $destino
Get-ChildItem $destino -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
Write-Host "QPlaner-CAD instalado en $destino"
Write-Host "Abra QGIS $Qgis (perfil $Perfil), vaya a Complementos > Administrar e instalar complementos > Instalados y active QPlaner-CAD."
