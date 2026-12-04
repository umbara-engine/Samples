"""Builds the Samples project's scenes, materials and post-processing profiles with umbara-cli.

    python Source/build.py              every scene
    python Source/build.py Menu Physics only those

umbara-cli is found on the PATH, or named by the UMBARA_CLI environment variable. Each scene
is made from scratch every time: change this file, not the .uscene files.
"""

from __future__ import annotations

import math
import re
import sys

from umbara_build import (ASSETS, DIM, INK, ROOT, Asset, Col, E, Scene, comp, curve, effects, glass, gradient,
                          material, prefab, rect, renderer, rgb, rgba, scripts, slot, with_alpha, write_asset)

# Each sample's colour, used on its card and in its scene.
ACCENT = {
    "GraphicsSettings": (0.38, 0.66, 1.0),
    "Synthesizer": (1.0, 0.42, 0.72),
    "Lighting": (1.0, 0.72, 0.3),
    "Physics": (0.42, 0.9, 0.55),
    "Particles": (1.0, 0.5, 0.25),
    "Telemetry": (0.62, 0.5, 1.0),
    "Splines": (0.3, 0.88, 0.9),
}

SAMPLES = [
    ("GraphicsSettings", "Graphics settings",
     "A complete options menu driving the Graphics API, the camera and the post-processing volume live."),
    ("Synthesizer", "Synthesizer",
     "Oscillators, filter, envelope, LFOs, drive, bit crusher and echo, played from the keyboard."),
    ("Lighting", "3D lighting",
     "Point, spot and area lights, soft shadows, emission, reflection probes, fog and local volumes."),
    ("Physics", "Physics",
     "Rigid bodies, joints, bouncy materials, raycasts and explosions. Click to throw a ball."),
    ("Particles", "Particles",
     "Fire, smoke, sparks, fireworks with sub-emitters, trails, noise and collisions."),
    ("Telemetry", "Telemetry",
     "A racing dashboard made from a script: UI lines, arcs, gauges, glass and live charts."),
    ("Splines", "Splines",
     "A road laid along a spline, cars following it with light trails, and a rail camera."),
]


# ---- Post-processing profiles ---------------------------------------------------------------

TEMPLATE = (ROOT / "Source" / "post_template.upost").read_text(encoding="utf-8")


def profile(name: str, **effects_on) -> str:
    """Writes Settings/<name>.upost: the default profile with the effects given turned on and
    their settings changed (`bloom={"intensity": 0.8}`); gives its reference."""
    text = TEMPLATE
    for effect, settings in effects_on.items():
        m = re.search(rf"^    {effect}: \(\n(.*?)^    \),\n", text, re.S | re.M)
        assert m, effect
        block = m.group(1)
        settings = {"enabled": True, **settings}
        for key, value in settings.items():
            if isinstance(value, bool):
                v = "true" if value else "false"
            elif isinstance(value, (int, float)):
                v = repr(float(value))
            elif isinstance(value, tuple):
                if len(value) == 3 and key in ("tint", "color", "shadows_tint", "highlights_tint"):
                    v = f"(\n            r: {value[0]},\n            g: {value[1]},\n            b: {value[2]},\n        )"
                else:
                    v = "(" + ", ".join(repr(float(x)) for x in value) + ")"
            else:
                v = str(value)
            # A value on its line, or a struct over several (a colour) up to its closing line.
            new, n = re.subn(rf"^        {key}: ([^\n]*?|\(\n.*?^        \)),$", f"        {key}: {v},", block,
                             count=1, flags=re.S | re.M)
            assert n == 1, (effect, key)
            block = new
        text = text[: m.start(1)] + block + text[m.end(1):]
    write_asset(f"Settings/{name}.upost", text)
    return f"path:Settings/{name}.upost"


def volume(sc: Scene, profile_ref: str):
    sc.set("Post Process Volume", comp("Volume", mode=E("Global"), profile=profile_ref, weight=1.0))


def camera(sc: Scene, at, rot=(0, 0, 0), aa="Smaa", fov=60.0, extra=(), background=None, clear="Skybox"):
    fields = dict(field_of_view=float(fov), anti_aliasing=E(aa), near=0.1, far=600.0, clear_flags=E(clear))
    if background:
        fields["background"] = rgb(*background)
    sc.set("Main Camera", comp("Camera", **fields), *extra, at=at, rot=rot)


def sun(sc: Scene, rot, color=(1, 0.95, 0.86), intensity=1.0, shadows="Soft", **more):
    sc.set("Directional Light", comp("Light", kind=E("Directional"), color=rgb(*color), intensity=float(intensity),
                                     shadows=E(shadows), **more), rot=rot)


def point_light(sc, name, at, color, intensity=2.0, rng=6.0, shadows="None", parent=None, extra=()):
    return sc.spawn(name, comp("Light", kind=E("Point"), color=rgb(*color), intensity=float(intensity),
                               range=float(rng), shadows=E(shadows)), *extra, parent=parent, at=at)


def orbit(target, distance, yaw, pitch, spin=4.0, lo=2.0, hi=40.0):
    return slot("Shared/OrbitCamera", target=target, distance=distance, yaw=yaw, pitch=pitch, auto_spin=spin,
                min_distance=lo, max_distance=hi)


# ---- Menu ------------------------------------------------------------------------------------

def menu():
    sc = Scene("Menu")
    sc.lighting(sky=E("Gradient"), gradient_top=rgb(0.015, 0.02, 0.05), gradient_horizon=rgb(0.09, 0.07, 0.14),
                gradient_bottom=rgb(0.01, 0.01, 0.015), ambient_intensity=0.7, reflection_intensity=0.6,
                fog=True, fog_mode=E("Exponential"), fog_density=0.035, fog_color=rgb(0.05, 0.04, 0.08))
    camera(sc, (0, 4, 16), fov=50.0, extra=[scripts(orbit((0, 1.0, 0), 15.5, 0, 14, spin=5, lo=8, hi=24))], aa="Taa")
    sun(sc, (-55, 150, 0), color=(0.55, 0.65, 1.0), intensity=0.2)
    volume(sc, profile("Menu", tonemapping={"mode": "Agx"}, bloom={"intensity": 0.6, "threshold": 1.0, "scatter": 0.7},
                       vignette={"intensity": 0.38, "smoothness": 0.5},
                       ambient_occlusion={"mode": "Cortao", "quality": "High", "intensity": 1.2},
                       exposure={"compensation": 0.3}))

    floor = material("Floor Gloss", base=(0.045, 0.05, 0.065), smoothness=0.72)
    stone = material("Pillar", base=(0.16, 0.17, 0.2), smoothness=0.35)
    chrome = material("Chrome", base=(0.95, 0.95, 0.97), metallic=1.0, smoothness=0.96)
    sc.spawn("Floor", renderer("plane", floor), comp("Collider", size=(10.0, 0.01, 10.0)), scale=(30, 1, 30))

    sc.spawn("Pillars")
    for i, (key, title, _) in enumerate(SAMPLES):
        a = math.radians(i * 360 / len(SAMPLES) + 90)
        x, z = math.cos(a) * 6.2, -math.sin(a) * 6.2
        h = 2.2 + 0.35 * math.sin(i * 1.7)
        acc = ACCENT[key]
        neon = material(f"Neon {title}", base=acc, emission=acc, intensity=7.0, smoothness=0.6)
        p = sc.spawn(title, parent="Pillars", at=(x, 0, z), rot=(0, math.degrees(a), 0))
        sc.spawn("Column", renderer("cube", stone), parent=p, at=(0, h / 2, 0), scale=(0.7, h, 0.7))
        sc.spawn("Cap", renderer("cube", neon, shadows=False), parent=p, at=(0, h + 0.07, 0), scale=(0.78, 0.1, 0.78))
        point_light(sc, "Light", (0, h + 0.9, 0), acc, intensity=4.0, rng=7.0, parent=p)

    sc.spawn("Pedestal", renderer("cylinder", stone), at=(0, 0.25, 0), scale=(2.4, 0.25, 2.4))
    sc.spawn("Orb", renderer("sphere", chrome), scripts(slot("Shared/Spin", speed=(0, 20, 0), bob_height=0.15,
                                                             bob_speed=0.25)),
             at=(0, 1.75, 0), scale=(1.9, 1.9, 1.9))
    sc.spawn("Probe", comp("ReflectionProbe", mode=E("Realtime"), refresh=E("OnStart"), size=(20.0, 8.0, 20.0),
                           box_projection=False), at=(0, 1.75, 0))

    # ---- The interface ----
    ui = sc.canvas("Canvas", comp("UiGroup", alpha=0.0), scripts(slot("Menu/MenuScreen")))
    sc.text("Title", ui, "top_left", (124, 96), (900, 110), "UMBARA", font_size=104, character_spacing=28.0,
            extra=[effects(glow=True, glow_color=rgba(0.5, 0.7, 1.0, 0.35), glow_size=18.0)])
    sc.text("Version", ui, "top_left", (130, 206), (900, 40), "Samples  ·  version 0.1.0", font_size=30, color=DIM)
    sc.text("Intro", ui, "top_left", (130, 258), (1100, 70),
            "A tour of what the engine does today, each sample a scene of its own. Pick one; "
            "<b>Esc</b> or its <b>Menu</b> button brings you back here.", font_size=22, color=DIM, wrap=True)

    cards = sc.spawn("Cards", rect("stretch", (0, 0), (0, 0)), parent=ui)
    w, h, gap, top = 400, 196, 24, 430
    left = (1920 - (4 * w + 3 * gap)) / 2
    entries = SAMPLES + [("Quit", "Quit", "Close the samples (in the editor, stop playing).")]
    for i, (key, title, desc) in enumerate(entries):
        col, row = i % 4, i // 4
        acc = ACCENT.get(key, (0.7, 0.72, 0.78))
        action = (slot("Shared/SceneButton", scene=key) if key != "Quit"
                  else slot("Shared/UiForward", handler="MenuScreen", method="quit"))
        card = sc.spawn(f"Card {i + 1:02d}", rect("top_left", (left + col * (w + gap), top + row * (h + gap)), (w, h)),
                        comp("UiImage", color=rgba(0.06, 0.07, 0.095, 0.66), corner_radius=18.0),
                        comp("UiButton", normal_color=rgba(1, 1, 1), hover_color=rgba(1, 1, 1),
                             pressed_color=rgba(*[0.6 + 0.4 * c for c in acc])),
                        effects(shadow=True, shadow_color=rgba(0, 0, 0, 0.5), shadow_offset=(0.0, 10.0),
                                shadow_softness=26.0, background_blur=E("Blur"), blur_radius=14.0,
                                outline=True, outline_color=with_alpha(acc, 0.15), outline_width=1.5,
                                outline_position=E("Inside"), glow=False, glow_size=22.0),
                        scripts(action, slot("Menu/MenuCard", accent=Col(*acc))), parent=cards)
        sc.text("Number", card, "top_left", (28, 22), (80, 30), f"{i + 1:02d}" if key != "Quit" else "—",
                font_size=20, color=acc, character_spacing=10.0)
        sc.text("Title", card, "top_left", (28, 52), (344, 44), title, font_size=32)
        sc.text("Description", card, "top_left", (28, 100), (344, 76), desc, font_size=18, color=DIM, wrap=True,
                valign="Top")
        sc.text("Arrow", card, "top_right", (-24, 18), (40, 36), "→" if key != "Quit" else "×", font_size=28,
                color=acc, align="Right")

    sc.text("Footer", ui, "bottom_left", (124, -40), (1100, 30),
            "Every scene here was made with umbara-cli and Luau scripts: see Source/build.py.",
            font_size=18, color=DIM, alpha=0.8)
    sc.text("Hint", ui, "bottom_right", (-124, -40), (600, 30), "Drag to look around  ·  wheel to zoom",
            font_size=18, color=DIM, alpha=0.8, align="Right")
    sc.build()


# ---- Graphics settings -------------------------------------------------------------------------

# The options panel's rows: (key, label, control). A key starting with "#" is a section.
GRAPHICS_ROWS = [
    ("#", "Display", None),
    ("resolution", "Resolution", ("dropdown", ["The display's"])),
    ("fullscreen", "Full screen", ("toggle",)),
    ("vsync", "VSync", ("toggle",)),
    ("fps_limit", "Frame rate limit", ("dropdown", ["Unlimited", "30", "60", "120", "144", "240"])),
    ("#", "Rendering", None),
    ("render_scale", "Render scale", ("slider", 0.25, 1.0)),
    ("upscaler", "Upscaler", ("dropdown", ["Bilinear", "DittoSR", "Point"])),
    ("sharpness", "DittoSR sharpness", ("slider", 0.0, 1.0)),
    ("anti_aliasing", "Anti-aliasing", ("dropdown", ["None", "FXAA", "SMAA", "TAA"])),
    ("msaa", "MSAA", ("dropdown", ["Off", "2×", "4×", "8×"])),
    ("occlusion_culling", "Occlusion culling", ("toggle",)),
    ("#", "Shadows", None),
    ("shadows", "Quality", ("dropdown", ["Off", "Low (1024)", "Medium (2048)", "High (4096)"])),
    ("shadow_distance", "Distance", ("slider", 10.0, 200.0)),
    ("shadow_cascades", "Cascades", ("slider", 1.0, 4.0, True)),
    ("cascade_split", "Cascade split", ("slider", 0.0, 1.0)),
    ("shadow_filtering", "Filtering", ("dropdown", ["Per light", "Hard", "Soft", "PCSS"])),
    ("shadow_softness", "Softness", ("slider", 0.25, 4.0)),
    ("contact_shadows", "Contact shadows (sun)", ("toggle",)),
    ("#", "Lighting", None),
    ("ambient_occlusion", "Ambient occlusion", ("dropdown", ["Off", "GTAO", "CORTAO"])),
    ("ao_quality", "AO quality", ("dropdown", ["Low", "Medium", "High"])),
    ("reflections", "Screen-space reflections", ("dropdown", ["Off", "Low", "Medium", "High"])),
    ("reflection_probes", "Reflection probes", ("toggle",)),
    ("global_illumination", "Screen-space GI", ("toggle",)),
    ("volumetric_fog", "Volumetric fog", ("toggle",)),
    ("god_rays", "God rays", ("toggle",)),
    ("#", "Post-processing", None),
    ("tonemapper", "Tonemapper", ("dropdown", ["None", "Neutral", "AgX", "ACES"])),
    ("exposure", "Exposure", ("slider", -2.0, 2.0)),
    ("bloom", "Bloom", ("toggle",)),
    ("bloom_intensity", "Bloom intensity", ("slider", 0.0, 2.0)),
    ("motion_blur", "Motion blur", ("toggle",)),
    ("depth_of_field", "Depth of field", ("toggle",)),
    ("vignette", "Vignette", ("toggle",)),
    ("chromatic_aberration", "Chromatic aberration", ("toggle",)),
    ("sharpening", "Sharpening (CAS)", ("toggle",)),
]


def graphics_settings():
    key = "GraphicsSettings"
    acc = ACCENT[key]
    sc = Scene(key)
    sc.lighting(sky=E("Procedural"), ambient_intensity=1.0, reflection_intensity=1.0)
    camera(sc, (10, 4, 10), fov=55.0, extra=[scripts(orbit((-1.5, 1.4, -2), 14, 40, 13, spin=3, lo=4, hi=40))])
    sc.set("Directional Light", name="Sun")
    sun_light = comp("Light", kind=E("Directional"), color=rgb(1.0, 0.93, 0.82), intensity=1.6, shadows=E("Soft"))
    sc.set("Sun", sun_light, rot=(-32, -35, 0))
    volume(sc, profile("Showroom", tonemapping={"mode": "Agx"}, exposure={"mode": "Fixed", "compensation": 0.0},
                       bloom={"intensity": 0.5, "threshold": 1.0},
                       ambient_occlusion={"mode": "Cortao", "quality": "Medium", "intensity": 1.0, "radius": 0.8},
                       reflections={"quality": "Medium", "intensity": 1.0},
                       vignette={"intensity": 0.25},
                       motion_blur={"enabled": False, "intensity": 0.6},
                       depth_of_field={"enabled": False, "mode": "Manual", "focus_distance": 14.0,
                                       "focus_range": 6.0, "far_blur": 10.0, "near_blur": 6.0},
                       chromatic_aberration={"enabled": False, "intensity": 0.15},
                       sharpening={"enabled": False, "sharpness": 0.6},
                       global_illumination={"enabled": False, "intensity": 1.0, "resolution": "Half"},
                       volumetric_fog={"enabled": False, "density": 0.018, "height_falloff": 0.08,
                                       "anisotropy": 0.7, "max_distance": 120.0},
                       god_rays={"enabled": False, "intensity": 0.8}))

    concrete = material("Concrete", base=(0.5, 0.5, 0.48), smoothness=0.3)
    stone = material("Stone Warm", base=(0.72, 0.66, 0.58), smoothness=0.25)
    puddle = material("Puddle", base=(0.06, 0.06, 0.065), smoothness=0.93)
    white = material("White Plastic", base=(0.85, 0.86, 0.88), smoothness=0.55)
    red = material("Red Paint", base=(0.75, 0.08, 0.06), smoothness=0.8)
    neon = material("Neon Blue", base=acc, emission=acc, intensity=10.0)
    sc.spawn("Ground", renderer("plane", concrete), scale=(20, 1, 20))
    sc.spawn("Puddle", renderer("plane", puddle), at=(-3.0, 0.004, 3.0), rot=(0, 25, 0), scale=(0.42, 1, 0.26))

    # Five spheres of gold from rough to polished: what reflections and probes change.
    row = sc.spawn("Spheres", at=(-1.5, 0.75, 0))
    for i in range(5):
        s = 0.1 + i * 0.22
        mat = material(f"Gold {round(s * 100)}", base=(1.0, 0.76, 0.33), metallic=1.0, smoothness=s)
        sc.spawn(f"Sphere {i + 1}", renderer("sphere", mat), parent=row, at=((i - 2) * 1.8, 0, 0), scale=(1.5, 1.5, 1.5))

    # Steps and boxes: corners and creases for ambient occlusion, contact shadows.
    steps = sc.spawn("Steps", at=(3.2, 0, -3.6), rot=(0, -20, 0))
    for i in range(5):
        h = 0.4 + i * 0.4
        sc.spawn(f"Step {i + 1}", renderer("cube", stone), parent=steps, at=(0, h / 2, -i * 0.5), scale=(3, h, 0.5))
    sc.spawn("Box A", renderer("cube", white), at=(3.6, 0.35, 1.8), rot=(0, 20, 0), scale=(0.7, 0.7, 0.7))
    sc.spawn("Box B", renderer("cube", white), at=(4.2, 0.25, 2.5), rot=(0, -15, 0), scale=(0.5, 0.5, 0.5))
    sc.spawn("Box C", renderer("cube", red), at=(3.7, 0.95, 1.85), rot=(0, 50, 0), scale=(0.5, 0.5, 0.5))

    # A colonnade running into the distance: shadow distance, cascades, fog, god rays.
    cols = sc.spawn("Colonnade", at=(-1.5, 0, -7))
    for i in range(14):
        z = -i * 6.0
        for side, x in (("L", -5.0), ("R", 5.0)):
            sc.spawn(f"Column {side}{i + 1}", renderer("cylinder", stone), parent=cols, at=(x, 3, z), scale=(0.9, 3, 0.9))
        sc.spawn(f"Beam {i + 1}", renderer("cube", stone), parent=cols, at=(0, 6.3, z), scale=(11.5, 0.6, 1.2))
        sc.spawn(f"Strip {i + 1}", renderer("cube", neon, shadows=False), parent=cols, at=(0, 5.95, z),
                 scale=(9.0, 0.06, 0.06))

    # A fence of thin poles: what anti-aliasing and render scale change most.
    fence = sc.spawn("Fence", at=(-9, 0, 2))
    for i in range(24):
        sc.spawn(f"Pole {i + 1}", renderer("cube", white), parent=fence, at=(0, 0.9, -i * 0.35), scale=(0.04, 1.8, 0.04))
    sc.spawn("Rail", renderer("cube", white), parent=fence, at=(0, 1.75, -4.0), scale=(0.06, 0.06, 8.3))

    # A spinning sculpture: motion blur.
    sculpt = sc.spawn("Sculpture", scripts(slot("Shared/Spin", speed=(0, 90, 0))), at=(-6, 1.6, -3))
    for i in range(6):
        a = i * 60
        sc.spawn(f"Blade {i + 1}", renderer("cube", red if i % 2 else white), parent=sculpt, rot=(0, a, 0),
                 at=(math.sin(math.radians(a)) * 0.9, 0, math.cos(math.radians(a)) * 0.9), scale=(0.15, 1.6, 0.6))
    sc.spawn("Stand", renderer("cylinder", stone), at=(-6, 0.4, -3), scale=(0.5, 0.4, 0.5))
    sc.spawn("Probe", comp("ReflectionProbe", mode=E("Realtime"), refresh=E("OnStart"), size=(40.0, 14.0, 40.0)),
             at=(0, 2, 0))

    # ---- The interface ----
    ui = sc.canvas("Canvas", scripts(slot("GraphicsSettings/GraphicsMenu")))
    sc.header("Graphics settings", "Graphics, Screen, App, the camera and the volume, live.", acc)
    stats = sc.panel("Stats Panel", ui, "top_left", (24, 148), (760, 96), radius=16.0)
    sc.text("Stats", stats, "stretch", (0, 0), (-48, -20), "…", font_size=21, color=INK, valign="Middle")
    sc.text("Hint", ui, "bottom_left", (32, -30), (900, 60),
            "Drag to orbit  ·  wheel to zoom\nIn the editor the Game view is the window: resolution and full screen "
            "apply in a built game.", font_size=17, color=DIM, wrap=True, valign="Bottom")

    panel = sc.panel("Options", ui, "top_right", (-24, 24), (640, 1032), radius=20.0)
    sc.text("Title", panel, "top_left", (28, 18), (300, 44), "Options", font_size=32)
    sc.text("Preset Name", panel, "top_right", (-28, 22), (300, 40), "", font_size=19, color=acc, align="Right")
    for i, p in enumerate(["Low", "Medium", "High", "Ultra"]):
        sc.button(f"Preset {p}", panel, "top_left", (28 + i * 148, 72), (136, 44), p, font_size=20, accent=acc,
                  slots=[slot("Shared/UiForward", handler="GraphicsMenu", method="preset", arg=p)])
    lst = sc.spawn("List", rect("stretch", (0, 32), (-24, -260)), comp("UiScroll", vertical=True),
                   comp("UiMask", show_mask_graphic=False, softness=18.0),
                   comp("UiLayout", direction=E("Vertical"), spacing=2.0, padding=6.0, align=E("Stretch")),
                   parent=panel)
    fwd = lambda k: [slot("Shared/UiForward", handler="GraphicsMenu", method="change", arg=k)]
    sections = 0
    for k, label, ctl in GRAPHICS_ROWS:
        if k == "#":
            sections += 1
            r = sc.spawn(f"Section {sections}", rect("top_left", (0, 0), (0, 46)), parent=lst)
            sc.text("Label", r, "stretch", (14, 6), (-28, -6), label.upper(), font_size=16, color=acc,
                    character_spacing=12.0, valign="Bottom")
            continue
        r = sc.spawn(k, rect("top_left", (0, 0), (0, 48)), parent=lst)
        sc.text("Label", r, "stretch_left", (16, 0), (300, 0), label, font_size=20)
        kind = ctl[0]
        if kind == "toggle":
            sc.toggle("Control", r, "right", (-108, 0), (200, 32), "", False, slots=fwd(k), accent=acc)
        elif kind == "slider":
            sc.slider("Control", r, "right", (-108, 0), (200, 28), ctl[1], ctl[1], ctl[2], slots=fwd(k),
                      whole=len(ctl) > 3, accent=acc)
            sc.text("Value", r, "right", (-16, 0), (84, 30), "", font_size=18, color=DIM, align="Right")
        else:
            sc.dropdown("Control", r, "right", (-16, 0), (292, 36), ctl[1], slots=fwd(k), font_size=18)
    sc.button("Reset", panel, "bottom", (0, -24), (592, 48), "Back to the project's settings", font_size=20,
              accent=acc, slots=[slot("Shared/UiForward", handler="GraphicsMenu", method="reset")])
    sc.build()


# ---- Synthesizer -------------------------------------------------------------------------------

def control_row(sc: Scene, panel: str, y: float, key: str, label: str, ctl, acc, handler: str, value=None, label_w=150):
    """A row of a panel: its label, its control (a slider, a dropdown or a toggle) and its value,
    named after `key`; the control's changes go to handler.change(value, key)."""
    r = sc.spawn(key, rect("top_left", (24, y), (408, 38)), parent=panel)
    sc.text("Label", r, "stretch_left", (0, 0), (label_w, 0), label, font_size=19)
    fwd = [slot("Shared/UiForward", handler=handler, method="change", arg=key)]
    if ctl[0] == "slider":
        sc.slider("Control", r, "left", (label_w, 0), (320 - label_w, 26), ctl[1] if value is None else value, ctl[1],
                  ctl[2], slots=fwd, accent=acc, whole=len(ctl) > 3)
        sc.text("Value", r, "right", (0, 0), (84, 30), "", font_size=17, color=DIM, align="Right")
    elif ctl[0] == "toggle":
        sc.toggle("Control", r, "left", (label_w, 0), (40, 30), "", ctl[1], slots=fwd, accent=acc)
    else:
        sc.dropdown("Control", r, "left", (label_w, 0), (408 - label_w, 34), ctl[1],
                    value=ctl[2] if len(ctl) > 2 else 1, slots=fwd, font_size=18)
    return r


def synth_row(sc: Scene, panel: str, y: float, key: str, label: str, ctl, acc, handler="SynthPanel"):
    return control_row(sc, panel, y, key, label, ctl, acc, handler)


def synth_module(sc, ui, name, x, rows, acc, display=None):
    p = sc.panel(name, ui, "top_left", (x, 152), (456, 520), radius=18.0)
    sc.text("Title", p, "top_left", (24, 14), (400, 30), name.upper(), font_size=17, color=acc,
            character_spacing=14.0)
    box = sc.spawn("Display", rect("top_left", (24, 50), (408, 104)),
                   comp("UiImage", color=rgba(0.02, 0.02, 0.03, 0.7), corner_radius=10.0, raycast_target=False),
                   effects(inner_shadow=True, inner_shadow_color=rgba(0, 0, 0, 0.6), inner_shadow_size=10.0),
                   parent=p)
    # A grid behind the curve.
    sc.spawn("Grid", rect("stretch", (0, 0), (-16, -16)),
             comp("UiLine", points=[(0.0, 0.5), (1.0, 0.5)], width=1.0, color=rgba(1, 1, 1, 0.12),
                  dash_length=4.0, dash_gap=6.0), parent=box)
    if display:
        sc.spawn(display[0], rect("stretch", (0, 0), (-20, -20)), comp("UiLine", **display[1]), parent=box)
    y = 168
    for key, label, ctl in rows:
        synth_row(sc, p, y, key, label, ctl, acc)
        y += 42
    return p, box


def synthesizer():
    key = "Synthesizer"
    acc = ACCENT[key]
    sc = Scene(key)
    sc.lighting(sky=E("Color"), sky_color=rgb(0.02, 0.015, 0.03), ambient=E("Color"),
                ambient_color=rgb(0.05, 0.04, 0.07), ambient_intensity=1.0)
    camera(sc, (0, 0, 10), clear="SolidColor", background=(0.025, 0.02, 0.04))
    sc.set("Directional Light", active=False)
    volume(sc, profile("Synth", tonemapping={"mode": "Agx"}, bloom={"intensity": 0.9, "threshold": 0.8, "scatter": 0.8},
                       vignette={"intensity": 0.45, "smoothness": 0.6}))
    # Glowing orbs drifting behind the interface.
    orbs = sc.spawn("Orbs")
    for i in range(9):
        c = [acc, (0.5, 0.4, 1.0), (0.3, 0.8, 1.0)][i % 3]
        glow = material(f"Glow {i % 3}", base=c, emission=c, intensity=6.0)
        x, y, z = -9 + i * 2.3, math.sin(i * 1.3) * 3.0, -6 - (i % 4) * 2.5
        sc.spawn(f"Orb {i + 1}", renderer("sphere", glow, shadows=False),
                 scripts(slot("Shared/Spin", speed=(0, 0, 0), bob_height=0.6 + 0.2 * (i % 3), bob_speed=0.08 + 0.03 * (i % 4))),
                 parent=orbs, at=(x, y, z), scale=(0.5 + 0.25 * (i % 3),) * 3)

    # The instrument: an Audio Source playing Lead.usynth from the start, silent until a note.
    sc.spawn("Synth", comp("AudioSource", clip="path:Audio/Lead.usynth", looping=True, play_on_start=True,
                           volume=0.9, spatial=False))

    ui = sc.canvas("Canvas", scripts(slot("Synthesizer/SynthPanel", kick=Asset("Audio/Kick.usynth"),
                                          hat=Asset("Audio/Hat.usynth"), accent=Col(*acc))))
    sc.header("Synthesizer", "Lead.usynth's parameters, moved from a script as it plays.", acc)
    pre = sc.panel("Presets", ui, "top_right", (-24, 24), (1064, 104), radius=18.0)
    sc.text("Label", pre, "top_left", (24, 12), (200, 30), "PRESETS", font_size=17, color=acc, character_spacing=14.0)
    sc.text("Preset Name", pre, "top_right", (-24, 12), (300, 30), "Brass", font_size=17, color=DIM, align="Right")
    for i, p in enumerate(["Brass", "Bass", "Lead", "Pad", "Pluck", "Chip", "Wobble"]):
        sc.button(p, pre, "top_left", (24 + i * 146, 46), (136, 42), p, font_size=19, accent=acc,
                  slots=[slot("Shared/UiForward", handler="SynthPanel", method="preset", arg=p)])

    x = [24, 496, 968, 1440]
    synth_module(sc, ui, "Oscillators", x[0], [
        ("sine", "Sine", ("slider", 0, 1)), ("saw", "Saw (×2)", ("slider", 0, 1)),
        ("square", "Square", ("slider", 0, 1)), ("tri", "Triangle", ("slider", 0, 1)),
        ("sub", "Sub octave", ("slider", 0, 1)), ("noise", "Noise", ("slider", 0, 1)),
        ("pw", "Pulse width", ("slider", 0.05, 0.95)), ("detune", "Detune", ("slider", 0, 50)),
    ], acc, ("Wave", dict(points=[], width=2.5, color=with_alpha(acc, 1.0), smooth=False)))
    synth_module(sc, ui, "Filter", x[1], [
        ("fmode", "Type", ("dropdown", ["Low-pass", "High-pass", "Band-pass", "Notch"])),
        ("cutoff", "Cutoff", ("slider", 0, 1)), ("res", "Resonance", ("slider", 0, 0.95)),
        ("fenv", "Envelope", ("slider", 0, 1)), ("lfo_rate", "LFO rate", ("slider", 0, 1)),
        ("lfo_depth", "LFO depth", ("slider", 0, 1)),
    ], acc, ("Response", dict(points=[], space=E("Data"), data_min=(0.0, -48.0), data_max=(1.0, 24.0), width=2.5,
                              color=rgba(0.45, 0.8, 1.0), fill=E("Below"), fill_color=rgba(0.45, 0.8, 1.0, 0.15))))
    synth_module(sc, ui, "Amplifier", x[2], [
        ("attack", "Attack", ("slider", 0.001, 2)), ("decay", "Decay", ("slider", 0.01, 2)),
        ("sustain", "Sustain", ("slider", 0, 1)), ("release", "Release", ("slider", 0.01, 3)),
        ("vol", "Volume", ("slider", 0, 1)), ("glide", "Glide", ("slider", 0, 0.5)),
        ("vib_rate", "Vibrato rate", ("slider", 0.1, 12)), ("vib_depth", "Vibrato depth", ("slider", 0, 1)),
    ], acc, ("Envelope", dict(points=[], space=E("Data"), data_min=(0.0, 0.0), data_max=(1.0, 1.05), width=2.5,
                              color=rgba(1.0, 0.8, 0.4), fill=E("Below"), fill_color=rgba(1.0, 0.8, 0.4, 0.15),
                              markers=True, marker_size=7.0, marker_color=rgba(1.0, 0.9, 0.7))))
    _, box = synth_module(sc, ui, "Effects", x[3], [
        ("drive", "Drive", ("slider", 1, 12)), ("bits", "Bit depth", ("slider", 2, 16, True)),
        ("rate", "Sample rate", ("slider", 0, 1)), ("echo_time", "Echo time", ("slider", 0.05, 0.9)),
        ("echo_fb", "Echo feedback", ("slider", 0, 0.85)), ("echo_mix", "Echo mix", ("slider", 0, 1)),
        ("reverb", "Reverb (bus)", ("slider", 0, 1)),
    ], acc)
    sc.text("Now Playing", box, "stretch", (0, 0), (-24, 0), "", font_size=24, align="Center", line_spacing=-10.0)

    # The arpeggiator.
    arp = sc.panel("Arpeggiator", ui, "bottom_left", (24, -24), (456, 368), radius=18.0)
    sc.text("Title", arp, "top_left", (24, 14), (380, 30), "ARPEGGIATOR", font_size=17, color=acc, character_spacing=14.0)
    sc.toggle("Arp", arp, "top_left", (24, 58), (380, 34), "Play the held notes (or a progression)", False, accent=acc,
              slots=[slot("Shared/UiForward", handler="SynthPanel", method="toggle", arg="arp")], font_size=19)
    sc.toggle("Drums", arp, "top_left", (24, 102), (380, 34), "Kick and hi-hat (one-shot synths)", True, accent=acc,
              slots=[slot("Shared/UiForward", handler="SynthPanel", method="toggle", arg="drums")], font_size=19)
    r = synth_row(sc, arp, 150, "tempo", "Tempo", ("slider", 70, 170, True), acc)
    synth_row(sc, arp, 196, "pattern", "Pattern", ("dropdown", ["Up", "Down", "Up and down", "Random"]), acc)
    sc.text("Help", arp, "top_left", (24, 252), (382, 100),
            "Keys <b>A W S E D F T G Y H U J K</b> play an octave from C; <b>Z</b> and <b>X</b> move it. "
            "Or press the keys with the mouse.", font_size=17, color=DIM, wrap=True, valign="Top")

    # The keyboard: two octaves, white keys then black ones over them.
    kb = sc.panel("Keys", ui, "bottom_right", (-24, -24), (1400, 368), radius=18.0)
    keys = sc.spawn("Keyboard", rect("center", (0, 0), (14 * 74, 300)), parent=kb)
    white = [0, 2, 4, 5, 7, 9, 11]
    W, BW = 74, 46
    for octave in range(2):
        for i, n in enumerate(white):
            note = octave * 12 + n
            sc.spawn(f"Key {note}", rect("top_left", ((octave * 7 + i) * W + 2, 0), (W - 4, 300)),
                     comp("UiImage", color=rgba(0.92, 0.93, 0.95), corner_radius=8.0),
                     effects(shadow=True, shadow_color=rgba(0, 0, 0, 0.4), shadow_offset=(0.0, 4.0), shadow_softness=8.0),
                     scripts(slot("Synthesizer/SynthKey", note=note)), parent=keys)
            if n == 0:
                sc.text("Name", f"{keys}/Key {note}", "bottom", (0, -12), (60, 26), f"C{3 + octave}", font_size=17,
                        color=(0.4, 0.42, 0.48), align="Center")
    for octave in range(2):
        for i, n in enumerate(white):
            if n in (4, 11):
                continue
            note = octave * 12 + n + 1
            sc.spawn(f"Key {note}", rect("top_left", ((octave * 7 + i + 1) * W - BW / 2, 0), (BW, 186)),
                     comp("UiImage", color=rgba(0.1, 0.1, 0.13), corner_radius=6.0),
                     effects(shadow=True, shadow_color=rgba(0, 0, 0, 0.5), shadow_offset=(0.0, 6.0), shadow_softness=10.0),
                     scripts(slot("Synthesizer/SynthKey", note=note)), parent=keys)
    sc.build()


# ---- Lighting ----------------------------------------------------------------------------------

def lighting():
    key = "Lighting"
    acc = ACCENT[key]
    sc = Scene(key)
    sc.lighting(sky=E("Procedural"), ambient_intensity=0.55, reflection_intensity=0.8,
                fog=True, fog_mode=E("Exponential"), fog_density=0.0035, fog_color=rgb(0.55, 0.45, 0.42))
    camera(sc, (0, 20, 30), fov=55.0, aa="Taa", extra=[scripts(orbit((0, 1, 0), 34, 20, 38, spin=2, lo=2.5, hi=60))])
    sc.set("Directional Light", name="Sun")
    sc.set("Sun", comp("Light", kind=E("Directional"), color=rgb(1, 0.8, 0.6), intensity=1.0, shadows=E("Soft"),
                       contact_shadows=True), rot=(-20, -30, 0))
    volume(sc, profile("Dusk", tonemapping={"mode": "Agx"}, exposure={"mode": "Fixed", "compensation": 0.4},
                       bloom={"intensity": 0.7, "threshold": 1.0, "scatter": 0.7},
                       ambient_occlusion={"mode": "Cortao", "quality": "Medium", "intensity": 1.0},
                       reflections={"quality": "Medium", "intensity": 1.0, "max_roughness": 0.6},
                       vignette={"intensity": 0.22},
                       volumetric_fog={"density": 0.006, "height_falloff": 0.25, "anisotropy": 0.75, "sky_light": 0.4,
                                       "max_distance": 90.0, "tint": (1.0, 0.95, 0.9)}))
    cold = profile("Cold Booth", color_adjustments={"temperature": -45.0, "saturation": -0.35, "contrast": 0.25},
                   color_grading={"lift": (0.0, 0.02, 0.06), "gain": (0.9, 1.0, 1.15)},
                   vignette={"intensity": 0.55, "smoothness": 0.35, "color": (0.0, 0.02, 0.08)},
                   chromatic_aberration={"intensity": 0.35})

    ground = material("Asphalt", base=(0.2, 0.2, 0.21), smoothness=0.45)
    matte = material("Matte White", base=(0.88, 0.88, 0.86), smoothness=0.3)
    stone = material("Stone Warm", base=(0.72, 0.66, 0.58), smoothness=0.25)
    dark = material("Dark Wall", base=(0.07, 0.07, 0.08), smoothness=0.4)
    chrome = material("Chrome", base=(0.95, 0.95, 0.97), metallic=1.0, smoothness=0.96)
    sc.spawn("Ground", renderer("plane", ground), scale=(12, 1, 12))

    # 1. Point lights round a statue.
    st = sc.spawn("Point Lights", at=(-14, 0, 0))
    sc.spawn("Base", renderer("cube", matte), parent=st, at=(0, 0.4, 0), scale=(1.2, 0.8, 1.2))
    sc.spawn("Column", renderer("cylinder", matte), parent=st, at=(0, 1.4, 0), scale=(0.5, 0.6, 0.5))
    sc.spawn("Head", renderer("sphere", matte), parent=st, at=(0, 2.45, 0), scale=(1.0, 1.0, 1.0))
    sc.spawn("Wall", renderer("cube", matte), parent=st, at=(0, 1.5, -3.2), scale=(7, 3, 0.3))
    ring = sc.spawn("Light Ring", scripts(slot("Shared/Spin", speed=(0, 40, 0))), parent=st, at=(0, 1.7, 0))
    for i, c in enumerate([(1, 0.25, 0.2), (0.25, 1, 0.35), (0.3, 0.45, 1)]):
        a = math.radians(i * 120)
        glow = material(f"Bulb {i + 1}", base=c, emission=c, intensity=8.0)
        lp = point_light(sc, f"Point {i + 1}", (math.sin(a) * 2.4, 0, math.cos(a) * 2.4), c, intensity=9.0, rng=9.0,
                         shadows="Soft", parent=ring)
        sc.spawn("Bulb", renderer("sphere", glow, shadows=False), parent=lp, scale=(0.18, 0.18, 0.18))

    # 2. A spot light through a turning lattice: PCSS and contact shadows.
    sp = sc.spawn("Spot Station", at=(-5, 0, -10))
    sc.spawn("Floor", renderer("cube", matte), parent=sp, at=(0, 0.01, 0), scale=(5, 0.02, 5))
    for side in (-1, 1):
        sc.spawn(f"Post {'L' if side < 0 else 'R'}", renderer("cube", dark), parent=sp, at=(side * 2.8, 3.2, -2.2),
                 scale=(0.25, 6.4, 0.25))
    sc.spawn("Beam", renderer("cube", dark), parent=sp, at=(0, 6.4, -2.2), scale=(5.9, 0.25, 0.25))
    sc.spawn("Spot", comp("Light", kind=E("Spot"), color=rgb(1, 0.92, 0.8), intensity=45.0, range=14.0,
                          spot_angle=70.0, inner_spot_angle=45.0, shadows=E("Pcss"), light_size=0.3,
                          contact_shadows=True), parent=sp, at=(0, 6.2, -1.6), rot=(-80, 0, 0))
    lat = sc.spawn("Lattice", scripts(slot("Shared/Spin", speed=(0, 12, 0))), parent=sp, at=(0, 2.6, 0))
    for i in range(6):
        o = (i - 2.5) * 0.45
        sc.spawn(f"Bar X{i + 1}", renderer("cube", dark), parent=lat, at=(0, 0, o), scale=(2.6, 0.07, 0.07))
        sc.spawn(f"Bar Z{i + 1}", renderer("cube", dark), parent=lat, at=(o, 0.07, 0), scale=(0.07, 0.07, 2.6))
    sc.spawn("Ball", renderer("sphere", material("Red Paint", base=(0.75, 0.08, 0.06), smoothness=0.8)), parent=sp,
             at=(1.1, 0.5, 0.8), scale=(1, 1, 1))
    sc.spawn("Block", renderer("cube", stone), parent=sp, at=(-1.0, 0.35, 0.9), rot=(0, 25, 0), scale=(0.7, 0.7, 0.7))

    # 3. An area light: a softbox at the side of glossy things.
    ar = sc.spawn("Area Station", at=(5, 0, -10))
    sc.spawn("Floor", renderer("cube", material("Black Gloss", base=(0.03, 0.03, 0.035), smoothness=0.9)), parent=ar,
             at=(0, 0.01, 0), scale=(5, 0.02, 5))
    sc.spawn("Area Light", comp("Light", kind=E("Area"), color=rgb(1, 0.97, 0.92), intensity=6.0, range=12.0,
                                area_size=(2.4, 1.2), shadows=E("None")), parent=ar, at=(2.9, 2.2, 0), rot=(-28, 90, 0))
    sc.spawn("Softbox", renderer("cube", material("Softbox", base=(1, 1, 1), emission=(1, 0.97, 0.92), intensity=9.0),
                                 shadows=False), parent=ar, at=(2.95, 2.2, 0), rot=(-28, 90, 0), scale=(2.4, 1.2, 0.03))
    sc.spawn("Gloss Sphere", renderer("sphere", material("Black Gloss", base=(0.03, 0.03, 0.035), smoothness=0.9)),
             parent=ar, at=(-0.6, 0.7, -0.6), scale=(1.4, 1.4, 1.4))
    sc.spawn("Steel Can", renderer("cylinder", material("Brushed Steel", base=(0.8, 0.8, 0.82), metallic=1.0,
                                                        smoothness=0.75)), parent=ar, at=(0.9, 0.75, 0.6), scale=(0.8, 0.75, 0.8))
    sc.spawn("Lacquer Box", renderer("cube", material("Blue Lacquer", base=(0.08, 0.2, 0.65), smoothness=0.92)), parent=ar,
             at=(-0.9, 0.35, 1.2), rot=(0, 30, 0), scale=(0.7, 0.7, 0.7))

    # 4. Emission and bloom: neon on a dark wall, breathing.
    em = sc.spawn("Emission Station", at=(14, 0, 0))
    sc.spawn("Wall", renderer("cube", dark), parent=em, at=(0, 1.9, -1.8), scale=(7, 3.8, 0.3))
    colors = [(1.0, 0.25, 0.6), (0.2, 0.85, 1.0), (1.0, 0.7, 0.2)]
    for i, (y, w, c) in enumerate([(3.2, 5.0, colors[0]), (2.6, 3.6, colors[1]), (2.0, 4.4, colors[2]), (1.4, 2.6, colors[0])]):
        neon = material(f"Neon {i % 3}", base=c, emission=c, intensity=8.0)
        sc.spawn(f"Tube {i + 1}", renderer("cylinder", neon, shadows=False),
                 scripts(slot("Lighting/Pulse", low=2.0, high=14.0, speed=0.35 + 0.1 * i, phase=i * 0.25)),
                 parent=em, at=(0, y, -1.6), rot=(0, 0, 90), scale=(0.08, w / 2, 0.08))
    for i, c in enumerate(colors):
        x = (i - 1) * 2.0
        glow = material(f"Orb Glow {i}", base=c, emission=c, intensity=6.0)
        sc.spawn(f"Plinth {i + 1}", renderer("cube", dark), parent=em, at=(x, 0.4, 0.6), scale=(0.6, 0.8, 0.6))
        orb = sc.spawn(f"Orb {i + 1}", renderer("sphere", glow, shadows=False),
                       scripts(slot("Lighting/Pulse", low=3.0, high=10.0, speed=0.6, phase=i * 0.33),
                               slot("Shared/Spin", speed=(0, 0, 0), bob_height=0.12, bob_speed=0.4)),
                       parent=em, at=(x, 1.15, 0.6), scale=(0.5, 0.5, 0.5))
        point_light(sc, "Glow Light", (0, 0, 0), c, intensity=1.5, rng=3.5, parent=orb)
    sc.spawn("Sign", comp("Text3D", text="EMISSION", font_size=0.55, color=rgba(1, 1, 1), outline=True,
                          outline_color=rgba(0.2, 0.85, 1.0), outline_width=0.3), parent=em, at=(0, 3.4 + 0.45, -1.62))

    # 5. Reflections: a mirror pool (planar), chrome (the probe) and screen-space reflections.
    rf = sc.spawn("Reflection Station", at=(5, 0, 10))
    sc.spawn("Pool Rim", renderer("cube", stone), parent=rf, at=(0, 0.08, 0), scale=(6.6, 0.16, 4.6))
    sc.spawn("Pool", renderer("plane", material("Mirror Water", base=(0.02, 0.03, 0.04), metallic=1.0, smoothness=0.98)),
             comp("PlanarReflection", resolution=0.5, intensity=1.0, clip_offset=0.05),
             parent=rf, at=(0, 0.17, 0), scale=(0.6, 1, 0.4))
    for i, (x, z) in enumerate([(-3.8, -1.2), (3.8, 1.2), (0, -3.0)]):
        sc.spawn(f"Pedestal {i + 1}", renderer("cylinder", stone), parent=rf, at=(x, 0.4, z), scale=(0.6, 0.4, 0.6))
        sc.spawn(f"Chrome Ball {i + 1}", renderer("sphere", chrome), parent=rf, at=(x, 1.25, z), scale=(0.9, 0.9, 0.9))
    for i, c in enumerate([(0.8, 0.15, 0.1), (0.95, 0.75, 0.2), (0.15, 0.6, 0.3), (0.15, 0.35, 0.85)]):
        sc.spawn(f"Column {i + 1}", renderer("cube", material(f"Paint {i}", base=c, smoothness=0.6)), parent=rf,
                 at=(-2.4 + i * 1.6, 1.3, -4.2), scale=(0.6, 2.6, 0.6))
    sc.spawn("Probe", comp("ReflectionProbe", mode=E("Realtime"), refresh=E("OnStart"), size=(14.0, 8.0, 12.0),
                           box_projection=False, intensity=1.0), parent=rf, at=(0, 1.5, 0))

    # 6. Fog and volumes: a pergola for the sun's shafts; a local volume grading it cold.
    fg = sc.spawn("Fog Station", at=(-5, 0, 10))
    for x in (-3.5, 3.5):
        for z in (-3.5, 3.5):
            sc.spawn(f"Post {x:+.0f}{z:+.0f}", renderer("cube", stone), parent=fg, at=(x, 1.75, z), scale=(0.3, 3.5, 0.3))
    for i in range(9):
        sc.spawn(f"Slat {i + 1}", renderer("cube", stone), parent=fg, at=(0, 3.6, -3.5 + i * 0.875), scale=(7.6, 0.18, 0.22))
    sc.spawn("Bench", renderer("cube", stone), parent=fg, at=(0, 0.25, -2.4), scale=(3, 0.5, 0.8))
    sc.spawn("Statue", renderer("capsule", matte), parent=fg, at=(1.6, 1.0, 1.4), scale=(0.7, 1.0, 0.7))
    cyan = material("Neon Cyan", base=(0.2, 0.85, 1.0), emission=(0.2, 0.85, 1.0), intensity=5.0)
    for name, at, sc_ in [("Edge N", (0, 0.03, -4), (8, 0.05, 0.05)), ("Edge S", (0, 0.03, 4), (8, 0.05, 0.05)),
                          ("Edge W", (-4, 0.03, 0), (0.05, 0.05, 8)), ("Edge E", (4, 0.03, 0), (0.05, 0.05, 8))]:
        sc.spawn(name, renderer("cube", cyan, shadows=False), parent=fg, at=at, scale=sc_)
    sc.spawn("Cold Booth", comp("Volume", mode=E("Local"), profile=cold, weight=1.0, priority=1.0, shape=E("Box"),
                                size=(8.0, 5.0, 8.0), blend_distance=1.0), parent=fg, at=(0, 2.5, 0))

    # ---- The interface ----
    ui = sc.canvas("Canvas", scripts(slot("Lighting/LightingTour")))
    sc.header("3D lighting", "Lights, shadows, emission, reflections, fog and volumes.", acc)
    st_panel = sc.panel("Stations", ui, "top_left", (24, 148), (320, 500), radius=18.0)
    sc.text("Title", st_panel, "top_left", (24, 14), (280, 30), "STATIONS", font_size=17, color=acc, character_spacing=14.0)
    for i, (k, label) in enumerate([("overview", "Overview"), ("point", "Point lights"), ("spot", "Spot and PCSS"),
                                    ("area", "Area light"), ("emission", "Emission and bloom"),
                                    ("reflections", "Reflections"), ("fog", "Fog and volumes")]):
        sc.button(f"Go {k}", st_panel, "top_left", (24, 54 + i * 62), (272, 52), label, font_size=20, accent=acc,
                  slots=[slot("Shared/UiForward", handler="LightingTour", method="go", arg=k)])
    info = sc.panel("Station", ui, "bottom", (0, -24), (1000, 150), radius=18.0)
    sc.text("Station Title", info, "top_left", (28, 16), (940, 36), "", font_size=26, color=acc)
    sc.text("Station Text", info, "top_left", (28, 56), (944, 84), "", font_size=19, color=INK, wrap=True, valign="Top")

    ctl = sc.panel("Controls", ui, "top_right", (-24, 24), (456, 688), radius=18.0)
    sc.text("Title", ctl, "top_left", (24, 14), (400, 30), "CONTROLS", font_size=17, color=acc, character_spacing=14.0)
    rows = [("time", "Time of day", ("slider", 0, 1)), ("sun", "Sun", ("toggle", True)),
            ("orbit", "Lights circle", ("toggle", True)),
            ("spot_shadows", "Spot shadows", ("dropdown", ["None", "Hard", "Soft", "PCSS"], 4)),
            ("area", "Area light", ("slider", 0, 12)), ("emission", "Emission", ("slider", 0, 2)),
            ("bloom", "Bloom", ("toggle", True)), ("fog", "Volumetric fog", ("toggle", True)),
            ("distance_fog", "Distance fog", ("toggle", True)),
            ("ssr", "Screen-space refl.", ("toggle", True)), ("planar", "Planar reflection", ("toggle", True)),
            ("probes", "Reflection probes", ("toggle", True)), ("booth", "Cold booth weight", ("slider", 0, 1))]
    initial = {"time": 0.05, "area": 6.0, "emission": 1.0, "booth": 1.0}
    for i, (k, label, c) in enumerate(rows):
        control_row(sc, ctl, 56 + i * 48, k, label, c, acc, "LightingTour", initial.get(k), label_w=196)
    sc.build()


# ---- Physics -----------------------------------------------------------------------------------

def physics():
    key = "Physics"
    acc = ACCENT[key]
    bouncy = "path:Physics/Bouncy.uphysmat"
    ball = prefab("Prefabs/Ball.uprefab",
                  renderer("sphere", material("Ball Plastic", base=(1, 1, 1), smoothness=0.7)),
                  comp("RigidBody", mass=0.6, interpolate=True, continuous=True, angular_damping=0.3),
                  comp("Collider", shape=E("Sphere"), fit_to_mesh=True, material=bouncy),
                  scale=(0.45, 0.45, 0.45))
    sc = Scene(key)
    sc.lighting(sky=E("Procedural"), ambient_intensity=1.0)
    camera(sc, (12, 9, 14), fov=55.0, aa="Taa",
           extra=[scripts(slot("Shared/OrbitCamera", target=(0, 1.5, 0), distance=21, yaw=35, pitch=24, auto_spin=0,
                               min_distance=5, max_distance=45, left_drag=False))])
    sun(sc, (-48, -30, 0), intensity=1.4)
    volume(sc, profile("Daylight", tonemapping={"mode": "Agx"}, bloom={"intensity": 0.35},
                       ambient_occlusion={"mode": "Cortao", "quality": "Medium", "intensity": 1.1},
                       vignette={"intensity": 0.2}))

    grid = material("Lab Floor", base=(0.32, 0.34, 0.37), smoothness=0.35)
    wall = material("Lab Wall", base=(0.2, 0.22, 0.26), smoothness=0.3)
    steel = material("Brushed Steel", base=(0.8, 0.8, 0.82), metallic=1.0, smoothness=0.75)
    box_a = material("Crate Orange", base=(0.95, 0.5, 0.15), smoothness=0.4)
    box_b = material("Crate Cream", base=(0.9, 0.86, 0.78), smoothness=0.4)
    domino = material("Domino", base=(0.08, 0.08, 0.09), smoothness=0.8)
    sc.spawn("Ground", renderer("plane", grid), comp("Collider", size=(10.0, 0.2, 10.0), center=(0.0, -0.1, 0.0)),
             scale=(6, 1, 6))
    for name, at, size in [("Wall N", (0, 0.4, -15), (30, 0.8, 0.5)), ("Wall S", (0, 0.4, 15), (30, 0.8, 0.5)),
                           ("Wall W", (-15, 0.4, 0), (0.5, 0.8, 30)), ("Wall E", (15, 0.4, 0), (0.5, 0.8, 30))]:
        sc.spawn(name, renderer("cube", wall), comp("Collider", fit_to_mesh=True), at=at, scale=size)

    # A wall of crates, two deep: a pyramid of 6 rows.
    tower = sc.spawn("Tower", at=(0, 0, -1))
    s = 0.8
    n = 0
    for row in range(6):
        count = 6 - row
        for i in range(count):
            for d in (-1, 1):
                n += 1
                x = (i - (count - 1) / 2) * (s + 0.02)
                sc.spawn(f"Crate {n}", renderer("cube", box_a if (row + i) % 2 else box_b),
                         comp("RigidBody", mass=1.0), comp("Collider", fit_to_mesh=True),
                         parent=tower, at=(x, s / 2 + row * (s + 0.005), d * (s / 2 + 0.01)), scale=(s, s, s))

    # Dominoes along an arc: each one's right (+X) points to the next.
    doms = sc.spawn("Dominoes")
    cx, cz, r = 0.0, 6.0, 5.0
    count = 30
    for i in range(count):
        a = math.radians(200 - i * (150 / (count - 1)))
        x, z = cx + math.cos(a) * r, cz - math.sin(a) * r
        # The tangent towards the next one (angle decreasing): (sin a, cos a) in x, z.
        tx, tz = math.sin(a), math.cos(a)
        yaw = math.degrees(math.atan2(-tz, tx))
        sc.spawn(f"Domino {i + 1}", renderer("cube", domino), comp("RigidBody", mass=0.4),
                 comp("Collider", fit_to_mesh=True), parent=doms, at=(x, 0.5, z), rot=(0, yaw, 0),
                 scale=(0.14, 1.0, 0.5))

    # A wrecking ball on a chain of ball joints: the first link to the world at its top, each
    # next one (and the ball) to the one above, named by its path ("entity:Chain/Link 1").
    sc.spawn("Gantry Post A", renderer("cube", steel), comp("Collider", fit_to_mesh=True), at=(-5.5, 3.6, -3.2),
             scale=(0.3, 7.2, 0.3))
    sc.spawn("Gantry Post B", renderer("cube", steel), comp("Collider", fit_to_mesh=True), at=(-5.5, 3.6, 1.2),
             scale=(0.3, 7.2, 0.3))
    sc.spawn("Gantry Beam", renderer("cube", steel), comp("Collider", fit_to_mesh=True), at=(-5.5, 7.3, -1.0),
             scale=(0.3, 0.3, 4.7))
    chain = sc.spawn("Chain", at=(-5.5, 0, -1.0))
    half = 0.3

    # Anchors are in each body's own space, scaled with it (a link is 0.3 high, the ball 1.3):
    # half a link above and below is 0.3 m in the world.
    def link_joint(i, height=0.3):
        if i == 0:
            return comp("Joint", kind=E("Ball"), anchor=(0.0, half / height, 0.0),
                        connected_anchor=(-5.5, 6.85 + half, -1.0))
        return comp("Joint", kind=E("Ball"), connected=f"entity:Chain/Link {i}", anchor=(0.0, half / height, 0.0),
                    connected_anchor=(0.0, -half / 0.3, 0.0))
    for i in range(8):
        sc.spawn(f"Link {i + 1}", renderer("capsule", steel), comp("RigidBody", mass=0.5, angular_damping=0.2),
                 comp("Collider", shape=E("Capsule"), fit_to_mesh=True), link_joint(i), parent=chain,
                 at=(0, 6.85 - i * 0.6, 0), scale=(0.16, 0.3, 0.16))
    sc.spawn("Wrecking Ball", renderer("sphere", material("Dark Iron", base=(0.12, 0.12, 0.13), metallic=1.0,
                                                          smoothness=0.55)),
             comp("RigidBody", mass=30.0, continuous=True), comp("Collider", shape=E("Sphere"), fit_to_mesh=True),
             link_joint(8, 1.3), parent=chain, at=(0, 6.85 - 8 * 0.6 - 0.25, 0), scale=(1.3, 1.3, 1.3))

    # A see-saw: a plank on a hinge (to the world) over a wedge.
    sc.spawn("Wedge", renderer("cube", wall), comp("Collider", fit_to_mesh=True), at=(7, 0.35, 4), rot=(0, 0, 45),
             scale=(0.7, 0.7, 1.0))
    sc.spawn("Plank", renderer("cube", material("Wood", base=(0.6, 0.42, 0.25), smoothness=0.35)),
             comp("RigidBody", mass=3.0), comp("Collider", fit_to_mesh=True),
             comp("Joint", kind=E("Hinge"), axis=(0.0, 0.0, 1.0), anchor=(0.0, 0.0, 0.0),
                  connected_anchor=(7.0, 0.9, 4.0)), at=(7, 0.9, 4), scale=(5, 0.15, 0.9))
    sc.spawn("Weight", renderer("cube", steel), comp("RigidBody", mass=4.0), comp("Collider", fit_to_mesh=True),
             at=(5.2, 1.4, 4), scale=(0.6, 0.6, 0.6))
    # Bouncy balls on the other side of the room (the Bouncy physics material).
    for i in range(5):
        sc.spawn(f"Bouncy {i + 1}", renderer("sphere", material(f"Rubber {i}", base=[(0.95, 0.3, 0.25), (1.0, 0.75, 0.2),
                                                                                    (0.35, 0.85, 0.45), (0.3, 0.6, 1.0),
                                                                                    (0.75, 0.45, 1.0)][i], smoothness=0.6)),
                 comp("RigidBody", mass=0.5), comp("Collider", shape=E("Sphere"), fit_to_mesh=True, material=bouncy),
                 at=(9 + (i % 2) * 0.3, 2 + i * 1.6, -6 + i * 0.8), scale=(0.7, 0.7, 0.7))

    sc.spawn("Blast", comp("ParticleSystem", play_on_start=False, looping=False, rate=0.0, max_particles=256,
                           shape=E("Sphere"), radius=0.5, lifetime_min=0.3, lifetime_max=0.9, speed_min=6.0,
                           speed_max=16.0, size_min=0.08, size_max=0.2, end_size=0.2, color=rgb(1, 0.85, 0.5),
                           end_color=rgb(1, 0.35, 0.1), opacity=1.0, end_opacity=0.0, intensity=6.0, gravity=0.6,
                           drag=1.5, blend=E("Additive"), render=E("Stretched"), stretch=0.06), at=(0, 1, -1))

    # ---- The interface ----
    ui = sc.canvas("Canvas", scripts(slot("Physics/PhysicsLab", ball=ball)))
    sc.header("Physics", "Bodies, joints and materials, pushed by a script.", acc)
    stats = sc.panel("Stats Panel", ui, "top_left", (24, 148), (760, 64), radius=16.0)
    sc.text("Stats", stats, "stretch", (0, 0), (-48, 0), "…", font_size=21)
    sc.text("Hint", ui, "bottom_left", (32, -30), (900, 30), "Click to throw a ball  ·  right-drag to orbit  ·  wheel to zoom",
            font_size=19, color=INK, alpha=0.85, extra=[effects(shadow=True, shadow_color=rgba(0, 0, 0, 0.6),
                                                                 shadow_offset=(0.0, 2.0), shadow_softness=4.0)])
    p = sc.panel("Experiments", ui, "top_right", (-24, 24), (456, 560), radius=18.0)
    sc.text("Title", p, "top_left", (24, 14), (400, 30), "EXPERIMENTS", font_size=17, color=acc, character_spacing=14.0)
    for i, (m, label) in enumerate([("rain", "Rain forty balls"), ("explode", "Blow the crates up"),
                                    ("swing", "Swing the wrecking ball"), ("dominoes", "Tip the first domino"),
                                    ("reset", "Start again")]):
        sc.button(f"Do {m}", p, "top_left", (24, 54 + i * 60), (408, 50), label, font_size=20, accent=acc,
                  slots=[slot("Shared/UiForward", handler="PhysicsLab", method=m)])
    control_row(sc, p, 372, "slow", "Slow motion", ("toggle", False), acc, "PhysicsLab", label_w=196)
    control_row(sc, p, 420, "gravity", "Gravity", ("slider", 0, 20), acc, "PhysicsLab", 9.81, label_w=150)
    control_row(sc, p, 468, "speed", "Throw speed", ("slider", 5, 50), acc, "PhysicsLab", 22, label_w=150)
    sc.build()


# ---- Particles ---------------------------------------------------------------------------------

def life_colors(*keys):
    """A particle's colour over its life: (time, (r, g, b), opacity) keys."""
    return [{"time": float(t), "color": rgb(*c), "opacity": float(o)} for t, c, o in keys]


def life_sizes(*keys):
    return [{"time": float(t), "value": float(v)} for t, v in keys]


def particles(**fields) -> str:
    for k in ("noise", "collision", "trails", "sub_emitter"):
        if k in fields and isinstance(fields[k], dict):
            fields[k] = {"enabled": True, **fields[k]}
    return comp("ParticleSystem", **fields)


def particles_scene():
    key = "Particles"
    acc = ACCENT[key]
    sc = Scene(key)
    sc.lighting(sky=E("Gradient"), gradient_top=rgb(0.01, 0.015, 0.04), gradient_horizon=rgb(0.06, 0.05, 0.1),
                gradient_bottom=rgb(0.01, 0.01, 0.02), ambient_intensity=0.5)
    camera(sc, (0, 5, 16), fov=55.0, aa="Taa", extra=[scripts(orbit((0, 2.2, -2), 17, 0, 12, spin=3, lo=5, hi=35))])
    sun(sc, (-40, 150, 0), color=(0.5, 0.6, 1.0), intensity=0.25)
    volume(sc, profile("Night", tonemapping={"mode": "Agx"}, bloom={"intensity": 0.9, "threshold": 0.9, "scatter": 0.75},
                       ambient_occlusion={"mode": "Cortao", "quality": "Medium"}, vignette={"intensity": 0.35}))
    ground = material("Night Ground", base=(0.12, 0.12, 0.14), smoothness=0.55)
    stone = material("Stone Warm", base=(0.72, 0.66, 0.58), smoothness=0.25)
    wood = material("Charred Wood", base=(0.12, 0.08, 0.06), smoothness=0.2)
    steel = material("Brushed Steel", base=(0.8, 0.8, 0.82), metallic=1.0, smoothness=0.75)
    sc.spawn("Ground", renderer("plane", ground), scale=(8, 1, 8))

    # The campfire: flames, smoke and embers, and a light that flickers with them.
    fire = sc.spawn("Campfire", at=(0, 0, 0))
    for i in range(5):
        sc.spawn(f"Log {i + 1}", renderer("cylinder", wood), parent=fire, at=(0, 0.15, 0), rot=(90, i * 72, 0),
                 scale=(0.18, 0.6, 0.18))
    for i in range(10):
        a = math.radians(i * 36)
        sc.spawn(f"Stone {i + 1}", renderer("sphere", stone), parent=fire, at=(math.cos(a) * 0.95, 0.1, math.sin(a) * 0.95),
                 scale=(0.38, 0.25, 0.32))
    sc.spawn("Flames", particles(rate=70.0, max_particles=400, shape=E("Cone"), radius=0.35, angle=8.0,
                                 lifetime_min=0.5, lifetime_max=1.0, speed_min=1.0, speed_max=2.0, size_min=0.5, size_max=0.85,
                                 size_over_life=life_sizes((0, 0.6), (0.25, 1.0), (1, 0.15)),
                                 color_over_life=life_colors((0, (1, 0.95, 0.75), 0.0), (0.12, (1, 0.8, 0.35), 1.0),
                                                             (0.5, (1, 0.4, 0.1), 0.8), (1, (0.6, 0.1, 0.05), 0.0)),
                                 intensity=5.0, gravity=-0.25, spin_min=-90.0, spin_max=90.0, blend=E("Additive"),
                                 noise={"strength": 1.2, "frequency": 1.5, "scroll_speed": 1.0}),
             parent=fire, at=(0, 0.25, 0), rot=(90, 0, 0))
    sc.spawn("Smoke", particles(rate=14.0, max_particles=200, shape=E("Cone"), radius=0.3, angle=10.0,
                                lifetime_min=3.0, lifetime_max=4.5, speed_min=0.8, speed_max=1.3, size_min=0.5, size_max=0.8,
                                end_size=4.0, color=rgb(0.25, 0.24, 0.26), end_color=rgb(0.12, 0.12, 0.14),
                                opacity=0.35, end_opacity=0.0, gravity=-0.06, spin_min=-30.0, spin_max=30.0,
                                noise={"strength": 0.8, "frequency": 0.5, "scroll_speed": 0.4}),
             parent=fire, at=(0, 1.2, 0), rot=(90, 0, 0))
    sc.spawn("Embers", particles(rate=18.0, max_particles=200, shape=E("Cone"), radius=0.4, angle=20.0,
                                 lifetime_min=1.5, lifetime_max=3.0, speed_min=1.0, speed_max=3.0, size_min=0.03,
                                 size_max=0.06, end_size=0.5, color=rgb(1, 0.6, 0.2), end_color=rgb(1, 0.25, 0.05),
                                 opacity=1.0, end_opacity=0.0, intensity=8.0, gravity=-0.12, blend=E("Additive"),
                                 render=E("Stretched"), stretch=0.04,
                                 noise={"strength": 2.4, "frequency": 0.8, "scroll_speed": 0.6}),
             parent=fire, at=(0, 0.3, 0), rot=(90, 0, 0))
    point_light(sc, "Fire Light", (0, 1.0, 0), (1, 0.55, 0.2), intensity=4.0, rng=10.0, shadows="Soft", parent=fire)

    # A fountain: water bouncing off what the camera sees, splashing where it lands.
    fnt = sc.spawn("Fountain", at=(-7, 0, -3))
    sc.spawn("Basin", renderer("cylinder", stone), parent=fnt, at=(0, 0.25, 0), scale=(3.2, 0.25, 3.2))
    sc.spawn("Water", renderer("cylinder", material("Water", base=(0.05, 0.15, 0.25), smoothness=0.95)), parent=fnt,
             at=(0, 0.3, 0), scale=(2.9, 0.22, 2.9))
    sc.spawn("Spout", renderer("cylinder", stone), parent=fnt, at=(0, 0.8, 0), scale=(0.3, 0.6, 0.3))
    jet = sc.spawn("Jet", particles(rate=160.0, max_particles=2000, shape=E("Cone"), radius=0.06, angle=7.0,
                                    lifetime_min=1.6, lifetime_max=2.0, speed_min=6.5, speed_max=7.5, size_min=0.06,
                                    size_max=0.1, end_size=0.6, color=rgb(0.6, 0.85, 1.0), end_color=rgb(0.8, 0.95, 1),
                                    opacity=0.9, end_opacity=0.3, intensity=2.0, gravity=1.0, blend=E("Additive"),
                                    render=E("Stretched"), stretch=0.03,
                                    collision={"bounce": 0.15, "dampen": 0.6, "lifetime_loss": 0.6},
                                    sub_emitter={"on": E("Collision"), "count": 2}),
                   parent=fnt, at=(0, 1.45, 0), rot=(90, 0, 0))
    sc.spawn("Splash", particles(play_on_start=False, rate=0.0, max_particles=2000, shape=E("Hemisphere"), radius=0.05,
                                 lifetime_min=0.3, lifetime_max=0.6, speed_min=0.6, speed_max=1.6, size_min=0.04,
                                 size_max=0.07, end_size=0.3, color=rgb(0.75, 0.9, 1.0), opacity=0.8, end_opacity=0.0,
                                 intensity=1.5, gravity=1.0, blend=E("Additive")), parent=jet)

    # Fireworks: rockets (one particle each, launched by the script) with trails, bursting
    # through their sub-emitter where they die.
    fw = sc.spawn("Fireworks", at=(7, 0.3, -9))
    sc.spawn("Launcher", renderer("cube", steel), parent=fw, at=(0, -0.05, 0), scale=(1.2, 0.5, 1.2))
    for name, c in [("Rose", (1.0, 0.35, 0.6)), ("Ice", (0.35, 0.8, 1.0)), ("Gold", (1.0, 0.75, 0.3))]:
        r = sc.spawn(f"Rocket {name}", particles(play_on_start=False, rate=0.0, max_particles=32, shape=E("Point"),
                                                 lifetime_min=1.1, lifetime_max=1.4, speed_min=0.0, speed_max=0.0,
                                                 size_min=0.12, size_max=0.12, end_size=0.5, color=rgb(1, 0.9, 0.7),
                                                 end_color=rgb(*c), opacity=1.0, end_opacity=1.0, intensity=6.0,
                                                 gravity=0.6, blend=E("Additive"),
                                                 trails={"length": 0.35, "width": 0.6, "points": 12},
                                                 sub_emitter={"on": E("Death"), "count": 140}),
                     parent=fw, at=(0, 0.3, 0))
        sc.spawn("Burst", particles(play_on_start=False, rate=0.0, max_particles=4000, shape=E("Sphere"), radius=0.1,
                                    lifetime_min=1.2, lifetime_max=2.0, speed_min=5.0, speed_max=8.0, size_min=0.1,
                                    size_max=0.16, end_size=0.3,
                                    color_over_life=life_colors((0, (1, 1, 1), 1.0), (0.15, c, 1.0), (1, c, 0.0)),
                                    intensity=8.0, gravity=0.35, drag=1.6, blend=E("Additive"),
                                    trails={"length": 0.25, "width": 0.5, "points": 8}), parent=r)

    # A portal: an emitter circling fast, its particles staying where they're born.
    portal = sc.spawn("Portal", at=(-3, 2.4, -9))
    sc.spawn("Ring", renderer("cylinder", steel), parent=portal, rot=(90, 0, 0), scale=(3.4, 0.05, 3.4))
    for i, (c, speed) in enumerate([((0.6, 0.4, 1.0), 220), ((0.3, 0.9, 1.0), -160)]):
        spin = sc.spawn(f"Spinner {i + 1}", scripts(slot("Shared/Spin", speed=(0, 0, speed))), parent=portal)
        sc.spawn(f"Wisp {i + 1}", particles(rate=260.0, max_particles=3000, shape=E("Point"), lifetime_min=0.8,
                                           lifetime_max=1.4, speed_min=0.05, speed_max=0.3, size_min=0.08, size_max=0.16,
                                           end_size=0.0, color=rgb(*c), end_color=rgb(1, 1, 1), opacity=1.0,
                                           end_opacity=0.0, intensity=5.0, blend=E("Additive"), world_space=True,
                                           noise={"strength": 0.6, "frequency": 2.0, "scroll_speed": 1.0}),
                 parent=spin, at=(1.45 - i * 0.25, 0, 0))
    point_light(sc, "Portal Light", (0, 0, 0.5), (0.5, 0.5, 1.0), intensity=3.0, rng=6.0, parent=portal)

    # A grinder: sparks off a spinning disc, stretched along their way, bouncing on the floor.
    gr = sc.spawn("Grinder", at=(6, 0, 2))
    sc.spawn("Bench", renderer("cube", steel), parent=gr, at=(0, 0.45, 0), scale=(1.2, 0.9, 0.8))
    sc.spawn("Disc", renderer("cylinder", material("Dark Iron", base=(0.12, 0.12, 0.13), metallic=1.0, smoothness=0.55)),
             scripts(slot("Shared/Spin", speed=(0, 900, 0))), parent=gr, at=(0.2, 1.25, 0), rot=(0, 0, 90),
             scale=(0.7, 0.04, 0.7))
    sc.spawn("Sparks", particles(rate=90.0, max_particles=1500, shape=E("Cone"), radius=0.02, angle=18.0,
                                 lifetime_min=0.5, lifetime_max=1.2, speed_min=4.0, speed_max=8.0, size_min=0.03,
                                 size_max=0.05, end_size=0.4, color=rgb(1, 0.85, 0.5), end_color=rgb(1, 0.3, 0.05),
                                 opacity=1.0, end_opacity=0.0, intensity=10.0, gravity=1.0, blend=E("Additive"),
                                 render=E("Stretched"), stretch=0.05,
                                 collision={"bounce": 0.35, "dampen": 0.3, "lifetime_loss": 0.2}),
             parent=gr, at=(-0.15, 1.05, 0), rot=(-15, -90, 0))
    point_light(sc, "Spark Light", (-0.6, 1.0, 0), (1, 0.6, 0.25), intensity=2.0, rng=4.0, parent=gr)

    # Dust in the air everywhere: slow, soft, drifting.
    sc.spawn("Dust", comp("Transform"), at=(0, 3, -2))
    sc.spawn("Motes", particles(rate=40.0, max_particles=600, shape=E("Box"), box_size=(26.0, 6.0, 20.0),
                                lifetime_min=6.0, lifetime_max=10.0, speed_min=0.0, speed_max=0.1, size_min=0.03,
                                size_max=0.06, end_size=1.0, color=rgb(0.8, 0.85, 1.0), opacity=0.5, end_opacity=0.0,
                                intensity=1.5, blend=E("Additive"),
                                noise={"strength": 0.25, "frequency": 0.3, "scroll_speed": 0.2}), parent="Dust")

    # ---- The interface ----
    ui = sc.canvas("Canvas", scripts(slot("Particles/ParticleLab")))
    sc.header("Particles", "GPU particles: noise, collisions, trails, sub-emitters.", acc)
    stats = sc.panel("Stats Panel", ui, "top_left", (24, 148), (760, 64), radius=16.0)
    sc.text("Stats", stats, "stretch", (0, 0), (-48, 0), "…", font_size=21)
    p = sc.panel("Effects", ui, "top_right", (-24, 24), (456, 600), radius=18.0)
    sc.text("Title", p, "top_left", (24, 14), (400, 30), "EFFECTS", font_size=17, color=acc, character_spacing=14.0)
    for i, (g, label) in enumerate([("Campfire", "Campfire (flames, smoke, embers)"), ("Fountain", "Fountain (collisions)"),
                                    ("Fireworks", "Fireworks (trails, sub-emitters)"), ("Portal", "Portal (world space)"),
                                    ("Grinder", "Grinder sparks (stretched)"), ("Dust", "Dust in the air")]):
        sc.toggle(g, p, "top_left", (24, 56 + i * 44), (408, 34), label, True, accent=acc, font_size=19,
                  slots=[slot("Shared/UiForward", handler="ParticleLab", method="toggle", arg=g)])
    sc.toggle("Pause", p, "top_left", (24, 330), (408, 34), "Pause them all (time stands still)", False, accent=acc,
              font_size=19, slots=[slot("Shared/UiForward", handler="ParticleLab", method="toggle", arg="pause")])
    control_row(sc, p, 380, "noise", "Fire's swirl", ("slider", 0, 3), acc, "ParticleLab", 1.2)
    sc.button("Launch", p, "top_left", (24, 440), (408, 50), "Launch a rocket", font_size=20, accent=acc,
              slots=[slot("Shared/UiForward", handler="ParticleLab", method="launch")])
    sc.button("Shower", p, "top_left", (24, 500), (408, 50), "A shower of sparks (emit 150)", font_size=20, accent=acc,
              slots=[slot("Shared/UiForward", handler="ParticleLab", method="sparks")])
    sc.text("Hint", ui, "bottom_left", (32, -30), (900, 30), "Drag to orbit  ·  wheel to zoom", font_size=19, color=DIM)
    sc.build()


# ---- Telemetry ---------------------------------------------------------------------------------

def telemetry():
    key = "Telemetry"
    acc = ACCENT[key]
    sc = Scene(key)
    sc.lighting(sky=E("Gradient"), gradient_top=rgb(0.02, 0.02, 0.035), gradient_horizon=rgb(0.05, 0.05, 0.08),
                gradient_bottom=rgb(0.01, 0.01, 0.015), ambient_intensity=0.6, reflection_intensity=1.0)
    camera(sc, (0, 2, 8), fov=40.0, aa="Taa",
           extra=[scripts(orbit((0, 0.6, 0), 9.5, 35, 9, spin=0, lo=5, hi=16))])
    sc.set("Directional Light", active=False)
    volume(sc, profile("Studio", tonemapping={"mode": "Agx"}, bloom={"intensity": 0.6, "threshold": 1.0},
                       ambient_occlusion={"mode": "Cortao", "quality": "High"},
                       reflections={"quality": "High", "intensity": 1.0}, vignette={"intensity": 0.4}))
    floor = material("Studio Floor", base=(0.03, 0.03, 0.035), smoothness=0.85)
    paint = material("Car Paint", base=(0.35, 0.22, 0.85), metallic=0.6, smoothness=0.88)
    carbon = material("Carbon", base=(0.05, 0.05, 0.06), smoothness=0.6)
    glass = material("Tinted Glass", base=(0.02, 0.02, 0.03), smoothness=0.98)
    tyre = material("Tyre", base=(0.04, 0.04, 0.045), smoothness=0.25)
    rim = material("Brushed Steel", base=(0.8, 0.8, 0.82), metallic=1.0, smoothness=0.75)
    lamp = material("Head Lamp", base=(1, 1, 1), emission=(1, 0.95, 0.85), intensity=12.0)
    tail = material("Tail Lamp", base=(1, 0.1, 0.1), emission=(1, 0.1, 0.08), intensity=10.0)
    strip = material("Neon Violet", base=acc, emission=acc, intensity=8.0)
    sc.spawn("Floor", renderer("plane", floor), scale=(6, 1, 6))
    tt = sc.spawn("Turntable", renderer("cylinder", material("Dark Iron", base=(0.12, 0.12, 0.13), metallic=1.0,
                                                             smoothness=0.55)),
                  scripts(slot("Shared/Spin", speed=(0, 12, 0))), at=(0, 0.05, 0), scale=(6, 0.05, 6))
    sc.spawn("Ring", renderer("cylinder", strip, shadows=False), at=(0, 0.02, 0), scale=(6.3, 0.02, 6.3))
    # The car, made of the built-in shapes, on the turntable (a child: it turns with it). The
    # turntable's scale is undone on the car's root.
    # Its engine heard (Engine.usynth, its revs and throttle set by Telemetry.luau).
    car = sc.spawn("Car", comp("AudioSource", clip="path:Audio/Engine.usynth", looping=True, play_on_start=True,
                               volume=0.55, spatial=False),
                   parent=tt, at=(0, 1.0, 0), scale=(1 / 6, 1 / 0.05, 1 / 6))
    sc.spawn("Body", renderer("cube", paint), parent=car, at=(0, 0.55, 0), scale=(1.95, 0.55, 4.4))
    sc.spawn("Nose", renderer("cube", paint), parent=car, at=(0, 0.42, 2.25), rot=(12, 0, 0), scale=(1.85, 0.3, 0.6))
    sc.spawn("Cabin", renderer("cube", glass), parent=car, at=(0, 1.02, -0.25), rot=(-4, 0, 0), scale=(1.55, 0.5, 1.9))
    sc.spawn("Splitter", renderer("cube", carbon), parent=car, at=(0, 0.2, 2.35), scale=(2.0, 0.05, 0.5))
    sc.spawn("Wing", renderer("cube", carbon), parent=car, at=(0, 1.25, -2.05), scale=(2.0, 0.06, 0.45))
    for side in (-1, 1):
        sc.spawn(f"Wing Post {side:+d}", renderer("cube", carbon), parent=car, at=(side * 0.6, 1.0, -2.05),
                 scale=(0.06, 0.45, 0.2))
        sc.spawn(f"Head Lamp {side:+d}", renderer("cube", lamp, shadows=False), parent=car, at=(side * 0.68, 0.6, 2.21),
                 scale=(0.42, 0.08, 0.04))
        sc.spawn(f"Tail Lamp {side:+d}", renderer("cube", tail, shadows=False), parent=car, at=(side * 0.6, 0.7, -2.21),
                 scale=(0.6, 0.07, 0.04))
        for end, z in (("Front", 1.42), ("Rear", -1.42)):
            w = sc.spawn(f"Wheel {end} {side:+d}", scripts(slot("Shared/Spin", speed=(-600, 0, 0))), parent=car,
                         at=(side * 0.98, 0.36, z))
            sc.spawn("Tyre", renderer("cylinder", tyre), parent=w, rot=(0, 0, 90), scale=(0.72, 0.16, 0.72))
            sc.spawn("Rim", renderer("cylinder", rim), parent=w, at=(side * 0.02, 0, 0), rot=(0, 0, 90),
                     scale=(0.5, 0.15, 0.5))
            sc.spawn("Spoke", renderer("cube", carbon), parent=w, at=(side * 0.17, 0, 0), scale=(0.02, 0.42, 0.08))
    for i, (x, z, c) in enumerate([(-5, 3, (0.7, 0.75, 1.0)), (5, 3, (1.0, 0.85, 0.75)), (0, -6, acc)]):
        sc.spawn(f"Studio Light {i + 1}", comp("Light", kind=E("Spot"), color=rgb(*c), intensity=60.0, range=16.0,
                                               spot_angle=50.0, inner_spot_angle=30.0, shadows=E("Soft")),
                 at=(x, 6, z), rot=(-math.degrees(math.atan2(6, math.hypot(x, z))), math.degrees(math.atan2(x, z)), 0))
    sc.spawn("Softbox Light", comp("Light", kind=E("Area"), color=rgb(1, 1, 1), intensity=3.0, range=12.0,
                                   area_size=(5.0, 2.0)), at=(0, 4.5, 0), rot=(-90, 0, 0))
    sc.spawn("Softbox", renderer("cube", material("Softbox", base=(1, 1, 1), emission=(1, 0.97, 0.92), intensity=9.0),
                                 shadows=False), at=(0, 4.52, 0), scale=(5.0, 0.03, 2.0))

    ui = sc.canvas("Canvas", scripts(slot("Telemetry/Telemetry", accent=Col(*acc))))
    sc.header("Telemetry", "A dashboard built at run time from UI.* functions.", acc)
    sc.build()


# ---- Splines -----------------------------------------------------------------------------------

def track_points(n=18, scale=1.0, offset=0.0, lift=0.0):
    """The circuit: a loop with three lobes, rising and falling; each point banked by how much
    the road turns there. `offset` moves it sideways (meters, outwards), `lift` up."""
    def at(t):
        r = 42 + 11 * math.sin(3 * t)
        return (r * math.cos(t) * scale, 2.6 + 2.4 * math.sin(2 * t + 0.6) + lift, r * math.sin(t) * 0.72 * scale)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        p0, p1, p2 = at(t - 0.05), at(t), at(t + 0.05)
        tx, tz = p2[0] - p0[0], p2[2] - p0[2]
        ln = math.hypot(tx, tz)
        tx, tz = tx / ln, tz / ln
        # Outwards: the tangent turned right (the loop runs anticlockwise seen from above).
        nx, nz = tz, -tx
        # Turning: the heading's change between the two halves.
        h0 = math.atan2(p1[2] - p0[2], p1[0] - p0[0])
        h1 = math.atan2(p2[2] - p1[2], p2[0] - p1[0])
        turn = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
        tilt = max(-14.0, min(14.0, -turn * 900))
        pts.append({"position": (p1[0] + nx * offset, p1[1], p1[2] + nz * offset), "tilt": round(tilt, 2), "width": 1.0})
    return pts


def splines():
    key = "Splines"
    acc = ACCENT[key]
    sc = Scene(key)
    sc.lighting(sky=E("Gradient"), gradient_top=rgb(0.01, 0.015, 0.04), gradient_horizon=rgb(0.08, 0.06, 0.14),
                gradient_bottom=rgb(0.01, 0.01, 0.02), ambient_intensity=0.6,
                fog=True, fog_mode=E("Exponential"), fog_density=0.008, fog_color=rgb(0.06, 0.05, 0.1))
    camera(sc, (0, 60, 90), fov=55.0, aa="Taa", extra=[scripts(orbit((0, 2, 0), 95, 15, 32, spin=3, lo=20, hi=160))])
    sun(sc, (-35, 160, 0), color=(0.55, 0.6, 1.0), intensity=0.3)
    volume(sc, profile("City Night", tonemapping={"mode": "Agx"}, bloom={"intensity": 0.9, "threshold": 0.9, "scatter": 0.75},
                       ambient_occlusion={"mode": "Cortao", "quality": "Medium"}, vignette={"intensity": 0.35},
                       motion_blur={"intensity": 0.35}))
    sc.spawn("Ground", renderer("plane", material("Night Ground", base=(0.12, 0.12, 0.14), smoothness=0.55)),
             scale=(30, 1, 30))
    asphalt = material("Road Asphalt", base=(0.09, 0.09, 0.1), smoothness=0.55)
    neon_a = material("Neon Cyan", base=(0.2, 0.85, 1.0), emission=(0.2, 0.85, 1.0), intensity=5.0)
    neon_b = material("Neon Rose", base=(1.0, 0.35, 0.65), emission=(1.0, 0.35, 0.65), intensity=3.0)
    concrete = material("Concrete", base=(0.5, 0.5, 0.48), smoothness=0.3)
    pts = track_points()
    sc.spawn("Track", comp("Spline", points=pts, closed=True, mode=E("Smooth")),
             comp("SplineMesh", shape=E("Road"), width=10.0, resolution=1.0, uv_length=10.0),
             renderer("cube", asphalt))
    # Glowing barriers either side: a mesh (a cube) repeated along offset splines.
    for name, off, mat in (("Barrier Out", 5.6, neon_a), ("Barrier In", -5.6, neon_b)):
        sc.spawn(name, comp("Spline", points=[dict(p, width=0.25) for p in track_points(offset=off, lift=0.35)],
                            closed=True, mode=E("Smooth")),
                 comp("SplineMesh", shape=E("Mesh"), mesh="builtin:cube", spacing=1.2, stretch=True),
                 renderer("cube", mat, shadows=False), scale=(1, 0.3, 1))
    # Pillars under the road where it's high.
    for i, p in enumerate(pts):
        x, y, z = p["position"]
        if y > 2.0:
            sc.spawn(f"Pillar {i + 1}", renderer("cylinder", concrete), at=(x, (y - 0.2) / 2, z),
                     scale=(1.2, (y - 0.2) / 2, 1.2))
    # The camera's rail: a second, higher spline round the outside.
    sc.spawn("Camera Rail", comp("Spline", points=track_points(n=12, scale=1.25, lift=16.0), closed=True,
                                 mode=E("Smooth")))
    # A skyline: dark towers with a lit band at the top.
    import random
    rnd = random.Random(7)
    city = sc.spawn("City")
    for i in range(36):
        a = 2 * math.pi * i / 36 + rnd.uniform(-0.05, 0.05)
        r = rnd.uniform(95, 135)
        h = rnd.uniform(10, 45)
        x, z = math.cos(a) * r, math.sin(a) * r * 0.8
        w = rnd.uniform(6, 12)
        sc.spawn(f"Tower {i + 1}", renderer("cube", material("Tower", base=(0.07, 0.07, 0.09), smoothness=0.6)),
                 parent=city, at=(x, h / 2, z), rot=(0, rnd.uniform(0, 90), 0), scale=(w, h, w))
        sc.spawn(f"Band {i + 1}", renderer("cube", neon_a if i % 3 else neon_b, shadows=False), parent=city,
                 at=(x, h - 1.2, z), rot=(0, 0, 0), scale=(w * 0.2, 0.25, w * 0.2))

    # The cars: a body, its lamps, and a trail of light. More are cloned from the panel.
    paint = material("Car Paint Gloss", base=(1, 1, 1), metallic=0.5, smoothness=0.85)
    lamp = material("Head Lamp", base=(1, 1, 1), emission=(1, 0.95, 0.85), intensity=12.0)
    tail = material("Tail Lamp", base=(1, 0.1, 0.1), emission=(1, 0.1, 0.08), intensity=10.0)
    cars = [((0.3, 0.88, 0.9), 0, 24, -2.6), ((1.0, 0.4, 0.7), 60, 21, 0.0), ((1.0, 0.75, 0.3), 140, 27, 2.6),
            ((0.55, 0.5, 1.0), 220, 19, 0.0), ((0.45, 0.95, 0.5), 300, 23, -2.6)]
    for i, (c, start, speed, lane) in enumerate(cars):
        car = sc.spawn(f"Car {i + 1}", scripts(slot("Splines/SplineFollower", track="Track", speed=speed, start_at=start,
                                                     lane=lane)))
        sc.spawn("Body", renderer("cube", paint, color=c), parent=car, at=(0, 0.35, 0), scale=(1.8, 0.6, 4.0))
        sc.spawn("Cabin", renderer("cube", material("Tinted Glass", base=(0.02, 0.02, 0.03), smoothness=0.98)),
                 parent=car, at=(0, 0.8, 0.3), scale=(1.5, 0.45, 1.8))
        for side in (-1, 1):
            sc.spawn(f"Head {side:+d}", renderer("cube", lamp, shadows=False), parent=car, at=(side * 0.6, 0.4, -2.01),
                     scale=(0.4, 0.12, 0.04))
            sc.spawn(f"Tail {side:+d}", renderer("cube", tail, shadows=False), parent=car, at=(side * 0.6, 0.45, 2.01),
                     scale=(0.4, 0.1, 0.04))
        sc.spawn("Trail", comp("TrailRenderer", time=1.6, min_vertex_distance=0.4, width=0.7,
                               width_curve=curve((0, 1), (1, 0)),
                               color=gradient((0, c, 0.95), (0.5, c, 0.5), (1, c, 0.0)), intensity=4.0,
                               emitting=True),
                 parent=car, at=(0, 0.45, 2.2))

    # ---- The interface ----
    ui = sc.canvas("Canvas", scripts(slot("Splines/SplineShow")))
    sc.header("Splines", "A road laid along a spline; cars and cameras follow it.", acc)
    info = sc.panel("Info Panel", ui, "top_left", (24, 148), (760, 64), radius=16.0)
    sc.text("Info", info, "stretch", (0, 0), (-48, 0), "", font_size=21)
    p = sc.panel("Show", ui, "top_right", (-24, 24), (456, 300), radius=18.0)
    sc.text("Title", p, "top_left", (24, 14), (400, 30), "CIRCUIT", font_size=17, color=acc, character_spacing=14.0)
    control_row(sc, p, 56, "camera", "Camera", ("dropdown", ["Orbit", "Chase the lead car", "Rail (a spline)", "On board"]),
                acc, "SplineShow")
    control_row(sc, p, 104, "speed", "Speed", ("slider", 0.2, 2.5), acc, "SplineShow", 1.0)
    control_row(sc, p, 152, "trails", "Light trails", ("toggle", True), acc, "SplineShow", label_w=196)
    sc.button("Add Car", p, "top_left", (24, 214), (408, 50), "Add a car (a clone of the first)", font_size=20,
              accent=acc, slots=[slot("Shared/UiForward", handler="SplineShow", method="add_car")])
    sc.text("Hint", ui, "bottom_left", (32, -30), (900, 30), "Drag to orbit  ·  wheel to zoom", font_size=19, color=DIM)
    sc.build()


SCENES = {"Menu": menu, "GraphicsSettings": graphics_settings, "Synthesizer": synthesizer, "Lighting": lighting,
          "Physics": physics, "Particles": particles_scene,
          "Telemetry": telemetry, "Splines": splines}


def main(names: list[str]):
    for n in names or list(SCENES):
        if n not in SCENES:
            raise SystemExit(f"no scene called {n}: {', '.join(SCENES)}")
        SCENES[n]()


if __name__ == "__main__":
    main(sys.argv[1:])
