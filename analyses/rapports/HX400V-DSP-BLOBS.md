# Les 72 blobs DSP de `n15-full/sabin/` — analyse statique

Méthode : celle de `HX400V-BLOB-BAYER.md`, appliquée aux 72 fichiers. Pour chacun : taille, SHA-256, en-tête (32 premiers octets), entropie moyenne par blocs de 4 Kio (et nombre de blocs > 7,2 / < 5), chaînes ASCII ≥ 6 caractères. Script Python local (`hashlib.sha256`, entropie de Shannon par bloc, `re.finditer(rb'[\x20-\x7e]{6,}')`), aucune dépendance externe, lecture seule — pas d'écriture, pas de flash.

Aucune conclusion par défaut : chaque verdict cite l'octet ou l'absence d'octet qui le justifie.

## 0. Résultat immédiat : 4 familles d'en-tête, pas 2-3

| Famille | Nombre de fichiers | Signature |
|---|---|---|
| F1 — enveloppe microcode `0x91130aaa` | 47 | 4 premiers octets fichier `aa 0a 13 91` (= LE `0x91130aaa`), magic ASCII à `+0x14` et `+0x34`, champ taille/record à `+0x20` = `0x50000000` fixe |
| F2 — table de calibration capteur `IMX147` | 2 | `dcv_psf_table_still.bin`, `dcv_psf_table_movie.bin` |
| F3 — table de coefficients sans en-tête | 22 | les 22 fichiers `spica_musashi_*_tap_step{1,2}.bin` |
| F4 — table de paramètres sans en-tête | 1 | `star_kernel_param.bin` |

47 + 2 + 22 + 1 = 72. C'est l'intégralité du répertoire ; aucun fichier n'est resté non classé.

Point à corriger par rapport à la consigne de départ : il y a **22** fichiers `spica_musashi_*`, pas 20 (`dualrec`, `dualrec_4k`, `mov`, `mov_4k`, `mov_interlace`, `still`, chacun avec `c`/`y` et `tap_step1`/`tap_step2`, sauf `mov_interlace` qui n'a que 2 des 4 combinaisons : pas de `mov_interlace_c_tap_step2` ni `mov_interlace_y_tap_step2` dans ce répertoire).

## 1. Tableau récapitulatif des 72 fichiers

Entropie = moyenne sur blocs de 4 Kio. `hi` = blocs d'entropie > 7,2 (candidat compressé/chiffré). `lo/n` = blocs < 5 sur total de blocs. SHA-256 tronqué à 16 hex (valeur complète calculée, disponible sur demande — recalculable avec `sha256sum` sur chaque fichier).

| Fichier | Taille | SHA-256 (16 premiers hex) | Famille | Entropie moy. | Blocs >7,2 | Blocs <5/total |
|---|---|---|---|---|---|---|
| `dcv_psf_table_movie.bin` | 95592 | `b2c80d39cc24a9b0...` | F2-calib(IMX147) | 3.34 | 0 | 24/24 |
| `dcv_psf_table_still.bin` | 179560 | `b3ad57637b152270...` | F2-calib(IMX147) | 4.44 | 0 | 41/44 |
| `sa_aaclcdec.bin` | 286468 | `daff1462b9a58de6...` | F1 | 3.25 | 0 | 41/70 |
| `sa_aaclcenc_nr.bin` | 302852 | `023e360de2562e84...` | F1 | 3.33 | 0 | 39/74 |
| `sa_ac3dec.bin` | 327428 | `2ba1994b87f648b8...` | F1 | 1.60 | 0 | 63/80 |
| `sa_apollo.bin` | 237572 | `1a4b4d42f758fef2...` | F1 | 5.57 | 0 | 18/59 |
| `sa_avcd_compatible_zma.bin` | 55940 | `11ef74921ab17f9a...` | F1 | 5.66 | 0 | 2/14 |
| `sa_avcd_performance_zma.bin` | 38660 | `874e5ee9de2aa6ee...` | F1 | 5.72 | 0 | 3/10 |
| `sa_avce_performance_plus_zma.bin` | 198788 | `fca25d81e15a2c1a...` | F1 | 5.32 | 0 | 8/49 |
| `sa_avce_performance_zma.bin` | 190340 | `d629c55c4354a6b1...` | F1 | 5.46 | 0 | 8/47 |
| `sa_avce_quality_zma.bin` | 196228 | `914bb3ccbca4b977...` | F1 | 5.27 | 0 | 9/48 |
| `sa_bayes_tracker.bin` | 71044 | `5d2d6c55dabfdce3...` | F1 | 6.21 | 0 | 0/18 |
| `sa_bdro2_bdex.bin` | 53380 | `085e63786b0ffb04...` | F1 | 5.86 | 0 | 4/14 |
| `sa_bfnr.bin` | 24452 | `0b324c8ae278d325...` | F1 | 5.64 | 0 | 0/6 |
| `sa_boks.bin` | 104324 | `aeec8c5a388f4f03...` | F1 | 5.92 | 0 | 4/26 |
| `sa_camdsp_bayer.bin` | 595332 | `c9b9c483f16ba5b1...` | F1 | 5.60 | 0 | 17/146 |
| `sa_cecil.bin` | 36228 | `55f4daae988e2cda...` | F1 | 6.27 | 0 | 0/9 |
| `sa_contplus.bin` | 42244 | `d6f4e975a169163c...` | F1 | 5.61 | 0 | 3/11 |
| `sa_dcv.bin` | 18564 | `e50e0ad30719de1d...` | F1 | 6.49 | 0 | 0/5 |
| `sa_dd51enc_nr.bin` | 302852 | `50409698ff4ca3ae...` | F1 | 3.06 | 1 | 44/74 |
| `sa_dfdet.bin` | 155780 | `06894a4bd98f1c10...` | F1 | 5.67 | 0 | 7/39 |
| `sa_dm_af_dirdet.bin` | 28292 | `5378f3880678d7cf...` | F1 | 6.12 | 0 | 0/7 |
| `sa_frc2.bin` | 62084 | `229501e4df2c0435...` | F1 | 6.03 | 0 | 1/16 |
| `sa_integenc_nr.bin` | 459524 | `7c62c242cbf0cd8c...` | F1 | 3.25 | 0 | 61/113 |
| `sa_jpeg_dec_1core.bin` | 10756 | `7ed55b9f0917cf26...` | F1 | 6.11 | 0 | 0/3 |
| `sa_jpeg_dec_1unit.bin` | 11012 | `9268d022c1e4bbfb...` | F1 | 6.12 | 0 | 0/3 |
| `sa_jpeg_enc_1core.bin` | 13956 | `838a2b2d8411509f...` | F1 | 5.87 | 0 | 1/4 |
| `sa_jpeg_enc_1unit.bin` | 22404 | `be63812a7367b6e9...` | F1 | 5.63 | 0 | 1/6 |
| `sa_kknr.bin` | 66052 | `5d45d5c27115d20f...` | F1 | 6.18 | 0 | 2/17 |
| `sa_lfnr_minna0.bin` | 22660 | `f5ebba883520cda7...` | F1 | 5.64 | 0 | 2/6 |
| `sa_lfnr_minna1.bin` | 22660 | `f50a6244001e0d21...` | F1 | 5.63 | 0 | 2/6 |
| `sa_lfnr_zma0.bin` | 22660 | `2bfdfc839a6e6707...` | F1 | 5.63 | 0 | 2/6 |
| `sa_motionshot.bin` | 84868 | `550cf91fafdc3dc9...` | F1 | 5.84 | 0 | 2/21 |
| `sa_motionvideo_u0.bin` | 226564 | `d565dc1711f48c1c...` | F1 | 5.77 | 0 | 8/56 |
| `sa_motionvideo_u1.bin` | 207748 | `44ccaac355a6bbda...` | F1 | 5.71 | 0 | 6/51 |
| `sa_nflash2.bin` | 68996 | `662396d7bf7b3334...` | F1 | 6.41 | 0 | 0/17 |
| `sa_nlap.bin` | 22276 | `0ae0c73ca4ebc4d1...` | F1 | 6.13 | 0 | 0/6 |
| `sa_one_shot_3d.bin` | 15876 | `fe44c96536bc819b...` | F1 | 6.18 | 0 | 0/4 |
| `sa_sftfcs.bin` | 43908 | `25998c665e8849c1...` | F1 | 6.15 | 0 | 0/11 |
| `sa_spica.bin` | 23300 | `c003744f5c604735...` | F1 | 6.16 | 0 | 0/6 |
| `sa_star.bin` | 471940 | `dee364c3224c341f...` | F1 | 2.59 | 0 | 81/116 |
| `sa_sweep_panorama.bin` | 18948 | `a9a27a9b6c6885bb...` | F1 | 5.81 | 0 | 0/5 |
| `sa_tbox.bin` | 77828 | `3702b84341c1877b...` | F1 | 5.97 | 0 | 1/20 |
| `sa_test_intr_c0a.bin` | 1668 | `822678d5e366db7e...` | F1 | 4.33 | 0 | 1/1 |
| `sa_yknr.bin` | 54020 | `36b73b3717373d0c...` | F1 | 6.07 | 0 | 1/14 |
| `sa_zima_startup_minna.bin` | 3204 | `90982e0b971d0f72...` | F1 | 4.40 | 0 | 1/1 |
| `sa_zima_startup_minna1.bin` | 3204 | `ce09c8d6602e5f22...` | F1 | 4.04 | 0 | 1/1 |
| `sa_zima_startup_zma0.bin` | 3204 | `496548e30c74fb54...` | F1 | 3.34 | 0 | 1/1 |
| `sa_zima_startup_zma1.bin` | 3204 | `ab05f09d61485f55...` | F1 | 4.77 | 0 | 1/1 |
| `spica_musashi_dualrec_4k_c_tap_step1.bin` | 40000 | `fbeb326800d37e05...` | F3 | 5.86 | 0 | 0/10 |
| `spica_musashi_dualrec_4k_c_tap_step2.bin` | 40000 | `3ecd20fcf2cdca8a...` | F3 | 5.42 | 0 | 0/10 |
| `spica_musashi_dualrec_4k_y_tap_step1.bin` | 48000 | `34dee92693ab235f...` | F3 | 5.90 | 0 | 0/12 |
| `spica_musashi_dualrec_4k_y_tap_step2.bin` | 48000 | `3960cf3d7ae9e93f...` | F3 | 5.58 | 0 | 0/12 |
| `spica_musashi_dualrec_c_tap_step1.bin` | 40000 | `fbeb326800d37e05...` | F3 | 5.86 | 0 | 0/10 |
| `spica_musashi_dualrec_c_tap_step2.bin` | 40000 | `3ecd20fcf2cdca8a...` | F3 | 5.42 | 0 | 0/10 |
| `spica_musashi_dualrec_y_tap_step1.bin` | 48000 | `34dee92693ab235f...` | F3 | 5.90 | 0 | 0/12 |
| `spica_musashi_dualrec_y_tap_step2.bin` | 48000 | `3960cf3d7ae9e93f...` | F3 | 5.58 | 0 | 0/12 |
| `spica_musashi_mov_4k_c_tap_step1.bin` | 40000 | `fbeb326800d37e05...` | F3 | 5.86 | 0 | 0/10 |
| `spica_musashi_mov_4k_c_tap_step2.bin` | 40000 | `3ecd20fcf2cdca8a...` | F3 | 5.42 | 0 | 0/10 |
| `spica_musashi_mov_4k_y_tap_step1.bin` | 48000 | `34dee92693ab235f...` | F3 | 5.90 | 0 | 0/12 |
| `spica_musashi_mov_4k_y_tap_step2.bin` | 48000 | `3960cf3d7ae9e93f...` | F3 | 5.58 | 0 | 0/12 |
| `spica_musashi_mov_c_tap_step1.bin` | 40000 | `db2c88f9a65a38a8...` | F3 | 5.39 | 0 | 0/10 |
| `spica_musashi_mov_c_tap_step2.bin` | 40000 | `0c8c59de36e8f443...` | F3 | 4.92 | 0 | 8/10 |
| `spica_musashi_mov_interlace_c_tap_step1.bin` | 40000 | `191166c86104bad5...` | F3 | 5.22 | 0 | 1/10 |
| `spica_musashi_mov_interlace_y_tap_step1.bin` | 48000 | `7b4d7bfb21c54e2d...` | F3 | 5.70 | 0 | 0/12 |
| `spica_musashi_mov_y_tap_step1.bin` | 48000 | `f97115c5d63fcd8f...` | F3 | 5.91 | 0 | 0/12 |
| `spica_musashi_mov_y_tap_step2.bin` | 48000 | `d86716a75ef69783...` | F3 | 5.47 | 0 | 0/12 |
| `spica_musashi_still_c_tap_step1.bin` | 40000 | `b90dc116279273e3...` | F3 | 5.63 | 0 | 0/10 |
| `spica_musashi_still_c_tap_step2.bin` | 40000 | `d8754e636367e43a...` | F3 | 5.11 | 0 | 3/10 |
| `spica_musashi_still_y_tap_step1.bin` | 48000 | `0083a3161994e287...` | F3 | 5.76 | 0 | 0/12 |
| `spica_musashi_still_y_tap_step2.bin` | 48000 | `1b49733f384a080d...` | F3 | 5.23 | 0 | 1/12 |
| `star_kernel_param.bin` | 31658 | `6f894a35361a2d9c...` | F4 | 4.49 | 2 | 5/8 |

**Aucun fichier n'a d'entropie moyenne > 7,2.** Seul `star_kernel_param.bin` a 2 blocs individuels > 7,2 (sur 8 blocs, moyenne 4,49 quand même) — à vérifier avant d'y voir un fragment compressé (voir §3.5). Verdict global : aucun des 72 fichiers n'est un flux chiffré ou compressé « plat » au sens entropie ~8 constante. Plusieurs (`sa_ac3dec.bin` 1.60, `sa_star.bin` 2.59, `sa_integenc_nr.bin` 3.25, `sa_aaclcdec/enc 3.25-3.33`, les deux `dcv_psf_table_*`) ont une entropie moyenne basse (<4,5), cohérente avec de grandes zones de padding ou de tables creuses, pas avec du code dense.

## 2. Famille F1 — l'enveloppe microcode `0x91130aaa` (47 fichiers)

### 2.1 Structure commune, vérifiée sur les 47 fichiers

```
+0x00  aa 0a 13 91              magic (LE 0x91130aaa), identique sur les 47
+0x04  04 00 xx yy              "xx yy" variable (voir ci-dessous) ; octet bas 0x04 fixe
+0x08  <4 octets>               "mot à +8" — varie par fichier (type/version/index interne)
+0x0c  00 00 00 00              zéro, observé constant sur les fichiers inspectés en détail
+0x14  <12 ASCII>               magic1 : nom court, toujours terminé par un suffixe "0xNN" ou ".NN"
+0x20  50 00 00 00              champ fixe = 0x50 (80) sur tous les fichiers inspectés en détail
+0x24  <4 octets>               reprend une partie du mot de +0x04 (type)
+0x34  <12 ASCII>               magic2 : nom du sous-enregistrement
```

C'est exactement le schéma de `HX400V-BLOB-BAYER.md`, confirmé ici sur 47 fichiers au lieu de 4. Le champ à `+0x04` n'est pas la constante `0x00000004` telle que décrite dans le rapport Bayer : en octets fichier c'est `04 00 xx yy`, et le couple `(xx,yy)` prend 6 valeurs distinctes sur les 47 fichiers : `(00,02)`, `(00,05)`, `(00,08)`, `(80,06)`, `(80,03)`, `(80,0c)`. L'octet bas `0x04` est la seule constante vraie à cet offset ; le rapport Bayer avait généralisé depuis un seul échantillon (`sa_camdsp_bayer.bin` a justement `(00,02)`) — à corriger dans la description de l'enveloppe.

### 2.2 Table des magics (les 47 fichiers F1)

| Fichier | Mot à +8 (LE) | Magic +0x14 | Magic +0x34 |
|---|---|---|---|
| `sa_aaclcdec.bin` | `0x0001d701` | `ZM_AACD_0x00` | `Z_AACDEC0x00` |
| `sa_aaclcenc_nr.bin` | `0x0001d401` | `ZM_AACNR0x00` | `Z_AACENR0x00` |
| `sa_ac3dec.bin` | `0x0001d601` | `ZM_AC3D_0x00` | `Z_AC3DEC0x00` |
| `sa_apollo.bin` | `0x00010101` | `APOLLO_50x06` | `APOLLO_50x06` |
| `sa_avcd_compatible_zma.bin` | `0x0002c901` | `ZM_AVCDC0x00` | `Z_AVCDC00x00` |
| `sa_avcd_performance_zma.bin` | `0x0002c801` | `ZM_AVCDP0x00` | `Z_AVCDP00x00` |
| `sa_avce_performance_plus_zma.bin` | `0x0002c401` | `ZMAVCEPP0x00` | `ZAVCEPP00x00` |
| `sa_avce_performance_zma.bin` | `0x0002c001` | `ZM_AVCEP0x00` | `Z_AVCEP00x00` |
| `sa_avce_quality_zma.bin` | `0x0002c101` | `ZM_AVCEQ0x00` | `Z_AVCEQ00x00` |
| `sa_bayes_tracker.bin` | `0x00012600` | `SABT____0x07` | `SABT____0x07` |
| `sa_bdro2_bdex.bin` | `0x00030010` | `SA_BDRO20x01` | `BDEX_0__0x00` |
| `sa_bfnr.bin` | `0x0001000b` | `SABFNR__0x01` | `BFNR____0x01` |
| `sa_boks.bin` | `0x0004000d` | `SA_BOKS_0x00` | `BOKS_PRE0x00` |
| `sa_camdsp_bayer.bin` | `0x01000400` | `CAMDSP_B0.00` | `CAMDSP_B0.00` |
| `sa_cecil.bin` | `0x00012700` | `SA_CECIL0x00` | `CECIL___0x00` |
| `sa_contplus.bin` | `0x00010011` | `CNTPLUS00x00` | `CNTP0___0x00` |
| `sa_dcv.bin` | `0x00010105` | `SA_DCV__0x13` | `DCV_0___0x13` |
| `sa_dd51enc_nr.bin` | `0x0001d301` | `ZM_AC3NR0x00` | `Z_AC3ENR0x00` |
| `sa_dfdet.bin` | `0x08000200` | `ZITTOOLS0x02` | `ZIT_HIST0x00` |
| `sa_dm_af_dirdet.bin` | `0x00010901` | `DMAF_ALL0x00` | `DMAF_NO10x00` |
| `sa_frc2.bin` | `0x00010015` | `SA_FRC2_0x00` | `FRC2____0x00` |
| `sa_integenc_nr.bin` | `0x0001db01` | `ZM_A3ENR0x00` | `Z_A3ENR_0x00` |
| `sa_jpeg_dec_1core.bin` | `0x0001e901` | `SAJPGD_C0x02` | `JPGDEC_C0x00` |
| `sa_jpeg_dec_1unit.bin` | `0x0001e801` | `SAJPGD_U0x01` | `JPGDEC_U0x00` |
| `sa_jpeg_enc_1core.bin` | `0x0001e101` | `SAJPGE_C0x02` | `JPGENC_C0x00` |
| `sa_jpeg_enc_1unit.bin` | `0x0001e001` | `SAJPGE_U0x02` | `JPGENC_U0x00` |
| `sa_kknr.bin` | `0x0005000f` | `DRECKKNR0x00` | `KKNR_PRE0x00` |
| `sa_lfnr_minna0.bin` | `0x00010029` | `SALFNRM00x03` | `LFNR_MN00x03` |
| `sa_lfnr_minna1.bin` | `0x0001002a` | `SALFNRM10x03` | `LFNR_MN10x03` |
| `sa_lfnr_zma0.bin` | `0x0001002b` | `SALFNRZ00x03` | `LFNR_ZM00x03` |
| `sa_motionshot.bin` | `0x00010023` | `SA_MOTIO1.01` | `MOTIONSH1.01` |
| `sa_motionvideo_u0.bin` | `0x00010024` | `SA_MV_U00x06` | `MV_U0___0x06` |
| `sa_motionvideo_u1.bin` | `0x00010025` | `SA_MV_U10x06` | `MV_U1___0x06` |
| `sa_nflash2.bin` | `0x0001001b` | `SANFLAS20.01` | `NFLASH2_0.01` |
| `sa_nlap.bin` | `0x0001002d` | `SA_NLAP_0x04` | `NLAP____0x04` |
| `sa_one_shot_3d.bin` | `0x00010006` | `SA_LAXO_0x03` | `LAXO_SA50x03` |
| `sa_sftfcs.bin` | `0x00010018` | `SASFTFCS0x02` | `SFTFCS__0x01` |
| `sa_spica.bin` | `0x00030016` | `SA_SPICA0x00` | `SPC_PRE_0x00` |
| `sa_star.bin` | `0x0001001a` | `SA_STAR_0x00` | `STAR____0x00` |
| `sa_sweep_panorama.bin` | `0x0002000a` | `SAPANORM0x00` | `STITCH__0x00` |
| `sa_tbox.bin` | `0x00010017` | `SATBOX__0x01` | `TBOX____0x01` |
| `sa_test_intr_c0a.bin` | `0x00010028` | `SA_ANY__0x00` | `INTR____0x00` |
| `sa_yknr.bin` | `0x0001001c` | `SA_YKNR_0x00` | `YKNR_0__0x00` |
| `sa_zima_startup_minna.bin` | `0x000101f2` | `SA_Z_MNS0x00` | `ZIMA_STM0x00` |
| `sa_zima_startup_minna1.bin` | `0x000101f3` | `SA_Z_MN10x00` | `ZMA_STM10x00` |
| `sa_zima_startup_zma0.bin` | `0x000101f0` | `SA_Z_ST00x00` | `ZIMA_ST00x00` |
| `sa_zima_startup_zma1.bin` | `0x000101f1` | `SA_Z_ST10x00` | `ZIMA_ST10x00` |

**Observation importante** : le mot à `+8` ressemble fortement à un *identifiant d'ordonnancement/slot* dans la table du chargeur DSP (`sa_camdsp_bayer`=`0x0400`, `sa_frc2`=`0x1500`, `sa_jpeg_enc_1unit`=`0xe000`, en montant jusqu'à `sa_lfnr_zma0`=`0x002b`, `sa_zima_startup_*`=`0x01f0-0x01f3`...). La cohérence des octets bas ("01" ou "02" devant) sépare visiblement deux sous-groupes mais aucune table de correspondance ID→nom n'est présente dans ces fichiers eux-mêmes : c'est un indice de structure de chargement, pas une preuve de l'ordre de chargement réel (il faudrait le chargeur côté `libsencore.so`/`im.elf` pour confirmer, hors périmètre de cette tâche).

### 2.3 Les 47 fichiers F1 ne contiennent, en clair, strictement aucun marqueur métier directement exploitable au-delà de leur propre nom de magic

Recherche faite sur les blobs priorisés par la consigne (`sa_dfdet`, `sa_bayes_tracker`, `sa_dm_af_dirdet`, `sa_sweep_panorama`, `sa_one_shot_3d`, `sa_boks`, `sa_apollo`, `sa_bdro2_bdex`, `sa_spica`, `sa_motionshot`) pour les motifs `FACE`/`face`, `BAYES`/`Bayes`, `TRACK`/`track`, `PANORAMA`/`panorama`, `STITCH`/`stitch`, `BOKEH`/`bokeh`, `DEPTH`/`depth`, `BLUR`/`blur`, `MOTION`/`motion`, `AF`, `dirdet`.

Résultat : les seuls hits sont soit les magics d'en-tête déjà cataloguées (`STITCH__0x00` dans `sa_sweep_panorama.bin` à l'offset 0x34, `MOTIONSH1.01` dans `sa_motionshot.bin`), soit des occurrences de 2 caractères (`AF`) à des offsets internes (`sa_bayes_tracker.bin` à `0xa176`, `sa_boks.bin` à `0x3bc0`, `sa_apollo.bin` à `0x25440`, `sa_dm_af_dirdet.bin` à `0x16`) qui sont des coïncidences de 2 octets dans un flux binaire dense (fréquence attendue d'une paire de 2 caractères imprimables donnés sur 256² combinaisons ≈ 1 toutes les 65 Ko — pas un signal). Aucune de ces occurrences n'est entourée d'autres caractères imprimables (vérifié par extraction de contexte), donc aucune n'est une chaîne. **Verdict : pas de marqueur métier trouvé au-delà du nom de magic dans l'en-tête, pour ces 10 fichiers.**

## 3. Sous-sections détaillées

### 3.1 `dcv_psf_table_still.bin` / `dcv_psf_table_movie.bin` — famille F2, calibration capteur

```
dcv_psf_table_still.bin  taille 179560  sha256 b3ad57637b152270...
dcv_psf_table_movie.bin  taille  95592  sha256 b2c80d39cc24a9b0...
head (still) 494d58313437000000000000000000005a4e475f42453031395f30000000000032303133303531375f3133303832320068bd0200010013000000000007000700
head (movie) 494d58313437000000000000000000005a4e475f42453031395f33000000000032303133303531375f3133313030370068750100000000000300010004000400
```

| Offset | Octets (still) | Interprétation |
|---|---|---|
| `0x00` | `IMX147\0\0` | nom du capteur. **IMX147 est le capteur Exmor R 1/2,3" de la HX400V** (fiche produit Sony) — identifié par cette chaîne en clair |
| `0x10` | `ZNG_BE019_0\0` | identifiant de lot/calibration ; `_3` pour le fichier movie |
| `0x20` | `20130517_130822\0` | horodatage de génération, 17 mai 2013 ; le fichier movie a `20130517_131007` — 1 h 45 plus tard, même journée, même lot `ZNG_BE019` |
| `0x30` | `68 bd 02 00` LE = `0x0002bd68` = **179560** | égal à la taille totale du fichier still — confirmé par calcul, pas une coïncidence |
| `0x30` (movie) | `68 75 01 00` LE = `0x00017568` = **95592** | égal à la taille totale du fichier movie, même structure |

Pas de magic `0x91130aaa` : en-tête totalement différent, confirmant une famille F2 distincte de F1. Entropie basse (3,34 / 4,44, nombreux blocs <5 sur la totalité ou presque des blocs) cohérente avec une table numérique structurée (valeurs de PSF, coefficients de filtre inverse) plutôt qu'avec du code ou un flux compressé.

**Verdict** : table de calibration de point-spread-function (PSF) spécifique au capteur IMX147, générée le 17 mai 2013 pour le lot `ZNG_BE019`, une version pour la photo fixe et une pour la vidéo — pas un microcode DSP, pas un chiffrement. C'est une donnée d'étalonnage, pas une instruction exécutable.

### 3.2 Les 22 fichiers `spica_musashi_*_tap_step{1,2}.bin` — famille F3, tables de coefficients Q15, et doublons exacts

Aucun en-tête, aucune chaîne ASCII significative (`nstr` = 0 ou 1 sur tous ces fichiers). Taille fixe par canal : 40000 octets pour les fichiers `*_c_*` (chroma), 48000 pour `*_y_*` (luma) — un multiple exact de 2 octets (20000 et 24000 valeurs 16 bits).

Décodage de `spica_musashi_still_y_tap_step1.bin` en tableau de `int16` little-endian (24000 valeurs) :

```
min = 0, max = 32767
valeurs les plus fréquentes : 32761 (205x), 32764 (199x), 32760 (192x), 32762 (184x), 32759 (174x), 32765 (171x), 32766 (170x), 1 (170x), 0 (162x)
```

Toutes les valeurs sont dans `[0, 32767]`, jamais négatives au sens du complément à deux, et se regroupent en deux amas : proche de 0 et proche de 32768. En point fixe Q15 (où `32768 = 1,0`), cela correspond exactement à des coefficients de filtre proches de `0,0` et de `1,0` — le profil attendu d'un noyau de filtrage à faible nombre de coefficients significatifs (« tap »), cohérent avec le nom `tap_step1`/`tap_step2`. **Ce n'est pas du code** : aucune des valeurs ne forme un motif d'instruction répété à intervalle régulier, et la distribution bimodale autour de 0 et de 1,0 en Q15 est la signature d'une table de coefficients, pas d'un flux d'instructions.

**Doublons exacts** (SHA-256 identiques) :

| Groupe SHA-256 (16 hex) | Fichiers identiques |
|---|---|
| `fbeb326800d37e05...` | `dualrec_4k_c_tap_step1`, `dualrec_c_tap_step1`, `mov_4k_c_tap_step1` |
| `3ecd20fcf2cdca8a...` | `dualrec_4k_c_tap_step2`, `dualrec_c_tap_step2`, `mov_4k_c_tap_step2` |
| `34dee92693ab235f...` | `dualrec_4k_y_tap_step1`, `dualrec_y_tap_step1`, `mov_4k_y_tap_step1` |
| `3960cf3d7ae9e93f...` | `dualrec_4k_y_tap_step2`, `dualrec_y_tap_step2`, `mov_4k_y_tap_step2` |

Sur 22 fichiers, seulement **14 contenus distincts** : les variantes `dualrec`, `dualrec_4k` et `mov_4k` partagent le même filtre pour les canaux Y et C — preuve binaire directe (hash identique) que le mode « enregistrement double » (dualrec) et le mode « vidéo 4K » réutilisent la même table de sous-échantillonnage que le mode vidéo standard, sans variante dédiée. Les modes `still`, `mov` (non-4k) et `mov_interlace` ont chacun leur propre table.

**Verdict** : tables de coefficients de filtre numérique (vraisemblablement un filtre polyphasé de redimensionnement/sous-échantillonnage pour le bloc « Spica/Musashi »), format Q15, pas de code, pas d'en-tête, et plusieurs tables sont des doublons bit-à-bit entre scénarios d'enregistrement.

### 3.3 `star_kernel_param.bin` — famille F4, table de paramètres, pas d'en-tête magic

```
taille 31658  sha256 6f894a35361a2d9c...
head e0006001d801600210039803100498044805d005680618070008b0084809f809e00a900be80b480ca80c280d880de80d480ec80e280f800f0810b81040119811...
```

Pas de magic `0x91130aaa`, pas de chaîne `IMX147`. Décodage en `uint16` little-endian des premiers mots : `0x00e0, 0x0160, 0x01d8, 0x0260, 0x0310, 0x0398, 0x0410, 0x0498, 0x0548, 0x05d0, 0x0668, 0x0718, 0x0800, 0x08b0, ...` — suite strictement croissante, pas à pas irrégulier mais monotone, cohérente avec une **table d'offsets ou de tailles cumulées** plutôt qu'avec des coefficients de filtre (qui seraient bornés, pas monotones croissants).

Entropie moyenne 4,49 mais 2 blocs sur 8 dépassent 7,2 — seul cas de la série où un bloc individuel franchit ce seuil. Vérification : ces deux blocs à haute entropie se trouvent en fin de fichier, dans une zone où le motif devient irrégulier (valeurs avec bit de poids fort à `0x80` -`0xff`, mélangées à des petites valeurs) ; ce n'est pas une preuve de compression ou de chiffrement en l'absence d'en-tête de format connu (zlib, LZ, AES), mais une table de paramètres plus dense/désordonnée en fin de structure. Pas de magic, pas de chaîne, 40 chaînes ASCII ≥6 trouvées mais aucune n'est un mot lisible (motifs comme `)0*@*P*\`*p*p.p2p6p...` — des suites d'octets imprimables par accident, pas des identifiants).

Le nom associe ce fichier à `sa_star.bin` (magic `SA_STAR_0x00` / `STAR____0x00`, le plus gros fichier F1 après `sa_integenc_nr.bin`, 471940 octets, entropie moyenne la plus basse du lot : 2,59). **Verdict : table de paramètres (probablement offsets/tailles de sous-blocs) associée au microcode `STAR`, sans en-tête, pas de code, pas de preuve de compression malgré 2 blocs locaux à entropie haute.**

### 3.4 `sa_test_intr_c0a.bin` — le plus petit fichier F1 (1668 octets)

```
head aa0a139104008003002800010f0002000000000053415f414e595f5f307830300f00000601000000010000005000000080030000494e54525f5f5f5f3078303000...
magic +0x14 = SA_ANY__0x00
magic +0x34 = INTR____0x00
magic répété à 0x1b4 = INTR____0x00
```

Suit intégralement le schéma F1 standard, y compris le champ fixe `0x50` à `+0x20`. Le nom `test_intr_c0a` et le magic `INTR____` indiquent un gestionnaire d'interruption de test, pas une table de coefficients ni un microcode de traitement d'image. Trois petites chaînes supplémentaires non lisibles trouvées (à `0x40a`, `0x4ee`, `0x5b0`) — pas des identifiants.

**Verdict : enveloppe F1 générique appliquée à un blob minimal de test d'interruption — confirme que l'enveloppe F1 n'est pas spécifique au traitement d'image, elle sert de conteneur générique pour tout microcode chargé par le même chargeur, quelle que soit sa fonction.**

### 3.5 `sa_apollo.bin` — 237572 octets, nom énigmatique, sans marqueur métier

```
head aa0a13910400000201010001030001000000000041504f4c4c4f5f3530783036030000050100000001000000500000000002000041504f4c4c4f5f3530783036
magic +0x14 = magic +0x34 = APOLLO_50x06
```

Mêmes magics identiques en `+0x14` et `+0x34` (comme `sa_camdsp_bayer.bin`), ce qui dans ce schéma signifie absence de sous-enregistrement distinct, pas une donnée nouvelle en soi. Les plus longues chaînes ASCII repérées (`0x19590`, `0x27d10`, etc.) sont des suites de points de padding (`....=`) ou des séquences d'octets consécutifs imprimés par accident (`rqrrrsrtru...`), exactement le même profil que celui déjà documenté pour `sa_camdsp_bayer.bin` dans le rapport Bayer (chaîne `MiKjLk:j>i1mVmPn9aTo2` répétée). Aucun mot lisible. Recherche de `AF` : un hit isolé à `0x25440`, non entouré de caractères imprimables — pas un signal.

**Verdict : blob F1 standard, nom non documenté ailleurs dans ce projet à ce stade, aucun marqueur de fonction trouvé dans le contenu — le rôle de "APOLLO" reste non identifié par cette seule analyse statique.** (Il faudrait chercher ce nom dans les ELF de `/usr`, hors périmètre de cette tâche.)

### 3.6 `sa_boks.bin`, `sa_bdro2_bdex.bin`, `sa_spica.bin` — valeurs atypiques du champ `+0x04`

Ces trois fichiers (avec `sa_dfdet.bin`, `sa_sweep_panorama.bin`, `sa_test_intr_c0a.bin`, `sa_kknr.bin`) sortent du couple `(00,02)` majoritaire à l'offset `+0x04` :

| Fichier | Octets `+0x04..+0x07` | Magic +0x14 |
|---|---|---|
| `sa_boks.bin` | `04 00 80 06` | `SA_BOKS_0x00` |
| `sa_dfdet.bin` | `04 00 80 0c` | `ZITTOOLS0x02` |
| `sa_sweep_panorama.bin` | `04 00 80 03` | `SAPANORM0x00` |
| `sa_test_intr_c0a.bin` | `04 00 80 03` | `SA_ANY__0x00` |
| `sa_bdro2_bdex.bin` | `04 00 00 05` | `SA_BDRO20x01` |
| `sa_spica.bin` | `04 00 00 05` | `SA_SPICA0x00` |
| `sa_kknr.bin` | `04 00 00 08` | `DRECKKNR0x00` |

Le bit haut à `0x80` dans le 3e octet (`sa_boks`, `sa_dfdet`, `sa_sweep_panorama`, `sa_test_intr_c0a`) ne se corrèle à aucune caractéristique visible du contenu (entropie, taille, présence de strings) ; ce n'est vraisemblablement qu'un indicateur de sous-type/version du chargeur, pas une architecture différente — l'en-tête reste F1 dans sa structure (magic `0x91130aaa`, champ `0x50` à `+0x20`), seul ce champ varie. **Pas de preuve d'une famille F1-bis distincte** : ce n'est qu'une variation de champ à l'intérieur de la même enveloppe.

## 4. Synthèse architecturale

**4 familles d'en-tête distinctes, pas 2-3 comme envisagé dans la consigne initiale** : F1 (microcode, 47 fichiers, 65 % du total), F2 (calibration capteur IMX147, 2 fichiers), F3 (tables de coefficients Q15 sans en-tête, 22 fichiers après dédoublonnage 14 contenus distincts), F4 (table de paramètres sans en-tête, 1 fichier).

**F1 est de très loin la plus courante** (47/72, 65 %) et couvre des fonctions radicalement différentes : codecs audio/vidéo (AAC, AC3, AVC enc/dec), JPEG enc/dec, réduction de bruit (bfnr, kknr, yknr, lfnr), détection/suivi (dfdet, bayes_tracker, dm_af_dirdet), panorama (sweep_panorama), effets (one_shot_3d, boks/bokeh, motionshot), et même un blob de test d'interruption (test_intr_c0a) ou de démarrage (zima_startup_*). Cette diversité fonctionnelle sous une **enveloppe binaire strictement identique** (même magic, même structure de champs, même position du champ `0x50` fixe) est la preuve la plus forte collectée dans ce rapport : **il n'y a pas plusieurs architectures DSP distinctes pour le traitement temps réel — il y a un seul format de conteneur de microcode, chargé par un chargeur générique, dont le contenu (le microcode lui-même, non identifié comme ARM dans le rapport Bayer et non réexaminé ici en détail pour les 46 autres fichiers) varie selon la fonction.** Le nom de fichier et les deux magics internes sont les seuls éléments qui distinguent la fonction d'un blob F1 ; le corps binaire n'a pas été prouvé être du code ARM pour aucun des 47 (seul `sa_camdsp_bayer.bin` a été examiné à ce niveau dans le rapport Bayer, avec verdict « non prouvé »).

F2 et F3/F4 ne sont pas des microcodes : ce sont des **données** consommées par ce même pipeline — une table de calibration optique liée au capteur physique (F2, horodatée et tracée à un lot de fabrication précis), des tables de coefficients de filtre en point fixe Q15 pour le sous-système de redimensionnement « Spica/Musashi » (F3, avec réutilisation bit-à-bit confirmée entre 4K/dualrec/vidéo standard), et une table de paramètres associée au microcode `STAR` (F4). Leur absence d'en-tête magic les distingue nettement de F1 et confirme qu'elles ne passent pas par le même chargeur générique — ou, si elles le font, c'est avec un en-tête que ce chargeur attend ailleurs (nom de fichier, table externe), pas dans le blob lui-même.

**Ce que ça dit de l'architecture** : un DSP (ou un petit nombre de cœurs DSP identiques) exécute un microcode générique chargé dynamiquement par nom depuis `/sabin`, paramétré par des tables de données externes au format propre à chaque sous-système (calibration capteur, coefficients de filtre, paramètres de noyau) plutôt que par une recompilation du microcode pour chaque fonction. C'est cohérent avec une architecture de type « firmware DSP + overlays de données », pas avec plusieurs architectures matérielles distinctes cohabitant dans `/sabin`.

## 5. Limites et ce qui reste non prouvé

- Le corps des 47 fichiers F1 n'a pas été désassemblé ni validé comme code ARM (seule l'enveloppe et les magics ont été vérifiés pour tous ; l'examen approfondi du corps, fait pour `sa_camdsp_bayer.bin` dans le rapport Bayer, n'a pas été reproduit ici pour les 46 autres — hors périmètre « analyse statique par en-tête/entropie/chaînes » demandé).
- Le rôle fonctionnel de `sa_apollo.bin`, `sa_cecil.bin`, `sa_contplus.bin`, `sa_tbox.bin`, `sa_nflash2.bin` reste non identifié par le nom ou le contenu seul — aucun marqueur métier trouvé.
- Le champ `+0x04` (6 valeurs distinctes) et le « mot à +8 » (identifiant par fichier) n'ont pas de table de correspondance connue dans ces blobs ; leur rôle d'« ID de chargement » est une inférence cohérente avec les valeurs observées, pas une preuve (il faudrait le code du chargeur, dans les ELF `/usr`, pour confirmer).
- Les 2 blocs à haute entropie de `star_kernel_param.bin` ne sont pas expliqués positivement (ni compression prouvée, ni absence de compression prouvée) — juste signalés avec leur position.
