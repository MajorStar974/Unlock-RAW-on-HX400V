# 14 — Les menus du boîtier : entrées que le modèle peut cacher

Étiquettes : **[établi]** · **[inféré]** · **[non vérifié]** · **[avis]**.

## En bref

- Le mécanisme qui cachait le RAW n'est pas propre au menu Qualité. Dans `CautionConfig.so`, **84
  menus** ont une fonction `_getSubNode` qui lit le même sélecteur de modèle `0x01070316` (chacune
  charge `r0 = 0x01070316` et appelle `Bkup_Read`, une seule fois) et choisit une liste d'entrées
  parmi plusieurs. **[établi, statique]**
- Au total, le firmware contient **236 familles de listes** ; **89** ont plusieurs variantes, et pour
  **85** d'entre elles les variantes n'ont pas toutes les mêmes entrées. **[établi, statique]**
- **Quelle variante le HX400V utilise n'est pas déduit ici**, sauf pour Qualité (Type02, [docs/13](13-raw-au-menu-natif.md)).
  Les fonctions de choix prennent des formes trop variées (tables de saut, masques, comparaisons en
  chaîne) pour être tranchées à la main sans risque d'erreur. La réponse exacte se lit sur le
  boîtier, en lecture seule : `menu-scan` (§3).
- Une entrée cachée n'est **pas** une fonction disponible. Beaucoup visent d'autres appareils
  (monture E, APS-C, flash sans fil, télécommande…). Le RAW a marché parce que toute la chaîne de
  capture existait ; chaque autre entrée serait à vérifier séparément. **[avis]**

## 1. Comment ces listes sont construites

Même schéma que pour Qualité ([docs/13 §2](13-raw-au-menu-natif.md)) :

- chaque famille `F` a des listes `cmnViewSettingNodesF<Variante>` (`Default`, `Type01`, `Type02`…)
  et leur nombre d'entrées `cmnViewSettingNodesNumOfF<Variante>` ;
- chaque entrée est un nœud `cmnViewSettingNode…`, avec sa `PropertyList` (propriété `0xf` = sa
  valeur, quand elle existe) ;
- le nœud du menu garde en `[+4]` l'adresse de la liste retenue et en `[+8]` son nombre : les 84
  fonctions `_getSubNode` écrivent toutes à ces deux places.

**[établi, statique]** pour les symboles, les listes et les nombres, relus depuis le fichier par
`tools/map_menus.py`, et pour les écritures en `[+4]`/`[+8]`. La carte complète est dans
`tools/data/menus-hx400v-v210.json`.

## 2. Ce que la carte contient

Pour chaque famille : ses variantes (adresse, nombre, entrées avec leur valeur) et les entrées
« candidates », c'est-à-dire absentes d'au moins une variante. Une candidate n'est pas forcément
cachée sur le HX400V : elle peut être dans sa variante et absente d'une autre.

La carte ne contient que des noms, des adresses, des nombres d'entrées et des valeurs tirés du
firmware, pas de code.

## 3. Lire sur le boîtier ce qui est caché (lecture seule)

```bash
python3 -I tools/raw_exfine_live.py menu-scan --host 192.168.0.30 --out menus-boitier.json
```

L'outil lit en une fois la zone `.bss` de `CautionConfig.so` dans la mémoire du process (environ
140 Kio), y repère les nœuds dont `[+4]` pointe sur une liste connue, en vérifiant que leur vtable
est dans `.data.rel.ro` et que `[+8]` vaut le nombre de cette liste. Pour chaque menu, il affiche
la variante utilisée et les entrées des autres variantes qui n'y sont pas : ce sont les entrées
**réellement cachées sur ce boîtier**. Rien n'est écrit sur le boîtier : la mémoire est lue par `dd`
et convertie en texte à la volée par `od`.

Un menu « non trouvé » veut dire **inconnu**, pas « rien de caché » : aucun nœud de `.bss` ne pointe
sur ses listes. Ses nœuds sont peut-être créés ailleurs (sur le tas), ou leur vtable n'est pas dans
cette bibliothèque. **[inféré]**

**[non vérifié en direct]** : `menu-scan` a été testé sur le faux boîtier, pas encore sur le vrai.

## 4. Et après ?

Pour chaque entrée cachée qui t'intéresse, il faudrait :

1. savoir si le matériel du HX400V peut la faire (souvent non : monture E, APS-C, flash externe) ;
2. trouver le réglage du backup qu'elle écrit (comme `0x01070013` pour le RAW) et ce qui le lit ;
3. l'essayer, réversiblement, comme pour le RAW.

Le patch du menu ([docs/13](13-raw-au-menu-natif.md)) pourrait en principe s'appliquer à n'importe
quel menu. Mais une valeur choisie dans un menu est enregistrée et relue à chaque démarrage : une
valeur que le boîtier ne sait pas traiter pourrait le gêner à chaque allumage. C'est pourquoi le
panneau de contrôle (`tools/hx400v_panneau.py`) n'a pour l'instant des interrupteurs que pour les
réglages identifiés (type de fichier, qualité, RAW au menu Qualité ; leurs valeurs non testées
demandent une confirmation), et affiche le reste en lecture seule. **[avis]**

## 5. Les 85 menus dont les listes diffèrent

Colonnes : variantes (nombre d'entrées) ; nombre d'entrées candidates ; les premières. La liste
complète est dans la carte JSON.

| Menu (famille) | Variantes | Candidates | Exemples |
|---|---|---|---|
| `AELButton` | Default (60), Type01 (30), Type02 (35), Type03 (48), Type04 (43), Type09 (43) | 38 | `AELButtonAFLock`, `AELButtonAFMFHold`, `AELButtonAFMFToggle`, `AELButtonAFOn`, `AELButtonAFRangeControl`, `AELButtonAFareaPhase`, `AELButtonAperturePreview`, `AELButtonAspectRatio` … (+30) |
| `AfAreaContrastdetectAF` | Default (4), Type01 (4), Type02 (3), Type03 (4), Type04 (2) | 2 | `FlexibleSpot`, `SemiWide` |
| `AFMFButton` | Default (57), Type01 (48), Type09 (46) | 11 | `AFMFButtonAFLock`, `AFMFButtonAFRangeControl`, `AFMFButtonAudioLevelDisplay`, `AFMFButtonAudioRecordingLevel`, `AFMFButtonCtrlSmartphone`, `AFMFButtonFELhold`, `AFMFButtonFELtoggle`, `AFMFButtonFocusHold` … (+3) |
| `AfRangeButton` | Default (43), Type01 (36) | 7 | `AfRangeButtonAspectRatio`, `AfRangeButtonDownloadApplication`, `AfRangeButtonInCameraGuide`, `AfRangeButtonRegisterApplicationList`, `AfRangeButtonSendtoSmartphone`, `AfRangeButtonShootingmode`, `AfRangeButtonSoftSkinMode` |
| `AfTrackingDuration` | Default (4), Type02 (2) | 2 | `Low`, `Mid` |
| `BracketCont` | Default (14), Type01 (9), Type02 (7), Type07 (5), Type08 (3) | 14 | `Cont0pt3EV`, `Cont0pt3EV3Image`, `Cont0pt3EV5Image`, `Cont0pt5EV3Image`, `Cont0pt5EV5Image`, `Cont0pt7EV`, `Cont0pt7EV3Image`, `Cont0pt7EV5Image` … (+6) |
| `BracketSingle` | Default (10), Type01 (9), Type02 (7), Type06 (5) | 5 | `Single0pt3EV`, `Single0pt3EV5Image`, `Single0pt5EV3Image`, `Single0pt5EV5Image`, `Single0pt7EV5Image` |
| `Cbutton` | Default (58), Type01 (42) | 16 | `CbuttonAFLock`, `CbuttonAFOn`, `CbuttonAFRangeControl`, `CbuttonAperturePreview`, `CbuttonDigitalZoom`, `CbuttonDownloadApplication`, `CbuttonExposureComp`, `CbuttonFELhold` … (+8) |
| `CenterButton` | Default (62), Type01 (43), Type10 (44) | 28 | `CenterButtonAFLock`, `CenterButtonAFOn`, `CenterButtonAFRangeControl`, `CenterButtonAFareaPhase`, `CenterButtonAperturePreview`, `CenterButtonAudioLevelDisplay`, `CenterButtonAudioRecLevel`, `CenterButtonCtrlSmartphone` … (+20) |
| `CenterButton2` | Default (58), Type01 (49) | 9 | `CenterButtonAFLock`, `CenterButtonAFRangeControl`, `CenterButtonCtrlSmartphone`, `CenterButtonFELhold`, `CenterButtonFELtoggle`, `CenterButtonFocusHold`, `CenterButtonMovieRec`, `CenterButtonShootingmode` … (+1) |
| `ContrastAF_FocusSet` | Default (7), Type01 (6), Type02 (6), Type03 (6), Type04 (6) | 1 | `Local` |
| `ContSelftimer` | Default (2), Type01 (2), Type02 (1) | 1 | `5Images` |
| `CreativeStyle` | Default (98), Type05 (7) | 91 | `Autumnleaves`, `CAutumLeavesBox_1`, `CAutumLeavesBox_2`, `CAutumLeavesBox_3`, `CAutumLeavesBox_4`, `CAutumLeavesBox_5`, `CAutumLeavesBox_6`, `CBlack_n_WhiteBox_1` … (+83) |
| `CustomButton` | Default (44), Type01 (36), Type02 (21) | 28 | `CustomButtonAELHold`, `CustomButtonAFLock`, `CustomButtonAFMFHold`, `CustomButtonAFMFToggle`, `CustomButtonAFOn`, `CustomButtonAFRangeControl`, `CustomButtonAperturePreview`, `CustomButtonAspectRatio` … (+20) |
| `CustomFinderLCD` | Default (4), Type01 (4), Type02 (2), Type03 (3) | 3 | `Finder`, `Manual`, `Monitor` |
| `CustomFunction` | Default (2), Type01 (2), Type02 (1) | 1 | `Page2` |
| `CustomFunction1` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CustomFunction1AudioRecordingLevel`, `CustomFunction1AudioRecordingLevelDisplay`, `CustomFunction1AutoBackLight`, `CustomFunction1Cinematone`, `CustomFunction1CreativeStyle`, `CustomFunction1DROAutoHDR`, `CustomFunction1ExposureComp`, `CustomFunction1FocusMode` … (+15) |
| `CustomFunction10` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction10AudioRecordingLevel`, `CustomFunction10AudioRecordingLevelDisplay`, `CustomFunction10AutoBackLight`, `CustomFunction10Cinematone`, `CustomFunction10Gain`, `CustomFunction10MovieSteadyShot`, `CustomFunction10NDFilter` … (+15) |
| `CustomFunction11` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction11AudioRecordingLevel`, `CustomFunction11AudioRecordingLevelDisplay`, `CustomFunction11AutoBackLight`, `CustomFunction11Cinematone`, `CustomFunction11Gain`, `CustomFunction11MovieSteadyShot`, `CustomFunction11NDFilter` … (+15) |
| `CustomFunction12` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction12AudioRecordingLevel`, `CustomFunction12AudioRecordingLevelDisplay`, `CustomFunction12AutoBackLight`, `CustomFunction12Cinematone`, `CustomFunction12Gain`, `CustomFunction12MovieSteadyShot`, `CustomFunction12NDFilter` … (+15) |
| `CustomFunction2` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CustomFunction2AudioRecordingLevel`, `CustomFunction2AudioRecordingLevelDisplay`, `CustomFunction2AutoBackLight`, `CustomFunction2Cinematone`, `CustomFunction2CreativeStyle`, `CustomFunction2DROAutoHDR`, `CustomFunction2ExposureComp`, `CustomFunction2FocusMode` … (+15) |
| `CustomFunction3` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction3AudioRecordingLevel`, `CustomFunction3AudioRecordingLevelDisplay`, `CustomFunction3AutoBackLight`, `CustomFunction3Cinematone`, `CustomFunction3Gain`, `CustomFunction3MovieSteadyShot`, `CustomFunction3NDFilter` … (+15) |
| `CustomFunction4` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction4AudioRecordingLevel`, `CustomFunction4AudioRecordingLevelDisplay`, `CustomFunction4AutoBackLight`, `CustomFunction4Cinematone`, `CustomFunction4Gain`, `CustomFunction4MovieSteadyShot`, `CustomFunction4NDFilter` … (+15) |
| `CustomFunction5` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction5AudioRecordingLevel`, `CustomFunction5AudioRecordingLevelDisplay`, `CustomFunction5AutoBackLight`, `CustomFunction5Cinematone`, `CustomFunction5Gain`, `CustomFunction5MovieSteadyShot`, `CustomFunction5NDFilter` … (+15) |
| `CustomFunction6` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction6AudioRecordingLevel`, `CustomFunction6AudioRecordingLevelDisplay`, `CustomFunction6AutoBackLight`, `CustomFunction6Cinematone`, `CustomFunction6Gain`, `CustomFunction6MovieSteadyShot`, `CustomFunction6NDFilter` … (+15) |
| `CustomFunction7` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction7AudioRecordingLevel`, `CustomFunction7AudioRecordingLevelDisplay`, `CustomFunction7AutoBackLight`, `CustomFunction7Cinematone`, `CustomFunction7Gain`, `CustomFunction7MovieSteadyShot`, `CustomFunction7NDFilter` … (+15) |
| `CustomFunction8` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction8AudioRecordingLevel`, `CustomFunction8AudioRecordingLevelDisplay`, `CustomFunction8AutoBackLight`, `CustomFunction8Cinematone`, `CustomFunction8Gain`, `CustomFunction8MovieSteadyShot`, `CustomFunction8NDFilter` … (+15) |
| `CustomFunction9` | Default (36), Type01 (25), Type02 (28), Type03 (28), Type04 (26), Type05 (28), Type06 (24), Type07 (22), Type08 (26) | 23 | `CreativeStyle`, `CustomFunction9AudioRecordingLevel`, `CustomFunction9AudioRecordingLevelDisplay`, `CustomFunction9AutoBackLight`, `CustomFunction9Cinematone`, `CustomFunction9Gain`, `CustomFunction9MovieSteadyShot`, `CustomFunction9NDFilter` … (+15) |
| `CustomFunctionPage1` | Default (17), Type01 (4), Type02 (6), Type03 (3), Type04 (6), Type05 (4), Type06 (6), Type07 (4), Type08 (6), Type09 (1) | 17 | `AELButton`, `AFMFButton`, `Cbutton`, `CenterButton`, `CustomButton`, `CustomOne`, `CustomThree`, `CustomTwo` … (+9) |
| `CustomFunctionPage2` | Default (8), Type01 (1), Type02 (4), Type03 (1) | 7 | `AfRangeButton`, `CenterButton`, `LeftButton`, `ManualCtrlDialMovie`, `ManualCtrlDialStill`, `RightButton`, `SmartTeleConvertorButton` |
| `CustomGridLine` | Default (5), Type01 (2), Type02 (4) | 4 | `Diag_Square_Grid`, `ON`, `Square_Grid`, `Three_partition` |
| `CustomLCDBrightness` | Default (10), Type01 (3), Type02 (2), Type03 (2), Type04 (2), Type05 (1) | 10 | `Auto`, `Bright`, `Manual`, `Minus1`, `Minus2`, `Normal`, `Plus1`, `Plus2` … (+2) |
| `CustomMovieButton` | Default (4), Type01 (2), Type02 (2) | 4 | `All`, `Movie`, `Off`, `On` |
| `CustomOne` | Default (56), Type01 (48) | 8 | `CustomOneAFLock`, `CustomOneAFRangeControl`, `CustomOneCtrlWithSmartphone`, `CustomOneFELhold`, `CustomOneFELtoggle`, `CustomOneFocusHold`, `CustomOneShootingmode`, `CustomOneSmartTelecon` |
| `CustomThree` | Default (56), Type01 (48) | 8 | `CustomThreeAFLock`, `CustomThreeAFRangeControl`, `CustomThreeCtrlWithSmartphone`, `CustomThreeFELhold`, `CustomThreeFELtoggle`, `CustomThreeFocusHold`, `CustomThreeShootingmode`, `CustomThreeSmartTelecon` |
| `CustomTwo` | Default (56), Type01 (48) | 8 | `CustomTwoAFLock`, `CustomTwoAFRangeControl`, `CustomTwoCtrlWithSmartphone`, `CustomTwoFELhold`, `CustomTwoFELtoggle`, `CustomTwoFocusHold`, `CustomTwoShootingmode`, `CustomTwoSmartTelecon` |
| `DialLock` | Default (5), Type01 (2) | 3 | `All`, `ControlWheel`, `Off` |
| `DownButton` | Default (51), Type01 (38), Type10 (37) | 21 | `DownButtonAFLock`, `DownButtonAFRangeControl`, `DownButtonAFareaPhase`, `DownButtonAudioLevelDisplay`, `DownButtonAudioRecLevel`, `DownButtonCtrlSmartphone`, `DownButtonDigitalZoom`, `DownButtonDownloadApplication` … (+13) |
| `DownButton2` | Default (51), Type01 (38), Type02 (41), Type11 (36) | 19 | `DownButtonAFRangeControl`, `DownButtonAFareaPhase`, `DownButtonCtrlSmartphone`, `DownButtonDigitalZoom`, `DownButtonDownloadApplication`, `DownButtonExposureComp`, `DownButtonFELtoggle`, `DownButtonFocusHold` … (+11) |
| `DriveMode` | Default (12), Type01 (8), Type08 (7), Type09 (5), Type10 (7), Type11 (8) | 9 | `BracketCont`, `BracketSingle`, `ContSelftimer`, `DROadvBracket`, `RemoteCdr`, `SelfPortrait`, `ShootingContEmountMid`, `SpdPriorityCont` … (+1) |
| `ExposureCompensation` | Default (52), Type01 (52), Type02 (19), Type03 (13) | 39 | `3evneg_2_3`, `3evneg_2_7`, `3evneg_3_0`, `3evneg_3_3`, `3evneg_3_7`, `3evneg_4_0`, `3evneg_4_3`, `3evneg_4_7` … (+31) |
| `ExposureMode` | Default (13), Type01 (12), Type02 (12) | 2 | `Panorama`, `iPanorama` |
| `ExpSceneSelection` | Default (20), Type01 (12), Type02 (13), Type03 (9), Type04 (14) | 14 | `AdvanceSportsAction`, `BackLightHDR`, `BackgroundDefocus`, `Beach`, `Fireworks`, `Gourmet`, `HighSensitivity`, `Macro` … (+6) |
| `FaceDetect_SmileShutter` | Default (4), Type00 (4), Type01 (2), Type02 (3), Type03 (4) | 2 | `ON_PriorityOnResisteredFace`, `SmileShutterOn` |
| `FlashComp` | Default (32), Type01 (32), Type02 (13) | 19 | `neg_2_3`, `neg_2_7`, `neg_3_0`, `pos_2_3`, `pos_2_7`, `pos_3_0`, `step_0_0`, `stepneg_0_5` … (+11) |
| `FlashMode` | Default (25), Type01 (6), Type04 (5), Type05 (5) | 21 | `AdvancedFlash`, `FlashModeAutoFlash_RedEye`, `FlashModeFillFlash_RedEye`, `FlashModeManualFlash_1_1`, `FlashModeManualFlash_1_16`, `FlashModeManualFlash_1_16_Rear`, `FlashModeManualFlash_1_16_RedEye`, `FlashModeManualFlash_1_1_Rear` … (+13) |
| `FocusHoldButton` | Default (44), Type01 (37), Type02 (32) | 13 | `FocusHoldButtonAFMFHold`, `FocusHoldButtonAFMFToggle`, `FocusHoldButtonAFRangeControl`, `FocusHoldButtonAspectRatio`, `FocusHoldButtonDownloadApplication`, `FocusHoldButtonFELhold`, `FocusHoldButtonFELtoggle`, `FocusHoldButtonInCameraGuide` … (+5) |
| `FocusMode` | Default (7), Type01 (5), Type04 (4), Type05 (4), Type06 (3) | 5 | `AF_A`, `AF_C`, `AF_Z`, `DMF`, `SemiManual` |
| `ISOButton` | Default (43), Type01 (36), Type02 (31) | 13 | `ISOButtonAFMFHold`, `ISOButtonAFMFToggle`, `ISOButtonAFRangeControl`, `ISOButtonAspectRatio`, `ISOButtonDownloadApplication`, `ISOButtonFELhold`, `ISOButtonFELtoggle`, `ISOButtonInCameraGuide` … (+5) |
| `ISOSensitivity` | Default (37), Type09 (24), Type10 (19), Type11 (9), Type12 (27), Type13 (8) | 30 | `1000`, `10000`, `100EXP`, `125`, `1250`, `12800`, `160`, `16000` … (+22) |
| `LeftButton` | Default (52), Type01 (38), Type02 (24), Type10 (37), Type11 (37) | 32 | `LeftButtonAELToggle`, `LeftButtonAFLock`, `LeftButtonAFRangeControl`, `LeftButtonAFareaPhase`, `LeftButtonAudioLevelDisplay`, `LeftButtonAudioRecLevel`, `LeftButtonCtrlSmartphone`, `LeftButtonDeactivatetheLCD` … (+24) |
| `LeftButton2` | Default (47), Type01 (41), Type02 (24) | 23 | `LeftButtonAELToggle`, `LeftButtonAFRangeControl`, `LeftButtonAFareaPhase`, `LeftButtonAudioLevelDisplay`, `LeftButtonAudioRecLevel`, `LeftButtonCtrlSmartphone`, `LeftButtonDeactivatetheLCD`, `LeftButtonDownloadApplication` … (+15) |
| `MeteringMode` | Default (5), Type01 (3), Type02 (3) | 4 | `Center`, `CenterWeighted`, `Multi`, `MultiSegment` |
| `Miniature` | Default (7), Type1 (6) | 1 | `MiniatureAuto` |
| `MovieExpoMode` | Default (12), Type01 (4), Type02 (8) | 12 | `A`, `Beach`, `Fireworks`, `HighSensitivity`, `IntelligentAuto`, `Landscape`, `M`, `NightView` … (+4) |
| `MovieExposureMode` | Default (11), Type01 (4), Type02 (8) | 12 | `MovieA`, `MovieBeach`, `MovieFireworks`, `MovieHighSensitivity`, `MovieIntelligentAuto`, `MovieLandscape`, `MovieM`, `MovieNightView` … (+4) |
| `MovieFileFormat` | Default (14), Type01 (3), Type02 (3) | 11 | `AVCHD_FH_MR`, `AVCHD_FX_MR`, `AVCHD_FZ_MR`, `FRAMERATE_24p_MR`, `FRAMERATE_25p_MR`, `FRAMERATE_50i_MR`, `FRAMERATE_50p_MR`, `FRAMERATE_60i_MR` … (+3) |
| `MovieRecordingSetting` | Default (15), Type01 (12), Type02 (8), Type03 (8), Type05 (6) | 15 | `1280x720_6M`, `Fifty_i_17M_FH`, `Fifty_i_24M_FX`, `Fifty_i_9M_HQ`, `Fifty_p_28M_PS`, `One440x1080_12M`, `Sixty_i_17M_FH`, `Sixty_i_24M_FX` … (+7) |
| `MultiFrameNoiseReduct` | Default (12), Type01 (11), Type03 (9) | 3 | `MultiFrameNoiseReduct102400`, `MultiFrameNoiseReduct25600`, `MultiFrameNoiseReduct51200` |
| `ObjectTracking` | Default (3), Type1 (2) | 1 | `OnSOne` |
| `PhaseDetectionAF` | Default (4), Type01 (4), Type02 (3) | 1 | `SemiWide` |
| `PlaybackDisplay` | Default (3), Type01 (2) | 1 | `Auto_Rotate` |
| `PreviewButton` | Default (43), Type01 (31), Type02 (36) | 13 | `PreviewButtonAFMFHold`, `PreviewButtonAFMFToggle`, `PreviewButtonAFRangeControl`, `PreviewButtonAspectRatio`, `PreviewButtonDownloadApplication`, `PreviewButtonFELhold`, `PreviewButtonFELtoggle`, `PreviewButtonInCameraGuide` … (+5) |
| `RightButton` | Default (52), Type01 (24), Type02 (38), Type03 (39), Type10 (37), Type11 (37) | 32 | `RightButtonAELToggle`, `RightButtonAFLock`, `RightButtonAFRangeControl`, `RightButtonAFareaPhase`, `RightButtonAudioLevelDisplay`, `RightButtonAudioRecLevel`, `RightButtonCtrlSmartphone`, `RightButtonDeactivatetheLCD` … (+24) |
| `RightButton2` | Default (48), Type01 (24), Type02 (33), Type03 (41) | 27 | `RightButtonAELToggle`, `RightButtonAFRangeControl`, `RightButtonAFareaPhase`, `RightButtonAudioLevelDisplay`, `RightButtonAudioRecLevel`, `RightButtonCtrlSmartphone`, `RightButtonDeactivatetheLCD`, `RightButtonDigitalZoom` … (+19) |
| `SceneSelection` | Default (20), Type01 (8), Type06 (14), Type07 (14) | 15 | `AdvanceSports`, `AntiMotionBlur`, `BackLightHDR`, `BackgroundDefocus`, `Beach`, `FireWorks`, `Gourmet`, `HighSensitivity` … (+7) |
| `ScnSelection` | Default (17), Type05 (14) | 3 | `Macro`, `SportsAction`, `Sunset` |
| `SetupAPSCSizeRecording` | Default (3), Type01 (3), Type02 (2) | 1 | `Off` |
| `SetupAudioSignals` | Default (3), Type01 (2) | 1 | `Shutter` |
| `SetupHDMIResolution` | Default (8), Type01 (8), Type02 (3) | 5 | `480i_NTSC`, `480i_PAL`, `480p_NTSC`, `480p_PAL`, `720p_480p` |
| `SetupLCDBrightness` | Default (10), Type01 (3), Type02 (2), Type03 (2), Type04 (2), Type05 (5) | 10 | `Auto`, `Bright`, `Manual`, `Minus1`, `Minus2`, `Normal`, `Plus1`, `Plus2` … (+2) |
| `SetupPowerSave` | Default (3), Type01 (2), Type02 (3) | 1 | `Off` |
| `SetupStartPowerSave` | Default (14), Type01 (5), Type02 (4), Type03 (5), Type04 (4) | 14 | `Five_Minutes`, `Five_Minutes_DSC`, `Five_Minutes_KN`, `One_Minutes`, `One_Minutes_DSC`, `One_Minutes_KN`, `Ten_Seconds`, `Thirty_Minutes` … (+6) |
| `SetupUSBConnection` | Default (4), Type01 (4), Type02 (3) | 1 | `USBRemotePC` |
| `ShootingCont` | Default (3), Type01 (2) | 1 | `ContMid` |
| `ShootingMode` | Default (26), Type03 (12), Type05 (14) | 21 | `A`, `ISweepPanorama`, `M`, `MovieA`, `MovieBeach`, `MovieFireworks`, `MovieHighSenitivity`, `MovieLandscape` … (+13) |
| `SmartTeleConvertorButton` | Default (43), Type01 (35) | 8 | `SmartTeleConvertorButtonAspectRatio`, `SmartTeleConvertorButtonDeactivatetheLCD`, `SmartTeleConvertorButtonDownloadApplication`, `SmartTeleConvertorButtonInCameraGuide`, `SmartTeleConvertorButtonRegisterApplicationList`, `SmartTeleConvertorButtonSendtoSmartphone`, `SmartTeleConvertorButtonShootingmode`, `SmartTeleConvertorButtonSoftSkinMode` |
| `StillFlashControl` | Default (3), Type01 (2), Type02 (3) | 1 | `Manual_flash` |
| `StillHighISONR` | Default (4), Type01 (3), Type02 (3), Type03 (2) | 2 | `High`, `Off` |
| `StillImageSize` | Default (75), Type01 (21), Type02 (12), Type03 (12), Type04 (12), Type05 (11), Type11 (6), Type14 (6), Type15 (11), Type16 (11) | 75 | `20M_L_13M_MR`, `20M_L_17M_MR`, `20M_L_18M_MR`, `20M_L_20M_MR`, `20M_M_10M_MR`, `20M_M_6_5M_MR`, `20M_M_8_4M_MR`, `20M_S_3_7M_MR` … (+67) |
| `StillPanoramaImageSize` | Default (3), Type0 (2), Type1 (3), Type2 (2) | 1 | `360Deg` |
| `StlImageAspectRatio` | Default (4), Type01 (2) | 2 | `Four_Three`, `One_One` |
| `StlImageQuality` | Default (5), Type01 (4), Type02 (2) | 3 | `ExtraFine`, `RAW`, `RAW_JPEG` |
| `WBbracket` | Default (3), Type01 (2), Type02 (1) | 3 | `WBHigh`, `WBLow`, `WBWB` |
| `WhiteBalance` | Default (16), Type01 (15), Type02 (15), Type05 (13), Type06 (9), Type08 (10) | 8 | `ColorTempColorFilter`, `Custom`, `Custom1`, `Custom2`, `Custom3`, `FluorescentWarmWhite`, `Shade`, `UnderwaterAuto` |
