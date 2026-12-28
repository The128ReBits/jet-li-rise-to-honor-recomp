# Escribe la calidad que va bien en este PC segun la memoria de su tarjeta grafica: ultra, alta, media o baja.
$clave = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*'
$gb = 0
foreach ($t in Get-ItemProperty $clave -ErrorAction SilentlyContinue) {
    $m = $t.'HardwareInformation.qwMemorySize'
    if ($m -and ($m / 1GB) -gt $gb) { $gb = $m / 1GB }
}
if ($gb -ge 7.5) { 'ultra' } elseif ($gb -ge 5.5) { 'alta' } elseif ($gb -ge 1.9) { 'media' } else { 'baja' }
