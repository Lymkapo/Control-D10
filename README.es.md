<p align="center"><img src="docs/img/logo.png" width="112" alt="Logo de Control D10"></p>
<h1 align="center">Control D10</h1>
<p align="center">Cambia lo que hace tu mando en Windows: botones, palancas, gatillos, macros, giroscopio y perfiles.<br>Gratis, de código abierto, sin internet y sin cuentas.</p>
<p align="center"><a href="../../releases"><b>Descargar</b></a> · <a href="#qué-mandos-funcionan">Mandos</a> · <a href="#primeros-pasos">Primeros pasos</a> · <a href="#preguntas">Preguntas</a> · <a href="README.md">English</a></p>

![Pantalla Botones: toca un botón del dibujo y elige qué hace](docs/img/es/buttons.png)

Control D10 lee tu mando, aplica tus cambios y le da al juego un mando virtual de **Xbox 360** o de **PS4**. El de verdad queda escondido mientras juegas, así ningún botón cuenta dos veces.

Empezó como una herramienta para el EasySMX D10 y ahora funciona con muchos más mandos. No es una app oficial de ninguna marca.

> [!WARNING]
> **No la uses en juegos con antitrampas** (Fortnite, Valorant, Call of Duty, Roblox…). Pueden tomar un mando virtual por una trampa y bloquear tu cuenta. La app no intenta ocultarse de ellos.

> [!NOTE]
> Esta es la versión 0.9, una beta. Varios mandos aún no se han probado con uno real: mira la tabla de abajo. Si tienes alguno, [cuéntame cómo va](../../issues/new/choose).

## Qué hace

- **Botones**: cada uno puede ser hasta 3 botones a la vez, una tecla, una acción del ratón o una macro. Turbo, pulsar para mantener, pulsación doble, pulsación larga y combos.
- **Botones traseros**: en el D10 y el DualSense Edge, cada uno por separado.
- **Palancas**: zonas muertas, curvas de respuesta, sensibilidad, rotación, y usarlas como cruceta, WASD o ratón.
- **Gatillos**: inicio, final, curva, disparo rápido y dos etapas.
- **Calibración**: centra las palancas y corrige el drift, sin escribir nada en el mando.
- **Macros**: hasta 32 pasos, grabados desde el propio mando.
- **Capa Shift**: una segunda función para cada botón mientras mantienes otro.
- **Giroscopio, panel táctil y barra de luz** en los mandos de PlayStation y Switch que los tienen.
- **Mando como teclado**: el mando hace de teclado y ratón. Y al revés: teclado y ratón como mando.
- **Perfiles** para cada mando, hasta 8, que pueden cambiar solos al abrir un juego. Se exportan e importan.
- **Prueba**: exactamente lo que recibe el juego, en vivo.

Tres temas, oscuro y claro, en español e inglés.

| | |
|---|---|
| ![Palancas: vista en vivo y curva de respuesta](docs/img/es/sticks.png) | ![Macros: línea de tiempo y pasos](docs/img/es/macros.png) |
| ![Movimiento: el giroscopio mueve el ratón](docs/img/es/motion.png) | ![Vibración y barra de luz](docs/img/es/light.png) |

## Qué mandos funcionan

| Mando | Conexión | Estado |
|---|---|---|
| EasySMX D10 | cable, receptor 2.4 GHz | ✅ Probado |
| Xbox Series X\|S | cable | ✅ Probado |
| Otros mandos que Windows ve como Xbox | cable, receptor | 🟡 Debería ir bien |
| Cualquier otro mando USB o Bluetooth | — | 🟡 Un asistente te pide pulsar cada botón. Sin vibración |
| DualShock 4 y compatibles | cable, Bluetooth | 🟡 Sin probar |
| DualSense y DualSense Edge | cable, Bluetooth | 🟡 Sin probar |
| Nintendo Switch Pro | cable, Bluetooth | 🟡 Sin probar |
| Xbox 360 y Xbox One | cable, receptor | 🟡 Sin probar |
| Cualquier mando de Xbox | Bluetooth | 🟡 Sin probar |
| Xbox Elite | — | ❌ Sin soporte |

*Sin probar* quiere decir que está hecho con documentación pública y comprobado con datos grabados o inventados, pero nadie lo ha usado con el mando de verdad. La app también lo avisa.

## Instalar

Hace falta **Windows 10 u 11 de 64 bits**. De momento solo se ha probado en Windows 11.

1. Descarga `ControlD10_0.9.0_instalar.exe` de [Releases](../../releases).
2. Ábrelo. Windows dirá **«Windows protegió su PC»**, porque la app aún no está firmada: pulsa *Más información → Ejecutar de todas formas*. Si prefieres comprobar antes el archivo, compara su SHA-256 con el que sale en la descarga:
   ```powershell
   Get-FileHash .\ControlD10_0.9.0_instalar.exe
   ```
3. Lee las condiciones y acéptalas para seguir.
4. Reinicia si te lo pide.

Lleva dentro Python y todo lo demás. También instala dos drivers de [Nefarius](https://github.com/nefarius), solo si faltan:

- [HidHide](https://github.com/nefarius/HidHide) esconde el mando de verdad a los juegos.
- [ViGEmBus](https://github.com/nefarius/ViGEmBus) crea el virtual. Funciona, pero su autor ya no lo actualiza.

Si HidHide lo necesita, se instala también Visual C++ de Microsoft, que tiene [sus propias condiciones](https://visualstudio.microsoft.com/license-terms/vs2022-cruntime/).

## Primeros pasos

1. Conecta el mando y pulsa **+ Añadir mando**.
2. Cambia lo que quieras y pulsa **Guardar**.
3. Pulsa **Aplicar a Ranura 1**. Desde ahí, el juego ve el mando virtual.
4. Al terminar, pulsa el mismo botón para quitarlo, o sal de la app: tu mando vuelve a la normalidad.

Si un juego ya estaba abierto, ciérralo y ábrelo otra vez.

## Preguntas

**¿Por qué pide permiso de administrador?**
Para instalar los drivers, para esconder del todo un mando de Xbox y para *Reconectar* en el D10. Windows te lo pregunta cada vez. Está todo explicado en el [documento de privacidad](app/legal/PRIVACIDAD.txt).

**¿Envía algún dato?**
No. La app nunca se conecta a internet. HidHide sí trae su propio buscador de actualizaciones, que lo usa; el documento de privacidad explica cómo desactivarlo.

**El mando no responde en ningún sitio.**
Abre Control D10 y pulsa *Quitar de Ranura 1*, o sal de la app. Si no basta, reinicia Windows.

**¿Puedo usarla con Steam Input o DS4Windows?**
Mejor no a la vez: dos programas cambiando el mismo mando se estorban.

**¿Cómo la quito?**
*Configuración → Aplicaciones → Control D10 → Desinstalar*. Te pregunta si quieres quitar también los drivers y tus perfiles.

**Algo falla.**
En la app, ve a *Ajustes → Copiar informe* y pégalo en un [aviso nuevo](../../issues/new/choose). No lleva tu nombre de usuario, el nombre del PC ni números de serie.

<details>
<summary><b>Abrirla desde el código</b></summary>

Es Python, y el código de este repositorio es el mismo que se instala. Solo falta Visual C++ de Microsoft, que va únicamente en el instalador porque su licencia no deja repartirlo suelto.

Hace falta Python 3.12 de 64 bits. `vgamepad` abre el instalador de ViGEmBus la primera vez; HidHide se puede instalar desde la app, en *Drivers*. HidHide necesita Visual C++: si no lo tienes, instala antes la versión **x64** desde la [página de Microsoft](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist).

```powershell
py -3.12 -m pip install pillow numpy vgamepad
py -3.12 app\lanzador\hacer_lanzador.py
& "app\lanzador\Control D10.exe" "$PWD\app\interfaz\ventana.py" --real
```

La segunda línea hace una copia de `pythonw.exe` con el nombre de la app. Hace falta porque HidHide deja pasar a los programas por su archivo, y así solo esta app ve el mando de verdad, no cualquier programa de Python.

Para jugar es mejor el instalador: pone la app en *Archivos de programa*, donde otros programas no pueden cambiar lo que se ejecuta como administrador.
</details>

## Licencia

[GNU GPL versión 3](LICENSE) · © 2026 Lymkapo. Se ofrece sin garantía de ningún tipo. Los demás programas que incluye conservan [sus propias licencias](app/legal/TERCEROS.txt).

No tiene relación con Microsoft, Sony, Nintendo ni EasySMX. Sus nombres solo dicen con qué mandos funciona.
