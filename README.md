# Umbara Samples

A tour of what [Umbara](https://github.com/umbara-engine/Umbara) 0.1.0 does, one scene per
feature. Open the project in the editor (or play it built) and it starts on a menu; each card
opens a sample, and **Esc** or its **Menu** button comes back.

| Sample | What it shows |
|---|---|
| **Graphics settings** | A complete options menu, live: resolution, full screen, VSync and frame rate limit (`Screen`, `App`); render scale, upscaler, shadows, cascades, filtering, reflection probes, occlusion culling (`Graphics`); anti-aliasing and MSAA (the camera); ambient occlusion, screen-space reflections and GI, bloom, tonemapping, exposure, motion blur, depth of field, vignette, volumetric fog… (the volume's `post_volume`). Quality presets, and frame time measured as you change them. |
| **Synthesizer** | `Lead.usynth`, a subtractive synth whose every knob is a parameter set from a script: five oscillators and noise, a filter of four kinds with an envelope and an LFO, an amplitude envelope (attack, decay, sustain, release), vibrato, glide, drive, bit crusher, echo, and the effects bus's reverb. Played with the mouse or the keyboard (A W S E D F T G Y H U J K; Z and X change the octave), or by an arpeggiator with a kick and a hi-hat (one-shot synths with their own parameters). Live displays of the waveform, the filter's response and the envelope, drawn with UI Lines. |
| **3D lighting** | Six stations of one scene at dusk: coloured point lights with soft shadows, a spot light with PCSS and contact shadows, an area light, emission and bloom, reflections (a planar mirror, a reflection probe, screen-space), volumetric fog, distance fog switched from a script (`Lighting`) and a local volume that grades the image only inside it. The time of day moves the sun and the procedural sky. |
| **Physics** | Rigid bodies, a bouncy physics material, a chain of ball joints with a wrecking ball, a see-saw on a hinge, dominoes, raycasts from the pointer (click to throw), overlaps (an explosion), gravity and time scale. |
| **Particles** | GPU particles: a campfire (flames, smoke, embers with noise), a fountain colliding with what the camera sees and splashing through a sub-emitter, fireworks (rockets with trails bursting through sub-emitters), a portal in world space, grinder sparks, dust. |
| **Telemetry** | A racing dashboard built at run time by one script with `UI.*`: an arc tachometer, shift lights, pedal bars, a G-meter, a scrolling speed trace, lap times and deltas, tyre temperatures, a track map, over a car on a turntable whose V8 (`Engine.usynth`) follows the simulated revs and throttle. |
| **Splines** | A road and its glowing barriers laid along splines, cars following the curve with light trails, and cameras that orbit, chase, ride a rail (another spline) or go on board. |

Everything is made from the engine's built-in meshes and materials: no imported art.

## How it's made

The scenes, materials and post-processing profiles are generated with `umbara-cli` by
[`Source/build.py`](Source/build.py) (its helpers are in `Source/umbara_build.py`): change it
and build again rather than editing the `.uscene` files by hand. The behaviour is in the Luau
scripts under `Assets/Scripts/`.

```sh
UMBARA_CLI=path/to/umbara-cli python Source/build.py            # every scene
UMBARA_CLI=path/to/umbara-cli python Source/build.py Physics    # one of them
umbara-cli check .
umbara-cli run . Lighting --seconds 3 --shot lighting.png
```

`umbara-cli` is found on the `PATH` when `UMBARA_CLI` isn't set. Python 3.9 or later.

## Scripts worth reading

- `Shared/UiForward.luau`: one controller script per menu; each control forwards its event to
  a function of it.
- `GraphicsSettings/GraphicsMenu.luau`: a table of settings, each with how to read and apply it.
- `Synthesizer/SynthPanel.luau`: `self.audio:set` and `trigger`, one-shot synths with params.
- `Telemetry/Telemetry.luau`: interface made from code, `UI.arc`, `UI.add_point`, and the
  car's engine (`Engine.usynth`) driven by its simulation.
- `Lighting/LightingTour.luau`: the post-processing volume's effects and the scene's own fog
  (`Lighting.fog`).
- `Splines/SplineFollower.luau`: `spline:at(distance)` and banked turns.
