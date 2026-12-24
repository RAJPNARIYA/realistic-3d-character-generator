# Character configuration

Only `name` and `gender` are required. `character.py summary` fills in everything else and reports any value it does not know together with the valid ones.

| Field | Values | Default |
|---|---|---|
| `name` | any text | required |
| `gender` | `male`, `female` | required |
| `age` | 18+; a number or a range such as `"25-30"` | 24 |
| `role` | `student`, `teacher`, `business`, `businessman`, `businesswoman`, `doctor`, `nurse`, `police`, `police_officer`, `security`, `pilot`, `worker`, `casual` | `student` |
| `body_type` | `slim`, `average`, `athletic`, `muscular`, `stocky`, `heavy` | `average` |
| `height_cm` | 140-215; `1.75`, `175` or `"5'9"` | 175 / 163 |
| `skin_tone` | a name from `options`, or `#rrggbb` | `medium_brown` |
| `eyes` | a name or `#rrggbb` | `dark_brown` |
| `hair` | `{"style": ..., "color": ...}` style must exist for that gender (`catalog`) | first match |
| `face` | sliders -1..1: `jaw`, `cheeks`, `chin`, `nose`, `lips`, `brow_ridge` (words such as `"narrow"` or `"full"` also work); `beard`: `none` or `keep`; `base`: a model name from `catalog` | from age and hair |
| `outfit` | `top`, `bottom`, `shoes`, each `{"item": type or model name, "color": name or #hex or "original", "plain": true}`. `plain: true` removes prints from recoloured tops | from role |
| `accessories` | `backpack`, `round_glasses`, `glasses`, `sunglasses` | from role |
| `personality` | sets resting face and posture in the calm gestures | `friendly` |
| `visual_style` | `photorealistic`, `semi_realistic`, `stylized_realistic` | `photorealistic` |
| `look` | `scary`, `tired`, `ghostly`, or an object `{"makeup": {"orbit": 0-1, "pallor": 0-1, "lips": "#hex"}, "eyes": name, "face": sliders}` | none |
| `gestures` | a package name, a list, or `{"package": "standard", "add": [...], "remove": [...]}` | `standard` |
| `custom_gestures` | see `gestures.md` | none |
| `dialogue` | lines added by `character.py dialogue` | none |

`id` and `identity` are written by the tool. `id` stays fixed for the life of the character. `identity` is a hash of face, hair, skin, eyes, build and height, so a changed value shows that the person, not only the clothes, was altered.

`top`, `bottom` and `shoes` may come from different models, and the head from a fourth. Uniforms and suits look best with all three from the same item, which is what the roles do.
