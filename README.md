# Realistic 3D Character Generator

A Claude Skill that builds realistic, rigged, animated 3D people for story videos.

## Install

1. In Claude, open Customize, then Skills, and upload this package (the `.skill` file is an ordinary ZIP; rename it to `.zip` if your screen asks for one).
2. Code execution must be on, with network access to `github.com` and `registry.npmjs.org`. The base models are fetched from Microsoft's public repository the first time each one is used.

## Use

Just ask, for example:

- Generate a realistic 21-year-old male college student with 10 gestures.
- Generate a realistic 25-year-old female character with conversation animations.
- Generate a scary-looking character with custom facial expressions.
- Add five new gestures to my character. (attach its `character.json`)
- Put Aarav in a teal hoodie but keep his face.

Claude asks for anything you left out, shows a summary, waits for your go-ahead, then builds the character with an interactive preview.

## Keep this file: `character.json`

It is the character. Attach it in any later chat to rebuild, re-dress or extend the same person.

## Without Claude

```bash
pip install numpy scipy opencv-python-headless pillow
python3 scripts/character.py setup
python3 scripts/character.py build examples/male_student.json --out characters
```

## What is inside

| Folder | Content |
|---|---|
| `scripts/` | Command line (`character.py`), validator, still renderer, and the `rcg` package: models, skin and cloth painting, geometry, accessories, motion, recipes, builder |
| `templates/` | Starting configuration and the interactive viewer |
| `animations/` | Gesture library, facial expressions, bundled motion capture |
| `assets/` | Options, catalogue of faces and garments, licence |
| `references/` | Configuration, gestures, story use, troubleshooting |
| `examples/` | Ready configurations |

## Licence

This skill: MIT License, Copyright (c) 2026 RAJPNARIYA (`LICENSE`).

Base models and motion capture: Microsoft Rocketbox, MIT License, Copyright (c) 2020 Microsoft (`assets/LICENSE-Rocketbox-MIT.md`). Keep that notice with any character file you pass on.

## Install as a Claude skill

**Claude Code:**

```bash
git clone https://github.com/RAJPNARIYA/realistic-3d-character-generator.git ~/.claude/skills/realistic-3d-character-generator
```

**Claude app:** download this repository as a ZIP, and upload it as a skill in your settings.
