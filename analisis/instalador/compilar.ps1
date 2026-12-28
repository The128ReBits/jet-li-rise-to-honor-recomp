# Prepara lo que se publica: Instalar-Rise-to-Honor-PC.exe, el zip manual y SHA-256.txt, en la carpeta que se le diga.
# Solo entra lo que esta en git (git archive), asi que nada del juego puede colarse.
param([Parameter(Mandatory = $true)][string]$Salida)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Force -Path $Salida | Out-Null
$Salida = (Get-Item -LiteralPath $Salida).FullName
$zip = Join-Path $Salida 'Rise-to-Honor-PC-instalacion-manual.zip'
$exe = Join-Path $Salida 'Instalar-Rise-to-Honor-PC.exe'
git -C $raiz archive --format=zip "--output=$zip" HEAD ':(exclude)docs' ':(exclude)ps2-native-recomp/docs' ':(exclude)ps2-native-recomp/tests'
if ($LASTEXITCODE -ne 0) { throw 'git archive ha fallado' }
$net = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$icono = Join-Path $raiz 'ps2-native-recomp\assets\icon.ico'
& "$net\csc.exe" /nologo /utf8output /codepage:65001 /optimize+ /target:winexe "/out:$exe" "/win32icon:$icono" "/resource:$zip,paquete.zip" "/resource:$icono,icono.ico" "/lib:$net\WPF" `
    /r:PresentationCore.dll /r:PresentationFramework.dll /r:WindowsBase.dll /r:System.Xaml.dll /r:System.Windows.Forms.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll `
    "$PSScriptRoot\Instalador.cs" "$PSScriptRoot\Disco.cs"
if ($LASTEXITCODE -ne 0) { throw 'no compila' }
$lineas = foreach ($f in $exe, $zip) { (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash.ToLower() + '  ' + (Split-Path -Leaf $f) }
[IO.File]::WriteAllText((Join-Path $Salida 'SHA-256.txt'), ($lineas -join "`n") + "`n")
$lineas
