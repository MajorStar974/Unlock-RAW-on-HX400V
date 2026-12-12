# 09 — Index des adresses, réglages et valeurs

Firmware **2.10**. Adresses = offsets fichier (égaux aux adresses virtuelles dans le code et `.rodata`).
Les valeurs « en direct » datent du 6 décembre 2026.

## Réglages du backup

| BKID | Rôle | Valeur | Attribut | Offset dans `Backup.bin` |
|---|---|---|---|---|
| `0x01070013` | **type de fichier** | `00` dans l'export → **`02` = RAW+JPEG** | `0x60` (`HAS_RESET_3`, `HAS_RESET_4`) | `0x93c14` |
| `0x01070014` | qualité JPEG | `01` (Fine) ; `02` = Extra fine (non testé) | `0x60` (`HAS_RESET_3`, `HAS_RESET_4`) | `0x93c16` |
| `0x01070316` | sélecteur de liste du menu Qualité | `11` (→ Type02) | `0x01` READ_ONLY | `0x9432a` |
| `0x10708fd`, `0x1070832`, `0x1070ab1`, `0x1070ab2` | copies écrites par `setValue` si `isMR()` (type, qualité, type, qualité) | — | — | — |
| `0x1070aa9`, `0x1070aaa` | copies écrites par `setValue` sinon (type, qualité) | — | — | — |
| `0x00050088` | budget RAW (`BKID_IMAGING_DATSZ_RAW`) | `00000000` dans l'export ; en novembre, octets `c6 99 00 00` = entier **39 366** (petit-boutiste). `Exchg_Byte` fait `<< 10` → **40 310 784** octets (5184 × 3888 × 2). Ces quatre octets ne sont pas l'encodage de 40 310 784 (`00 18 67 02`) | `0x00` | `0x37594` |
| `0x000501bc` | budget RAW APS-C (`BKID_IMAGING_DATSZ_APSC_RAW`) | même essai, mêmes octets | `0x00` | `0x37a64` |
| `0x00050012` / `0x00050013` | budgets Extra fine **L 3:2** MAX / TGT (exemple ; un couple par taille et ratio) | `0` | `0x00` | `0x373bc` / `0x373c0` |
| `0x003c03b4` | gate « développement RAW » (`GetEepData`) | `00` dans l'export ; `01` écrit en nov. | `0x00` | `0x45f5e` |
| `0x01480010` | `avbizPrintLevel` | `00` | `0x00` | `0xbe6dc` |
| `0x01480011` | masque de `BizPrintf` | `00000000` | `0x00` | `0xbe6e0` |

## `CautionConfig.so` (menus)

| Quoi | Adresse |
|---|---|
| `CmnViewSettingNodeStlImageQuality::_getSubNode` | `0x108c90` |
| `cmp r3,#0x1e` (octets `1e 2b`) | `0x108cb0` |
| `tst.w r2,#0xf0000` (octets `12 f4 70 2f`) | `0x108cc4` |
| Stub `Bkup_Read` | `0x101b48` |
| Listes (cases de GOT) : Default / Type01 / Type02 | `0x19ea5c` / `0x19d4a8` / `0x197558` |
| Tableaux : Default (5) / Type01 (4) / Type02 (2) | `0x1a3f7c` / `0x1a3f94` / `0x1a3fa4` |
| Nombres d'entrées Default / Type01 / Type02 (`.data`, offset fichier = adresse − `0x8000`) | `0x1a3718` / `0x1a0c74` / `0x1a0c78` (5 / 4 / 2) |
| Nœud racine `cmnViewSettingNodeRootStlImageQuality` (`.bss`, 40 octets ; `[+4]` liste, `[+8]` nombre) | `0x1c9f54` |
| Vtable `CmnViewSettingNodeStlImageQuality` (vptr = `+8`) | `0x18fa50` |
| Constructeur du nœud (seul appelant de `_getSubNode`, stub `0x10160c`) | `0x108d1c` |
| `getSubNode` / `init` / `initSettingNode` | `0x104010` / `0x104070` / `0x10383f` |
| Nœuds RAW / RAW+JPEG / Extra fine / Fine / Standard | `0x1b088c` / `0x1a9f04` / `0x1c7838` / `0x1bab7c` / `0x1b6ea4` |
| `PropertyList` des mêmes nœuds (propriétés `0xf`/`0x10` = valeur 0 à 4) | `0x15b094` / `0x14d8f4` / `0x164c90` / `0x15dec0` / `0x1627a8` |

Patch du menu (`menu-raw`) : [docs/13](13-raw-au-menu-natif.md).

## `cmn_view_processDataMgr.so` et `wrapperSettingUtil.so`

| Quoi | Adresse |
|---|---|
| `CmnViewProcessDataElementCustomImageQuality::isValueGrayedOut` | `0x65e80` |
| `movs r2,#0x9a` (code Extra fine) | `0x65eca` |
| `CmnViewProcessDataElementCustomImageQuality::setValue` (valeur 0 RAW → type 1, 1 RAW+JPEG → type 2, 2/3/4 → type 0, qualité 2/1/0) | `0x65f1c` |
| `WrapperImageQuality::setImageQuality` / `convertValueToProcessValueId` / `_getImageQualityByModelValue` (`wrapperImageQuality.so`) | `0x165a` / `0x15de` / `0x15b0` |
| `WrapperSettingUtil::isInhOn` (requête `@M096`) | `0x2f9c` |

## `libObj.so` (20 Mo)

Sections : `.text` `0x1a15b0` (taille `0xc087e4`), `.rodata` `0xda9da0`, `.data.rel.ro` adresse
`0x12069e0` / offset `0x11fe9e0`, `.got` `0x12b1f88`, `.data` `0x12befd0`, `.bss` `0x134baa0`.

| Quoi | Adresse |
|---|---|
| `pvt_ActionSetInitLiro` (lit `0x01070013` sans condition) | `0x67c968` (lecture `0x67c9be`, appel `0x67c9d4`) |
| `pvt_ActionSetStillFormat` (lit l'octet si taille = 4) | `0x678bcc` (test `0x678c2c`, lecture `0x678d08`) |
| Lecteur zéro / non-zéro de l'octet | `0x77de68` (appelé de `0x77f968`, `0x781920`) |
| Stockages de l'identifiant `0x01070013` dans des tables | `0x674b86`, `0x67602a`, `0x79b1d4` |
| `pvt_SetStillFormatCmd` / traducteur de type (`2` → `0xbf`) | `0x6789a4` / `0x6552a2` |
| Chaîne « Invalid modelval filetype » | `0xf0193b` |
| `pvt_ExeStillCaptureStartCmd` | `0x65b8d0` (chaîne de log `0xefbb1c`) |
| `SequenceSequenceRawCaptureCmd::convertParameter` (paramètres de la commande de capture RAW) | vers `0x368c8c` ; lit `0x207d` (`detectionOff`) ; table `0xe57f30` : `0x201d`, `0x201e`, `0x2067`, `0x2068` (1re colonne = type de paramètre MWF, pas une taille) |
| Enregistrement de ces paramètres (`ModelScalarStillRecPatchToInstance`) : `0x201d` bool, `0x201e` bool, `0x2067` uchar, `0x2068` uchar, `0x207d` bool | `0x64130e` à `0x641394` (`ParamStd_Template<bool,1>` `0x19c798`, `<uchar,4>` `0x198304`, `ObjMsg::AddParam` `0x19daa8`) |
| Traducteur cité au §1.3 de `HX400V-EXFINE-FAISABILITE.md` (chemin de la qualité, accepte 0/1/2) / son appelant | `0x65527c` / `0x678a8a` |
| `SequenceSequenceRawCaptureEvt` : Begin / SetParam / Response / SeqFin | `0x368ef4` / `0x368e0e` / `0x368ea2` / `0x368d88` |
| Chaîne `SequenceSequenceRawCaptureEvt Begin seqId:0x%x` | `0xe58041` |
| `pvt_Debug_TestCmdGetInfo` | `0x640070` |
| Répartiteur de test (vfn n°17) / table `tbh` / tranche / cas 15 | `0x640b76` / `0x640b84` / `0x640b6a` / `0x640c16` |
| Vtable `ModelScalarStillRecPatch` : vfn0 / case n°17 / typeinfo / nom | `0x1248d90` / `0x1248dd4` / `0x1248d7c` / `0xef5321` |
| Fabrique `ModelScalarStillRecPatchToInstance` (modèle `0xf0`) | `0x640cd1` |
| Chaînes `INFO_NOTIFY_RAW_CAPTURE` / détail | `0xef5164` / `0xef51a1` |
| Chaînes `INFO_NOTIFY_JPEG_FILE` / détail | `0xef51dd` / `0xef5218` |
| Chaîne `INFO_RET_SET_RAW_CAPTURE` | `0xef4fba` |
| `testmode_debugPrint` / `testmode_changeDebugPrint` | `0xa34e08` / `0xa34df8` |
| Drapeau `g_flag` / table de niveaux | `.bss 0x138cc10` / `0xf86ad8` |
| Sortie de log, littéral de boîte aux lettres `0x008f0139` | `0xa34d1c`, `0xa34dac` |
| Garde `avbizPrintLevel` (case de GOT) | `0x1a1b08` (`0x12b7764`) |
| Stubs : `testmode_debugPrint` / `BizPrintf` / `osal_valloc_msg_wait` / `osal_snd_msg` / `osal_free_msg` / `vsnprintf` | `0x198ff0` / `0x1a12a4` / `0x19f48c` / `0x1a13c0` / `0x1a06f8` / `0x19e090` |

## `libmprctrl.so`

| Quoi | Adresse |
|---|---|
| `Exchg_JpgInfo` (paramètres JPEG → DSP) | `0x1db7c` |
| `IsStillRawDevelopmentSupport` (gate développement, `GetEepData(0x3c03b4)`) | `0x12898` |
| `CalcStillData_RAW` (budgets `0x50088` / `0x501bc`) | `0x173f4` |
| `MprCtrlStillMgr::CreateStillData` | `0x177c4` |
| `MprCtrlStillMgr::PrintStillBackup` | `0x1982c` |

## `libmpr.so`

| Quoi | Adresse |
|---|---|
| `SetStillFileType` (principal / VGA / vignette) | `0x57d798` |
| Suffixe `.ARW` (précédé de `\DCIM\%3ldMSDCF\DSC0%04ld.MPO` et `.ARW`) | `0x6ef23a` |

## `libBizFw.so`

| Quoi | Adresse |
|---|---|
| `OBJAVBBCBASECLASS::BizPrintf` | `0x3e7bc` |
| `envDebugPrintInit` | `0x3e750` |
| `avbizPrintLevel` | `.data 0x527bc` |
| Masque | `.bss 0x5294c` |
| Table niveau → bit | `0x45284` |
| Stubs `printf` / `AvbbcBackup::Read1Byte` / `Read4Byte` | `0x29f60` / `0x2a964` / `0x291d4` |

## Logs et commandes de test

| Quoi | Fichier | Adresse |
|---|---|---|
| `ulogio_telnetd_init` (port `htons(23)`) | `libosal_ulogio.so` | `0x4194` |
| `ulogio_file_write` | `libosal_ulogio.so` | `0x5fe0` |
| Constante de boîte aux lettres `0x008f0139` | `libosal_ulogio.so` | `0x7330`, `0x7348` |
| `testcmd_sndmsg` | `libtestcmd.so` | `0x1099` |
| `STM::rawparseImageInstance` (demande au still-rec l'encodage d'une trame RAW : message `0x2005`/`0x5017` vers `0x50435`) | `libStm.so` | `0x4234` |
| Suppression des logs `/log/ulogio_*` | `libsencore.so` | `0x16292`, `0x162aa`, `0x162c2` |

## En direct (6 déc. 2026)

| Quoi | Valeur |
|---|---|
| Processus de prise de vue | `im.elf`, PID 144 |
| Segment de code de `CautionConfig.so` | `0x77fe000`–`0x7977000` |
| Octet du sélecteur en mémoire | `0x7906cb0` (décimal 126905520) |
| Boîtier | adresse donnée par le Wi-Fi (exemple du 6 déc. : `192.168.0.30`), telnet 23, adb 5555 |
| Carte | `/mnt/sdcard/DCIM/100MSDCF/` par adb ; depuis telnet, montage FUSE `/android/mnt/sdcard` (accès non confirmé) |
| Montages vus depuis le shell telnet | `/tmp` = `/dev/nflasha10`, `/setting` = `/dev/nflasha2`, `/log` = `/dev/nflasha11`, `/system` = `/dev/dnflasha3` (vfat) ; `/android/data` = `/dev/nflasha17` ; tmpfs et FUSE sous `/android/mnt` |
| Binaires utiles | `/usr/bin/bk.elf`, `/usr/bin/ulogio.elf` |
