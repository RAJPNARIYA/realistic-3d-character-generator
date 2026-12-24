# Using characters in scenes and videos

- **Scale and axes:** metres, Y up, feet at y = 0, facing +Z. Characters can share one scene without scaling.
- **Same names everywhere:** joints (`Bip01_*`), face shapes and gesture names are identical for every character, so a shot written for one works for another.
- **Moving through a scene:** walk and run are in place. Move the character at the `speed` in `viewer/manifest.json` (m/s), or the feet slide. Turn clips rotate the skeleton root; when one ends, add its `yaw` to the character object and start the next clip.
- **Blending:** record the pose on screen and blend from it to the new clip over 0.2-0.4 s. `templates/viewer/viewer.js` (`transition`, `pose`) does this for any pair of clips.
- **Seat height:** the seat surface is at 0.46 m for a 1.78 m person, 0.47 m behind the start position.
- **Rendering stills or video here:** draw each frame from its time, never in real time, in headless Chrome with software WebGL (see `scripts/preview.py` for flags), and pipe JPEG frames to ffmpeg. 1080x1920 takes roughly 1.5 s a frame. Check a few key frames before the full render.
- **Hair in three.js:** set `alphaTest` 0.45 on the `Hair` mesh and turn off its shadows, or the strands look speckled.
- **Lighting:** one warm key with soft shadows, a dim cool rim, and a weak environment map. Under overhead light, lower the hair's specular so black hair does not turn grey.
- **Other software:** import the GLB into Blender, Unreal or Unity. Animations arrive as separate clips and the face shapes as shape keys or blend shapes.
- **Consistency across episodes:** store each `character.json` with the project and rebuild from it. Re-dress with `modify`; do not start a new configuration.
