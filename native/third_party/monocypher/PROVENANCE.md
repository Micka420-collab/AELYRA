# Monocypher 4.0.2

| | |
|---|---|
| Identifiant | `monocypher` |
| Rôle | Chiffre la voix entre le jeu et le relais : ChaCha20-Poly1305 (RFC 8439). Appelé seulement par `native/voice/seal.cpp` |
| Source | https://github.com/LoupVaillant/Monocypher, version 4.0.2 publiée par son auteur, Loup Vaillant |
| Licence | BSD-2-Clause ou CC0-1.0, au choix ; texte complet dans `LICENCE.md`. AELYRA retient la CC0, et garde le crédit |
| Prix | 0 € |
| État | Compilé et essayé hors d'Unreal. Pas encore compilé dans le plugin |
| Modifié | Non : ces fichiers sont ceux de l'archive, à l'octet près |
| Essais | `native/voice/voice_test.cpp` : le vecteur de la RFC 8439, les mêmes octets que le relais en Rust, chaque bit faussé refusé |

Empreintes SHA-256, vérifiées par `tests/voice/test_native.py` :

```
afe2b098c8569577a84488e0b98d276d1fba6506adea68bb9241a52111734c59  monocypher.c
f78bb31255cfb7beba66afd2137f5194c8a025cf40488b6cc1e295234d43f374  monocypher.h
5f8360e4c06ddcc584bdb4b210c6af824c4bb301e6a9a521869b6d90795ca4b3  LICENCE.md
```

Comparées le 30 décembre 2026 avec une seconde copie, celle du paquet `monocypher-sys` 4.0.2 de crates.io : seul le numéro de
version, écrit en commentaire sur la première ligne, diffère.

Mettre à jour : remplacer les trois fichiers, recalculer les empreintes, relancer les essais. Ne jamais corriger ces fichiers ici.
