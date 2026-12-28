# Compila Configurador.exe con el C# que trae Windows (no hay que instalar nada). Se llama desde cualquier carpeta.
$raiz = Split-Path (Split-Path $PSScriptRoot)
$net = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
& "$net\csc.exe" /nologo /utf8output /codepage:65001 /optimize+ /target:winexe "/out:$raiz\Configurador.exe" "/win32icon:$raiz\ps2-native-recomp\assets\icon.ico" "/lib:$net\WPF" `
    /r:PresentationCore.dll /r:PresentationFramework.dll /r:WindowsBase.dll /r:System.Xaml.dll "$PSScriptRoot\Configurador.cs"
exit $LASTEXITCODE
