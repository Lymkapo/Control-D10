<p align="center"><img src="docs/img/logo.png" width="112" alt="Control D10 logo"></p>
<h1 align="center">Control D10</h1>
<p align="center">Remap your controller on Windows: buttons, sticks, triggers, macros, gyro and profiles.<br>Free, open source, no internet connection, no accounts.</p>
<p align="center"><a href="../../releases"><b>Download</b></a> · <a href="#which-controllers-work">Controllers</a> · <a href="#first-steps">First steps</a> · <a href="#questions">Questions</a> · <a href="README.es.md">Español</a></p>

![Buttons screen: tap a button on the drawing and choose what it does](docs/img/en/buttons.png)

Control D10 reads your controller, applies your changes and gives the game a virtual **Xbox 360** or **PS4** controller. The real one stays hidden while you play, so no button counts twice.

It started as a tool for the EasySMX D10 and now works with many more controllers. It is not an official app of any brand.

> [!WARNING]
> **Don't use it in games with anti-cheat** (Fortnite, Valorant, Call of Duty, Roblox…). They may take a virtual controller for a cheat and ban your account. The app doesn't try to hide from them.

> [!NOTE]
> This is version 0.9, a beta. Several controllers haven't been tested with a real one yet: see the table below. If you have one, [tell me how it goes](../../issues/new/choose).

## What it does

- **Buttons**: each one can be up to 3 buttons at once, a key, a mouse action or a macro. Turbo, press to hold, double press, long press and combos.
- **Back buttons**: on the D10 and the DualSense Edge, each one on its own.
- **Sticks**: deadzones, response curves, sensitivity, rotation, and use as D-pad, WASD or mouse.
- **Triggers**: start, end, curve, rapid trigger and two stages.
- **Calibration**: centers the sticks and corrects drift, without writing anything to the controller.
- **Macros**: up to 32 steps, recorded from the controller itself.
- **Shift layer**: a second function for every button while you hold another one.
- **Gyro, touchpad and light bar** on the PlayStation and Switch controllers that have them.
- **Keyboard mode**: the controller works as keyboard and mouse. And the other way round: keyboard and mouse as a controller.
- **Profiles** for each controller, up to 8, that can switch by themselves when a game opens. Export and import them.
- **Test screen**: exactly what the game receives, live.

Three themes, dark and light, in English and Spanish.

| | |
|---|---|
| ![Sticks: live view and response curve](docs/img/en/sticks.png) | ![Macros: timeline and steps](docs/img/en/macros.png) |
| ![Motion: the gyro moves the mouse](docs/img/en/motion.png) | ![Vibration and light bar](docs/img/en/light.png) |

## Which controllers work

| Controller | Connection | Status |
|---|---|---|
| EasySMX D10 | cable, 2.4 GHz receiver | ✅ Tested |
| Xbox Series X\|S | cable | ✅ Tested |
| Other controllers that Windows sees as Xbox | cable, receiver | 🟡 Should work |
| Any other USB or Bluetooth controller | — | 🟡 A wizard asks you to press each button. No vibration |
| DualShock 4 and compatible ones | cable, Bluetooth | 🟡 Not tested yet |
| DualSense and DualSense Edge | cable, Bluetooth | 🟡 Not tested yet |
| Nintendo Switch Pro | cable, Bluetooth | 🟡 Not tested yet |
| Xbox 360 and Xbox One | cable, receiver | 🟡 Not tested yet |
| Any Xbox controller | Bluetooth | 🟡 Not tested yet |
| Xbox Elite | — | ❌ Not supported |

*Not tested yet* means it's written from public documentation and checked with recorded or made-up data, but nobody has tried it with the real controller. The app says so too.

## Install

You need **Windows 10 or 11, 64-bit**. So far it has only been tested on Windows 11.

1. Download `ControlD10_0.9.0_instalar.exe` from [Releases](../../releases).
2. Open it. Windows will say **"Windows protected your PC"**, because the app isn't signed yet: click *More info → Run anyway*. If you'd rather check the file first, compare its SHA-256 with the one in the release:
   ```powershell
   Get-FileHash .\ControlD10_0.9.0_instalar.exe
   ```
3. Read the terms and accept them to continue.
4. Restart if it asks you to.

Python and everything else is included. It also installs two drivers by [Nefarius](https://github.com/nefarius), only if they're missing:

- [HidHide](https://github.com/nefarius/HidHide) hides the real controller from games.
- [ViGEmBus](https://github.com/nefarius/ViGEmBus) creates the virtual one. It works, but its author no longer updates it.

If HidHide needs it, Microsoft Visual C++ is installed as well, under [its own terms](https://visualstudio.microsoft.com/license-terms/vs2022-cruntime/).

## First steps

1. Connect your controller and click **+ Add controller**.
2. Change whatever you like and click **Save**.
3. Click **Apply to Slot 1**. From now on, the game sees the virtual controller.
4. When you finish, click the same button to remove it, or exit the app: your controller goes back to normal.

If a game was already open, close it and open it again.

## Questions

**Why does it ask for administrator permission?**
To install the drivers, to hide an Xbox controller completely, and for *Reconnect* on the D10. Windows asks you every time. Everything is explained in the [privacy document](app/legal/PRIVACY.txt).

**Does it send any data?**
No. The app never connects to the internet. HidHide does bring its own update checker, which uses it; the privacy document explains how to turn it off.

**The controller doesn't respond anywhere.**
Open Control D10 and click *Remove from Slot 1*, or exit the app. If that fails, restart Windows.

**Can I use it with Steam Input or DS4Windows?**
Better not at the same time: two programs changing the same controller get in each other's way.

**How do I remove it?**
*Settings → Apps → Control D10 → Uninstall*. It asks whether to remove the drivers and your profiles too.

**Something fails.**
In the app, go to *Settings → Copy report* and paste it in a [new issue](../../issues/new/choose). It leaves out your user name, PC name and serial numbers.

<details>
<summary><b>Run it from the source code</b></summary>

It's Python, and the code in this repository is the same that gets installed. Only Microsoft Visual C++ is missing: it comes with the installer alone, because its license doesn't allow sharing it separately. Comments and names are in Spanish.

You need Python 3.12, 64-bit. `vgamepad` opens the ViGEmBus installer the first time; HidHide can be installed from the app, in *Drivers*. HidHide needs Visual C++: if you don't have it, first install the **x64** version from [Microsoft's page](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist).

```powershell
py -3.12 -m pip install pillow numpy vgamepad
py -3.12 app\lanzador\hacer_lanzador.py
& "app\lanzador\Control D10.exe" "$PWD\app\interfaz\ventana.py" --real
```

The second line makes a copy of `pythonw.exe` with the app's name. It's needed because HidHide lets programs through by their file, and that way only this app sees the real controller, not every Python script.

To play, the installer is the better choice: it puts the app in *Program Files*, where other programs can't change what it runs as administrator.
</details>

## License

[GNU GPL version 3](LICENSE) · © 2026 Lymkapo. It comes with no warranty of any kind. The other programs it includes keep [their own licenses](app/legal/TERCEROS.txt).

Not related to Microsoft, Sony, Nintendo or EasySMX. Their names only say which controllers it works with.
