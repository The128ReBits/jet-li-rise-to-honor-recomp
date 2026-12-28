# Jet Li: Cuestión de Honor — Definitive Edition

Port nativo para PC hecho por recompilación estática del juego de PS2 (PAL, SCES-51971). Es para uso personal: ni el
juego, ni el programa compilado, ni las texturas se pueden repartir.

## Para jugar

| Abre | Para |
|---|---|
| `INSTALAR.bat` | Instalar desde la ISO de tu disco (lo mismo que hace `Instalar-Rise-to-Honor-PC.exe`) |
| `Jugar.bat` | Jugar |
| `Ajustes.bat` | El configurador (`Configurador.exe`): imagen, iluminación, efectos, rendimiento, sonido y teclas |
| `GrabarPartida.bat` | Jugar apuntando los botones, para repetir la partida exacta |
| `RepetirEnVentana.bat` | Ver en la ventana la última partida grabada |
| `VerPartida.cmd` | Sacar vídeo, fotos e informe de fps de la última partida |
| `RenderizarHD.bat` | Hacer el pack de texturas HD entero (unas 18-19 horas). Se puede cerrar y seguir otro día |
| `Recompilar.cmd` | Volver a compilar (mete los programas gráficos nuevos que se hayan visto jugando: hazlo tras jugar un rato y va más rápido) |

En el juego: F1 menú, F3 quita y pone los efectos (para comparar), F5 guardar rápido, F8 cargar, F9 informe de un fallo, F11 pantalla completa.

## El configurador

- En Iluminación, Cine y Color hay una vista previa: una foto del juego de verdad con tus ajustes, con una raya para comparar antes y después. Tarda unos 4 s por cambio y se para con el juego abierto.
- Las escenas salen de `ps2-native-recomp\games\rth_pal\pruebas\*.state` y las fotos se guardan en `vistas\` (se puede borrar; se vuelven a hacer). No toca tu tarjeta de memoria.
- Al probar un aspecto, lo que tenías a tu gusto se guarda como «Mi aspecto» (`mi_aspecto.ini`).
- El relieve y el brillo de los materiales se deducen del dibujo de cada textura: el juego no trae esos mapas. Las cáusticas salen en todos los suelos, porque el juego no dice dónde hay agua; de serie están a 0.

## Rendimiento

- Los fps suben solos hasta `HZ` (240 de serie; no pases de 480, que cerca de 1000 la imagen sale mal) y bajan si el PC no llega, sin cámara lenta.
- En un PC flojo: pon «Calidad general» en Baja en el configurador y deja «Prioridad alta» puesta (`CALIDAD=baja`, `PRIORIDAD=1`). Hace falta un procesador con AVX2 (casi todos desde 2013-2015).
- Efectos, medido el 28-12-2026 en una RTX 5070 Ti a 4K (x6) en el callejón, sin ventana y con el PC libre (±10 %): sin efectos 229 fps, «Remaster» de antes 212,
  con los nuevos ligeros (relieve, brillo, piel, borde, tonos ACES, detalle) 210, y con sombras y niebla además 204. Con todo muy subido y calidad máxima, 159.
- A x7 («4K y pico») los efectos frenan bastante más que a x6. Si faltan fps, lo primero es bajar «Resolución interna» a 4K y «Calidad de los efectos» un punto.
- El título de la ventana dice cuánto usa el juego de la CPU **entera**, igual que el Administrador de tareas.
- La primera vez que sale un efecto nuevo puede haber un tironcito: se está preparando su shader, que luego queda guardado.

## Carpetas

- `ISOS/`: tus discos.
- `ps2-native-recomp/`: el motor (GPL-3.0). `runtime/` es la "consola", `host/` la ventana, `pcsx2-gs/` los gráficos,
  `generated/` el juego traducido a C++.
- `ps2-native-recomp/games/rth_pal/`: tus datos. Tarjeta de memoria (`rth_pal.ps2`), partidas rápidas (`states/`),
  grabaciones, texturas y registros (`logs/`).
- `analisis/tools/`: las herramientas propias de este port.
  - `recompilar_vu.sh`: todo el proceso de compilar. Los `parche_*.py` son los cambios sobre el código traducido:
    más de 50 fps y envío de gráficos (`parche_fps.py`) y cálculo vectorial (`parche_vu0.py`).
  - `pgo.sh`: mide qué partes del código se usan más al jugar, y el compilador las hace más rápidas (`build/pgo/`).
  - `bench.sh`: mide la velocidad con las partidas de `games/rth_pal/pruebas/`.
  - `extraer_texturas.py`: saca del disco **todas** las texturas del juego (6864) sin jugar ni ampliar nada, en medio minuto.
    Van a `texturas/SCES-51971/disco/` con el nombre que el juego busca; `disco.json` dice de qué nivel es cada una, cuáles
    son iguales y qué otros nombres puede tener. El juego no lee esa carpeta: solo `replacements/`.
  - `renderizar_hd.py`: lo que abre `RenderizarHD.bat`. Primero una pasada rápida de todas y luego Qwen, la gente primero.
    La receta de cada textura (tipo, qué se ve, si tiene letras) está en `recetas_texturas.json` y se puede retocar a mano.
    `--lista` enseña recetas y tiempo sin renderizar; `--nombres F` con `--rehacer` repite solo unas.
  - `mejorar_texturas.py`: amplía x4 las texturas, cada tipo con la red que mejor le sienta (modelos en `analisis/modelos/`,
    tipos en `tipos_texturas.json`).
  - `texturas_qwen.py`: rehace encima paredes, ropa y caras con el método final de Las Dos Torres (PBRify V3 y Qwen
    «UE5 plus»), con 25 pasos en vez de 60. Suelto necesita ComfyUI abierto; `renderizar_hd.py` usa su
    receta y abre ComfyUI él solo.
  - `ver_partida.py`: repite partidas y hace los informes.
- `analisis/registros/`: lo que dijo la última compilación.
