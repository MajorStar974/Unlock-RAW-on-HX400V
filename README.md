# Unlock RAW on the Sony DSC-HX400V

**🇬🇧 English** · [🇫🇷 Français](README.fr.md)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/A8T12BZJHN)

> The Sony **DSC-HX400V** is officially a JPEG-only bridge camera. It turns out the RAW capture
> pipeline is fully present in its firmware — the Quality menu simply never offers it. On a camera
> already jailbroken with **OpenMemories: Tweak**, setting **one backup value** makes it write a
> genuine Sony **`.ARW`** file. No firmware flashing, no code patch, fully reversible.

---

## Proof

<!--
  Add your own photos: drop the files in docs/images/ with these names.
  See docs/images/README.md. Until then, these links show as "image not found".
-->

| | |
|---|---|
| ![Camera screen showing RAW+J](docs/images/raw-j-screen.jpg) | ![JPEG preview stored inside the ARW](docs/images/DSC05296.jpg) |
| The camera's own display shows **RAW+J** | Preview inside [DSC05296.ARW](docs/images/DSC05296.ARW) (20 MB). GitHub does not display the RAW file itself. |

---

## TL;DR

On a jailbroken HX400V (root shell over telnet), one backup value controls the file type:

```sh
bk.elf w 1070013 02     # 02 -> RAW + JPEG   (01 -> RAW only, 00 -> JPEG only)
bk.elf s 0              # sync the backup store
```

- The screen shows **RAW+J**, and `.ARW` files appear on the card next to the JPEGs.
- **It survives a reboot.**
- Fully reversible: `bk.elf w 1070013 00 ; bk.elf s 0`.

The RAW capture path (still-rec, DSP, `.ARW` naming) is complete in the firmware — most likely
platform code shared with other Sony models. This model's Quality menu, which only offers Fine and
Standard, just gives no way to select it.

This repo adds a **browser control panel** and command-line tools so you don't have to type backup
commands by hand, plus the full reverse-engineering write-up.

---

## Status

Confirmed on a real HX400V (firmware 2.10) on 6 and 9 December 2026.

| Feature | Status |
|---|---|
| **RAW + JPEG** (`0x01070013 = 02`) | ✅ Works. `.ARW` + `.JPG`, screen shows "RAW+J", survives reboot. |
| **RAW only** (`0x01070013 = 01`) | ✅ Records `.ARW` only. ⚠️ Quirk: the camera may say **"card full"** even on a big card (it can't estimate a RAW-only file size — the RAW size budget is zero). The RAW still records; to clear the message, pick **Fine** in the camera menu. **RAW+JPEG avoids this.** |
| **Reversible** | ✅ Back to `00` = JPEG only. Rollback tested on the real camera. |
| **Needs nothing else** | ✅ On 9 Dec, RAW came out with the RAW size budgets at zero — the one byte is enough. *(One camera only.)* |
| **Browser control panel** | ✅ Read state, tick a box, click **Patch**. Works on the real camera. |
| **Read all hidden menus** (`menu-scan`) | ✅ Read-only. Lists, per menu, which entries this model hides. |
| **RAW in the native Quality menu** (`menu-raw`) | ⚠️ The in-memory patch writes correctly and `menu-probe` confirms it, but the on-screen menu still shows only Fine/Standard: the menu view keeps a copy of the list made at boot. No visible effect yet. Experimental. |
| **Extra fine JPEG** (`0x01070014 = 02`) | ❓ Never tested on the camera. |
| **Wi-Fi remote shutter** | ⚠️ Tool built; uses the camera's official "Smart Remote" Wi-Fi API (port 10000). Not yet run successfully in the camera's "Control with Smartphone" mode. |
| **Lossless RAW** | ❌ The ARW is Sony's lossy compressed format. No lossless path found in the firmware ([docs/11](docs/11-raw-sans-perte.md)). |

## Help wanted

RAW+JPEG works. Two follow-ups would really help, and contributions are welcome.

**Extra fine (XFine).** The firmware knows a JPEG quality above Fine: `0x01070014 = 02`. It has never been tried on a camera, and the Quality menu does not show it. Leads: [docs/13](docs/13-raw-au-menu-natif.md) and [analyses/rapports/HX400V-EXFINE.md](analyses/rapports/HX400V-EXFINE.md).

**Pure, lossless RAW.** The file we get is Sony's lossy compressed RAW (11-bit codes, one byte per photosite). No uncompressed or lossless setting was found in firmware 2.10. What was searched, and what is still open: [docs/11](docs/11-raw-sans-perte.md).

Another HX400V, another firmware, or a Sony compact of the same generation is already useful data. Open an [issue](https://github.com/MajorStar974/Unlock-RAW-on-HX400V/issues) or a pull request. The license is GNU GPL v3, so what you add stays free.

---

## Quick start

**Prerequisites:** an HX400V jailbroken with OpenMemories: Tweak. In the app, on the Developer
tab, turn on **Wi-Fi**, **Telnet** (port 23, the port these tools use) and **ADB** (port 5555,
to see the files on the card). Join the camera to the same Wi-Fi as the computer: the router
then gives it an address. `192.168.0.30` in the examples is one network's address. Yours depends
on your network setup, and it changes. See
[docs/02](docs/02-prerequis-et-connexion.md). **Back up your full
backup store first** ([docs/03](docs/03-activer-le-raw.md)).

**Easiest — the control panel** (a page in your browser: see the camera's state, tick what you want,
click Patch):

```bash
./panneau.sh 192.168.0.30
```

Then open `http://127.0.0.1:8765/` if it doesn't open by itself. Replace `192.168.0.30` with the
address the Wi-Fi gave your camera.

**Command line:**

```bash
python3 -I tools/raw_exfine_live.py status  --host 192.168.0.30     # read current state
python3 -I tools/raw_exfine_live.py raw-on  --yes --host 192.168.0.30   # RAW + JPEG
python3 -I tools/raw_exfine_live.py raw-off --yes --host 192.168.0.30   # back to JPEG only
```

Every write first saves the current values to `sauvegardes-hx400v/` on your PC; if it can't read
them, it writes nothing.

**Wi-Fi remote shutter** (no telnet, works anywhere): on the camera, MENU → "Control with
Smartphone", join the Wi-Fi it shows, then `./declencheur.sh` ([docs/15](docs/15-declencheur-a-distance.md)).

---

## Rollback & safety

- **Back to JPEG only:** `raw-off --yes`, or by hand `bk.elf w 1070013 00 ; bk.elf s 0`.
- **Back to exact previous values:** the tool saves them before every write; `restore-saved --yes`
  puts them back.
- **What changes:** one backup value. Nothing is flashed, no firmware or code is modified.
- **Not "100 % safe":** nobody can guarantee that for an unsupported change on a jailbroken camera,
  validated on a single device. The known risks are small and each has a safeguard
  ([docs/12](docs/12-retour-arriere-et-securite.md)).
- The native-menu patch (`menu-raw`) lives in RAM only: a reboot clears it.

---

## How it works (short)

When you set the file type to `02`, the capture pipeline writes an ARW — that value is **not** gated
by the menu. The reason the HX400V's menu doesn't *offer* RAW is a separate, per-model gate: the
Quality menu reads a model selector (`0x01070316 = 0x11` on this camera) and picks an entry list that
has no RAW rows. Writing the file type directly skips the menu entirely. Full chain, addresses and
disassembly: [docs/04](docs/04-analyse-complete.md) and [docs/10](docs/10-fonctionnement-et-reproduction.md).

---

## Documentation

The detailed reverse-engineering write-up is in **French**, under `docs/`:

| # | Document |
|---|---|
| 01 | [Result and proof](docs/01-resultat-et-preuves.md) |
| 02 | [Prerequisites and connection](docs/02-prerequis-et-connexion.md) |
| 03 | [Enabling RAW](docs/03-activer-le-raw.md) |
| 04 | [Full analysis](docs/04-analyse-complete.md) |
| 05 | [Live-test log](docs/05-journal-du-test-live.md) |
| 06 | [Logs, trace and test commands](docs/06-logs-trace-et-testcmd.md) |
| 07 | [Limits and leads](docs/07-limites-et-pistes.md) |
| 08 | [Reverse-engineering methods](docs/08-methodes-de-retro-ingenierie.md) |
| 09 | [Address index](docs/09-index-adresses.md) |
| 10 | [How it works & how to reproduce](docs/10-fonctionnement-et-reproduction.md) |
| 11 | [Lossless RAW](docs/11-raw-sans-perte.md) |
| 12 | [Rollback and safety](docs/12-retour-arriere-et-securite.md) |
| 13 | [RAW in the native menu](docs/13-raw-au-menu-natif.md) |
| 14 | [Hidden menus](docs/14-menus-caches.md) |
| 15 | [Wi-Fi remote shutter](docs/15-declencheur-a-distance.md) |
| 16 | [HDR and RAW](docs/16-hdr-et-raw.md) |

Also: [tools/README](tools/README.md) (the scripts), [analyses/README](analyses/README.md) (the
original analysis reports), `tests/` (offline tests against a fake camera).

---

## What is deliberately **not** in this repo

- **No Sony firmware**, no extracted libraries (`.so`, `.elf`), no keys.
- **No `Backup.bin`** or backup export: it holds per-camera data.
- **No photos** other than the proof images you add under `docs/images/`.

Addresses and values in the docs come from analysing firmware 2.10. To redo the static analysis you
need to extract your own firmware (the tools say where they expect it).

---

## Disclaimer

Personal use, at your own risk. The jailbreak and writing internal settings are not supported by
Sony. The recipe **flashes nothing** and writes **no code**: it changes one reversible setting. It
was validated on **one camera**, and only on firmware **2.10**. On a never-modified HX400V it is not
yet independently proven (see [docs/07](docs/07-limites-et-pistes.md)).

**Confidence tags** used throughout the docs: **[établi]** (seen live, or address/bytes verified),
**[inféré]** (consistent but unverified), **[non vérifié]** (hypothesis to test), **[avis]** (opinion).

## License

Copyright (C) 2026 Major. [GNU GPL v3](LICENSE) or any later version. You can use, share
and change this code and documentation. If you distribute a changed version, you keep the same
license and you ship the source. No warranty. This covers the code and documentation in this
repo, not any Sony material (which is not included).
