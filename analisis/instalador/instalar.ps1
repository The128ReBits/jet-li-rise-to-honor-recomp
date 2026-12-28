# Instala el port en la carpeta donde esta: baja las herramientas de compilar, traduce el juego de TU disco y lo compila.
# Lo usan Instalar.exe (con -Exe) e INSTALAR.bat. No necesita permisos de administrador ni toca el registro: para quitarlo, borra la carpeta.
#   powershell -ExecutionPolicy Bypass -File analisis\instalador\instalar.ps1 -Iso "D:\mi disco.iso"
# Con -Exe escribe ademas lineas "@paso texto", "@pct numero" y "@error texto".
param([string]$Iso = '', [switch]$SinAccesos, [switch]$Exe)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$raiz = Split-Path (Split-Path $PSScriptRoot)
$motor = Join-Path $raiz 'ps2-native-recomp'
$juego = Join-Path $motor 'games\rth_pal'
$es = (Get-UICulture).TwoLetterISOLanguageName -eq 'es'
if ($Exe) { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false }
$registro = Join-Path $raiz 'instalacion.log'
# abierto todo el rato y compartido: que un antivirus o el bloc de notas lo lea no puede parar la instalacion
$nota = New-Object IO.StreamWriter ([IO.File]::Open($registro, 'Create', 'Write', 'ReadWrite')), (New-Object Text.UTF8Encoding $true)
$nota.AutoFlush = $true
$nota.WriteLine("Instalacion $(Get-Date -Format s)")

function T([string]$e, [string]$i) { if ($es) { $e } else { $i } }
function Apunta([string]$t) { $nota.WriteLine($t) }
function Paso([string]$t) { Apunta "== $t"; if ($Exe) { [Console]::WriteLine("@paso $t") } else { Write-Host "`n$t" -ForegroundColor Yellow } }
$script:ultimo = -1
function Pct([double]$p) {
    $p = [Math]::Floor($p)
    if ($p -le $script:ultimo) { return }
    $script:ultimo = $p
    if ($Exe) { [Console]::WriteLine("@pct $p") } else { Write-Host "`r  $p %  " -NoNewline }
}
function Bash([string]$orden, [scriptblock]$mira) {
    # bash junta las dos salidas: PowerShell 5 convierte en error lo que un programa escriba por la de errores
    & "$motor\tools\portable\mingit\usr\bin\bash.exe" -c "exec 2>&1; $orden" | ForEach-Object { Apunta $_; & $mira $_ }
    if ($LASTEXITCODE -ne 0) { throw (T 'Ha fallado la compilación.' 'The build failed.') }
}

try {
    Add-Type -Path (Join-Path $PSScriptRoot 'Disco.cs')
    if (-not $Iso) {
        Add-Type -AssemblyName System.Windows.Forms
        $d = New-Object Windows.Forms.OpenFileDialog
        $d.Title = T 'Elige la ISO de tu disco PAL (SCES-51971)' 'Choose the ISO of your PAL disc (SCES-51971)'
        $d.Filter = 'ISO (*.iso)|*.iso'
        if ($d.ShowDialog() -ne 'OK') { throw (T 'No has elegido ninguna ISO.' 'No ISO was chosen.') }
        $Iso = $d.FileName
    }

    Paso (T 'Comprobando el disco y el PC' 'Checking the disc and the PC')
    if (-not (Test-Path -LiteralPath $Iso -PathType Leaf)) { throw (T "No encuentro la ISO: $Iso" "ISO not found: $Iso") }
    $Iso = (Get-Item -LiteralPath $Iso).FullName
    $codigo = [Disco]::Codigo($Iso)
    if ($null -eq $codigo) { throw (T 'Ese archivo no es una ISO de PS2. Hace falta un .iso (no .bin, .chd ni .rar).' 'That file is not a PS2 ISO. An .iso is needed (not .bin, .chd or .rar).') }
    if ($codigo -ne [Disco]::Pal) { throw (T "Ese disco es $codigo. Solo funciona la versión PAL europea (SCES-51971)." "That disc is $codigo. Only the European PAL version (SCES-51971) works.") }
    if ($raiz.Length -gt 60 -or $raiz -match '[^\x20-\x7E]|[;%\[\]!&^'']') {
        throw (T "La carpeta tiene que ser corta (60 letras) y sin tildes ni símbolos raros. Prueba C:\Juegos\Jet Li PC. Ahora es: $raiz" "The folder must be short (60 characters) with plain letters only. Try C:\Games\Jet Li PC. Now it is: $raiz")
    }
    $discoIso = Join-Path $juego 'disc.iso'
    $unidad = [IO.Path]::GetPathRoot($raiz)
    $libre = (New-Object IO.DriveInfo $unidad).AvailableFreeSpace
    $hace = 4GB
    if (-not (Test-Path -LiteralPath $discoIso) -and [IO.Path]::GetPathRoot($Iso) -ne $unidad) { $hace += (Get-Item -LiteralPath $Iso).Length }
    if ($libre -lt $hace) { throw (T ("Faltan GB libres en {0}: hay {1:0.0} y hacen falta {2:0.0}." -f $unidad, ($libre / 1GB), ($hace / 1GB)) ("Not enough free space on {0}: {1:0.0} GB free, {2:0.0} needed." -f $unidad, ($libre / 1GB), ($hace / 1GB))) }
    New-Item -ItemType Directory -Force -Path $juego | Out-Null
    if ((Test-Path -LiteralPath $discoIso) -and (Get-Item -LiteralPath $discoIso).Length -ne (Get-Item -LiteralPath $Iso).Length) { Remove-Item -LiteralPath $discoIso -Force }
    if (-not (Test-Path -LiteralPath $discoIso) -and -not [Disco]::Enlaza($Iso, $discoIso)) {
        Paso (T 'Copiando la ISO' 'Copying the ISO')
        Copy-Item -LiteralPath $Iso -Destination "$discoIso.tmp" -Force   # a medias no vale: el nombre bueno, al acabar
        Move-Item -LiteralPath "$discoIso.tmp" -Destination $discoIso -Force
    }
    Pct 3

    Paso (T 'Descargando las herramientas para compilar (unos 300 MB)' 'Downloading the build tools (about 300 MB)')
    $hecho = 0; $deEste = 0
    & "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$motor\scripts\portable.ps1" -ForApp | ForEach-Object {
        if ($_ -match '^@app download (\d+) (\d+)') { $deEste = [double]$matches[2]; Pct (3 + 27 * [Math]::Min(1.0, ($hecho + [double]$matches[1]) / 298MB)) }
        else { Apunta $_; if ($_ -match 'checksum ok') { $hecho += $deEste; $deEste = 0 } }
    }
    if ($LASTEXITCODE -ne 0) { throw (T 'No se han podido descargar las herramientas. Mira la conexión y vuelve a intentarlo: sigue donde se quedó.' 'The tools could not be downloaded. Check the connection and try again: it continues where it stopped.') }
    Pct 30

    # como mucho una compilacion por nucleo y por cada 1,5 GB de memoria libre
    $ram = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
    $env:PS2_JOBS = [string][int][Math]::Max(1, [Math]::Min([Environment]::ProcessorCount, [Math]::Floor($ram / 1.5)))
    $env:JETLI_TODO = '1'
    . "$motor\tools\portable\env.ps1" -Quiet -Keep PS2_JOBS, JETLI_TODO
    Set-Location -LiteralPath $raiz
    Apunta "PS2_JOBS=$env:PS2_JOBS"

    Paso (T 'Preparando el compilador' 'Getting the compiler ready')
    Bash '. ./env.sh; unset MSYS_NO_PATHCONV; bash ps2-native-recomp/scripts/setup.sh --native-only' {
        param($l) if ($l -match '^\[(\d+)/(\d+)\]') { Pct (32 + 6 * $matches[1] / $matches[2]) }
    }
    Pct 38

    Paso (T 'Traduciendo el juego de tu disco a C++' 'Translating the game on your disc to C++')
    $script:tramo = 38.0
    Bash 'bash analisis/tools/recompilar_vu.sh' {
        param($l)
        if ($l -match '^== \[6/6\]') { Paso (T 'Compilando para tu PC (lo que más tarda)' 'Compiling for your PC (the longest part)'); $script:tramo = 42.0 }
        # son varias tandas (motor, graficos, juego), cada una con su cuenta: cada tanda acerca la barra a 96
        elseif ($l -match '^\[(\d+)/(\d+)\]' -and [int]$matches[2] -gt 5) {
            Pct ($script:tramo + (96 - $script:tramo) * .55 * $matches[1] / $matches[2])
            if ($matches[1] -eq $matches[2]) { $script:tramo = [Math]::Max($script:tramo, $script:ultimo) }
        }
    }
    $programa = Join-Path $motor 'build\native-rth_pal\ps2run.exe'
    if (-not (Test-Path -LiteralPath $programa)) { throw (T 'Ha fallado la compilación.' 'The build failed.') }

    Paso (T 'Últimos detalles' 'Finishing')
    Pct 97
    & "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$raiz\analisis\configurador\compilar.ps1" | ForEach-Object { Apunta $_ }
    $configurador = Join-Path $raiz 'Configurador.exe'
    $ini = Join-Path $raiz 'ajustes.ini'
    if ((Test-Path -LiteralPath $configurador) -and -not (Test-Path -LiteralPath $ini)) {
        Start-Process -FilePath $configurador -ArgumentList '--crear' -Wait
        $idioma = (Get-UICulture).TwoLetterISOLanguageName
        if ('es', 'en', 'fr', 'de', 'it' -notcontains $idioma) { $idioma = 'en' }
        $t = [IO.File]::ReadAllText($ini)
        [IO.File]::WriteAllText($ini, ($t -replace '(?m)^IDIOMA=[^\r\n]*', "IDIOMA=$idioma"))
    }
    if (-not $SinAccesos) {
        $s = New-Object -ComObject WScript.Shell
        foreach ($x in @(@('Rise to Honor', 'Jugar.bat'), @((T 'Rise to Honor - Configurador' 'Rise to Honor - Settings'), 'Configurador.exe'))) {
            $a = $s.CreateShortcut((Join-Path $s.SpecialFolders.Item('Desktop') ($x[0] + '.lnk')))
            $a.TargetPath = Join-Path $raiz $x[1]; $a.WorkingDirectory = $raiz; $a.IconLocation = "$motor\assets\icon.ico"; $a.Save()
        }
    }
    Pct 100
    Paso (T 'Listo. Ya puedes jugar.' 'Done. You can play now.')
}
catch {
    $m = $_.Exception.Message
    Apunta "ERROR: $m`r`n$($_.ScriptStackTrace)"
    if ($Exe) { [Console]::WriteLine("@error $m") } else { Write-Host "`n$m" -ForegroundColor Red; Write-Host (T "Detalles: $registro" "Details: $registro") }
    exit 1
}
