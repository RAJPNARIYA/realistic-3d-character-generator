---
name: realistic-3d-character-generator
description: Creates realistic, rigged, animated 3D human characters (GLB plus an interactive 3D viewer) from a guided configuration - name, gender, age, role, body, skin, hair, clothes, personality, gestures. Use whenever the user wants to generate, configure, modify, re-dress or reuse a realistic 3D character or digital human, add gestures or lip-synced lines to one, or make a consistent cast for story videos - even if they only say "make me a character".
---

# Realistic 3D Character Generator

Builds a photographic-quality adult human: scanned skin and clothing textures, an 81-joint skeleton, 63 face shapes (ARKit style plus 14 lip-sync visemes) and motion-captured gestures. Everything comes from one JSON configuration, so the same file always rebuilds the same person.

The scripts do the work. Do not model, texture or animate a person by hand, and never fall back to a figure made of primitive shapes: if a script fails, read its error, fix the configuration, or tell the user what is not possible.

`S` below is this skill's folder. Work in the current directory; characters go to `characters/<id>/`.

## 1. Set up (once per workspace, about 20 seconds)

```bash
pip install --break-system-packages -q numpy scipy opencv-python-headless pillow   # only if an import fails
python3 S/scripts/character.py setup
```

It needs `git`, Node 18+, and access to github.com and the npm registry. If GitHub is blocked, say so and stop: the base models cannot be fetched any other way.

## 2. Configure with the user

Never skip this unless the user already gave the details or says to use defaults. Take whatever the request already says ("21-year-old male college student with 10 gestures" settles age, gender, role and package) and ask only for the rest. Ask with `AskUserQuestion` if it is available, at most 4 questions a call, and always accept a custom answer:

- **Call 1, who:** gender; age (18-25, 26-35, 36-50, 50+); role; personality.
- **Call 2, looks:** hairstyle (list only those the catalogue has for that gender); skin tone; body type; clothing.
- **Call 3, use:** animation package; visual style; accessories; special look, if any.

Ask for the name in the same message if it is missing. Height, eye colour, face sliders and hair colour have sensible defaults: mention them in the summary instead of asking. Get the current options from the scripts, not from memory:

```bash
python3 S/scripts/character.py options    # skin tones, colours, body types, roles, looks, face sliders ...
python3 S/scripts/character.py catalog    # faces with their hairstyles and apparent ages, tops, bottoms, shoes
python3 S/scripts/character.py gestures   # every gesture with a one-line description, and the packages
```

Packages: **basic** 5, **standard** 10, **advanced** 20, **complete** all 36, **custom** any selection. When the user picks custom, show the gesture list with its descriptions.

## 3. Summarise and confirm

Write the configuration (start from `S/templates/character.json`; fields are documented in `S/references/configuration.md`), then:

```bash
python3 S/scripts/character.py summary my.json
```

Show the user that summary as a short table and ask for a go-ahead before building. If they already said to go ahead, build at once. Say plainly when something they asked for has no match (for example a sari or a child) and offer the closest option.

## 4. Build and check

```bash
python3 S/scripts/character.py build my.json --out characters     # 15-60 s; the first use of a base model downloads it
python3 S/scripts/preview.py characters/<id>                      # stills: front, side, back, face
python3 S/scripts/preview.py characters/<id> --mode gestures      # filmstrip of every gesture; or --mode expressions
```

`build` also runs `validate.py`, which fails on broken files, wrong height, joints beyond their natural range, feet through the floor, impossible speeds and loops that jump. Look at the stills yourself before showing them. Check the neck seam, hairline, sleeve ends and any gesture the validator warned about. If something looks wrong, see `S/references/troubleshooting.md`.

## 5. Deliver

The folder holds:

- `<id>.glb`: the character with all animations, for Blender, Unreal, Unity, three.js and similar tools
- `character.json`: the reusable configuration. Tell the user to keep it.
- `viewer/`: the interactive preview (rotate, zoom, camera views, gestures, expressions, play, pause, restart, speed, loop, skeleton, GLB export)
- `previews/`: stills

Publish the four files in `viewer/` (`index.html`, `viewer.js`, `manifest.json`, `character.glb`) as one artifact with the `downloads` capability when an artifact tool that takes files is available. Otherwise send the GLB, the JSON and the stills. Also send the GLB and `character.json` as files. The model is under the MIT licence of Microsoft Rocketbox: anyone who passes on the GLB must keep the notice in `S/assets/LICENSE-Rocketbox-MIT.md`. The viewer already shows it.

End with the character ID and how to reuse it.

## Changing an existing character

Work from its `character.json` (ask the user to attach it if it is not in the workspace). The ID and face stay the same, so scenes stay consistent.

```bash
python3 S/scripts/character.py add-gestures characters/<id> point think cross_arms nervous crying --out characters
python3 S/scripts/character.py modify characters/<id> --set '{"outfit":{"top":{"item":"hoodie","color":"teal"}}}' --out characters
python3 S/scripts/character.py dialogue characters/<id> line.json --out characters    # lip-synced line from word timings
```

`modify` keeps the ID even if the patch alters the face, hair or skin, and prints a note. Add `--new-id` when the user wants a second, different person.

## Several characters, and story videos

Build each from its own JSON with the same `visual_style`; they then share materials, scale (real metres) and animation names, and can stand in one scene. Read `S/references/story-use.md` before staging a scene or rendering a video, and `S/references/gestures.md` before adding a gesture that is not in the list: hundreds more motion-capture clips can be used by name.

## Limits to tell the user about when they matter

- Adults only, two body rigs (male, female). No children.
- Clothes come from the catalogue and can be recoloured. There are no saris, kurtas or armour, and cloth and hair do not simulate.
- Hair is part of the chosen face model, so a new hairstyle means a slightly different face.
- Realism is that of a high-quality real-time character, not a film scan.
- Do not use it to imitate a real, identifiable person.
