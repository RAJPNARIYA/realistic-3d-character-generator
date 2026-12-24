# Gestures and animation

`animations/gestures.json` is the library; `animations/expressions.json` holds the named faces. All clips are 30 fps, in place, in real metres.

## Add a gesture to one character

Put it under `custom_gestures` in the character's JSON. No code is needed for anything that exists as motion capture:

```json
"custom_gestures": {
  "clap":  {"label": "Clapping", "category": "Body", "about": "Claps happily", "kind": "mocap", "source": "m_claphands_01", "start": 1, "end": 7, "loop": true, "face": "happy"},
  "phone": {"label": "On the phone", "category": "Conversation", "about": "Talks on the phone", "kind": "mocap", "source": "m_cell_phone_talk_01", "start": 2, "end": 12, "loop": true, "face": "neutral", "speech": 1.0}
}
```

- `source`: a clip from `character.py clips` (bundled) or any other Microsoft Rocketbox clip by file name, fetched on demand. Prefix `m_` or `f_`; `{g}` picks by gender. Useful extra names: `m_claphands_01`, `m_cheer_01`, `m_dancing_cool`, `m_cell_phone_talk_01`, `m_cell_phone_listen_01`, `m_cell_phone_textmessage`, `m_idle_yawn_01`, `m_idle_cough_01`, `m_idle_scratch_head_01`, `m_idle_touch_hair_01`, `m_knock_door`, `m_listen_door`, `m_try_door_inwards`, `m_take_picture`, `m_drink_drinking`, `m_walk_slow_01`, `m_walk_fast_01`, `m_run_fast_01`, `m_crouch_idle`, `m_gestic_talk_sad_01`.
- `start`, `end`: seconds of the clip to keep. `loop: true` cross-fades the ends; without it the slice eases from and back to standing.
- `face`: an expression name. `face_in: [in, out]` limits it to part of the clip.
- `speech`: mouth movement for shots without a recorded line; the number is the pace.
- `fingers`: `{"R": "point"}`, also `fist` or `open`.
- `posture`: `{"slump": degrees, "head": degrees}` added on top.
- `cycle` + `repeat`: walk-type clips, travel removed; the ground speed goes to the manifest.

To make a gesture permanent for every character, add it to `gestures.json` instead.

## Motion that has no clip

Add a function to `scripts/rcg/recipes.py` and use `"kind": "authored", "recipe": "name"`. A recipe takes a `Rig` and returns a clip. Start from `stance()`, shape timing with `curve()`, move hands with `arm()`, keep feet still with `plant_feet()`, then set the face. Run `validate.py -v` and look at the filmstrip: hands through the body are the usual fault.

## Lip sync

`character.py dialogue <folder> line.json`, where line.json is:

```json
{"id": "L01", "base": "talk", "expression": "nervous", "intensity": 0.8,
 "words": [["Bhai,", 0.24, 0.84], ["yahan", 1.12, 1.32], ["toh", 1.36, 1.52], ["deewar", 1.56, 1.92], ["thi!", 2.0, 2.56]]}
```

Times are seconds from the start of the audio file. Take them from the speech service's word timestamps or a transcription. The clip starts with the audio, so play both together. Bracketed tags such as `[whispering]` are ignored. Roman-script Hindi works. It follows letters, not true phonemes.
