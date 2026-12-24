# Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `git ... failed` or `npm ... failed` in setup | No access to github.com or registry.npmjs.org. The user allows them in the code-execution network settings. |
| `No playwright` / no Chrome | Only the stills need them. The build, validator and interactive viewer work without. |
| A garment keeps an old print or stripe | Give the top a colour and `"plain": true`. |
| Skin patch keeps the wrong tone at a sleeve end | That body needs a trait (`short_sleeves`, `bare_legs`, `open_neck`, `sleeveless`) in `bodies` in `assets/catalog.json`. |
| Gap or step at the collar | Try another top or face pairing. Open collars (blazer, cardigan) suit only some heads; using head and top from the same model always fits. |
| `neck fit: no matching collar found` | The top has no open collar ring. Use the head of the same model or another top. |
| Straps touch the shirt in wide arm poses | Normal within a few millimetres. Remove the backpack for close-ups of hugging or crossed arms. |
| Validator: a hand is close to or inside the torso | Look at the filmstrip. Heavy builds are wider than the captured actor: choose another gesture, or a slimmer build. |
| Viewer stays on "Loading" | It must be served over http(s) or published as an artifact; opening `index.html` from disk is blocked by the browser. |
| File too large for the user's tool | Fewer gestures; textures are most of the rest. |

Technical limits: 30 fps clips, one skeleton per gender, no cloth or hair simulation, no wrinkle maps, mouth interior is simple, eyes follow the animation rather than a target.
