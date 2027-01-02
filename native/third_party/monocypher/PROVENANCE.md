# Monocypher 4.0.3

| | |
|---|---|
| Identifiant | `monocypher` |
| Rôle | Chiffre la voix entre le jeu et le relais : ChaCha20-Poly1305 (RFC 8439). Appelé seulement par `native/voice/seal.cpp` |
| Source | https://github.com/LoupVaillant/Monocypher, version 4.0.3 du 15 juin 2026, publiée par son auteur, Loup Vaillant |
| Licence | BSD-2-Clause ou CC0-1.0, au choix ; texte complet dans `LICENCE.md`. AELYRA retient la CC0, et garde le crédit |
| Prix | 0 € |
| État | Compilé et essayé hors d'Unreal. Pas encore compilé dans le plugin |
| Modifié | Non : ces fichiers sont ceux de l'archive, à l'octet près |
| Essais | `native/voice/voice_test.cpp` : le vecteur de la RFC 8439, les mêmes octets que le relais en Rust, chaque bit faussé refusé |

Empreintes SHA-256, vérifiées par `tests/voice/test_native.py` :

```
57eb914fc88136119bd41655cccb8c250048bf54d470540625186f8ab16f64be  monocypher.c
c494da712122da7ff679fdcf318a5317e84972b6c950fe9d896212947797facd  monocypher.h
5f8360e4c06ddcc584bdb4b210c6af824c4bb301e6a9a521869b6d90795ca4b3  LICENCE.md
```

Comparées le 30 décembre 2026 avec une seconde copie, celle du paquet `pymonocypher` 4.0.3.7 de PyPI : identiques à l'octet près.

Failles connues, cherchées le même jour :

- la 4.0.3 corrige une fuite par le temps de calcul dans les signatures EdDSA. AELYRA n'en utilise pas ici, et part quand même de
  la version corrigée ;
- CVE-2026-53720 et CVE-2026-141548 touchent `pymonocypher`, un emballage pour Python, dans sa fonction Argon2. Nous n'utilisons
  ni l'un ni l'autre.

Mettre à jour : remplacer les trois fichiers, recalculer les empreintes, relancer les essais. Ne jamais corriger ces fichiers ici.
