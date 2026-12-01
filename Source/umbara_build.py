"""Helpers to build Umbara scenes with umbara-cli: entities, components, materials and the
interface's widgets, written as `batch` lines and run once per scene.

Components are written as the scene files write them (RON). Python values become RON:
strings are quoted, `E("Left")` is an enum's choice as it is, tuples are tuples, dicts are
structs, lists are lists.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "Assets"
CLI = os.environ.get("UMBARA_CLI") or shutil.which("umbara-cli") or "umbara-cli"

# GUIDs made from a name, so building again gives the same files.
NAMESPACE = uuid.UUID("6f1c3d2e-5b7a-4c8e-9d10-2a3b4c5d6e7f")


class E(str):
    """An enum's choice, written as it is (`Left`, `Blur`)."""


def ron(v) -> str:
    if isinstance(v, E):
        return str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        s = f"{v:.5f}".rstrip("0")
        return s + "0" if s.endswith(".") else s
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, tuple):
        return "(" + ", ".join(ron(x) for x in v) + ")"
    if isinstance(v, list):
        return "[" + ", ".join(ron(x) for x in v) + "]"
    if isinstance(v, dict):
        return "(" + ", ".join(f"{k}: {ron(x)}" for k, x in v.items()) + ")"
    raise TypeError(f"can't write {v!r} as RON")


def comp(name: str, **fields) -> str:
    """A component: `comp("UiText", text="Hi", align=E("Left"))`."""
    return f"{name}(({', '.join(f'{k}: {ron(v)}' for k, v in fields.items())}))"


def rgb(r, g, b) -> dict:
    return {"r": float(r), "g": float(g), "b": float(b)}


def rgba(r, g, b, a=1.0) -> dict:
    return {"r": float(r), "g": float(g), "b": float(b), "a": float(a)}


def with_alpha(c, a) -> dict:
    return rgba(c[0], c[1], c[2], a)


def gradient(*keys) -> dict:
    """A gradient from (time, (r, g, b), opacity) keys."""
    return {"keys": [{"time": float(t), "color": rgb(*c), "opacity": float(o)} for t, c, o in keys]}


def curve(*keys, smooth=True) -> dict:
    return {"keys": [{"time": float(t), "value": float(v)} for t, v in keys], "smooth": smooth}


# ---- Scripts --------------------------------------------------------------------------------

def field(name: str, value) -> dict:
    if isinstance(value, bool):
        v = E(f"Bool({ron(value)})")
    elif isinstance(value, (int, float)):
        v = E(f"Number({ron(float(value))})")
    elif isinstance(value, str):
        v = E(f"Text({ron(value)})")
    elif isinstance(value, tuple) and len(value) == 3:
        v = E(f"Vector({ron(tuple(float(x) for x in value))})")
    elif isinstance(value, Col):
        v = E(f"Color({ron(rgb(*value.c))})")
    elif isinstance(value, Asset):
        v = E(f"Asset({ron(value.guid)})")
    else:
        raise TypeError(f"field {name}: {value!r}")
    return {"name": name, "value": v}


class Col:
    """A script field's colour (as `Color(r, g, b)` declares one)."""

    def __init__(self, r, g, b):
        self.c = (r, g, b)


class Asset:
    """A script field's asset (an AudioClip(), a Prefab()…), by its path under Assets/."""

    def __init__(self, path: str):
        self.guid = ensure_meta(path)


def ensure_meta(path: str) -> str:
    """The GUID of Assets/<path>, writing its .meta if it has none yet."""
    meta = ASSETS / (path + ".meta")
    if not meta.exists():
        meta.write_text(f'guid = "{guid(path)}"\n', encoding="utf-8", newline="\n")
    for line in meta.read_text(encoding="utf-8").splitlines():
        if line.startswith("guid"):
            return line.split('"')[1]
    raise SystemExit(f"{meta}: no guid")


def slot(script: str, **fields) -> dict:
    return {"enabled": True, "script": f"path:Scripts/{script}.luau",
            "fields": [field(k, v) for k, v in fields.items()]}


def scripts(*slots) -> str:
    return comp("Scripts", slots=list(slots))


# ---- Materials ------------------------------------------------------------------------------

def guid(name: str) -> str:
    return uuid.uuid5(NAMESPACE, name).hex


def write_asset(path: str, text: str):
    """Writes Assets/<path> and its .meta (a GUID made from its path), if they changed."""
    p = ASSETS / path
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or p.read_text(encoding="utf-8") != text:
        p.write_text(text, encoding="utf-8", newline="\n")
    meta = p.with_name(p.name + ".meta")
    if not meta.exists():
        meta.write_text(f'guid = "{guid(path)}"\n', encoding="utf-8", newline="\n")


def material(name: str, base=(0.8, 0.8, 0.8), metallic=0.0, smoothness=0.5, emission=None,
             intensity=1.0, surface="Opaque", alpha=1.0, double_sided=False, shader="builtin:standard") -> str:
    """Writes Materials/<name>.umat (the Standard shader) and gives its reference."""
    props = {"base_color": E(f"Color(({base[0]}, {base[1]}, {base[2]}, {alpha}))")}
    if shader == "builtin:standard":
        props["metallic"] = E(f"Float({float(metallic)})")
        props["smoothness"] = E(f"Float({float(smoothness)})")
        if emission is not None:
            props["emission"] = E(f"Color(({emission[0]}, {emission[1]}, {emission[2]}, 1.0))")
            props["emission_intensity"] = E(f"Float({float(intensity)})")
    body = "{\n" + "".join(f'        "{k}": {v},\n' for k, v in props.items()) + "    }"
    text = (f'(\n    shader: "{shader}",\n    surface: {surface},\n    cutoff: 0.5,\n'
            f"    double_sided: {ron(double_sided)},\n    tiling: (1.0, 1.0),\n    offset: (0.0, 0.0),\n"
            f"    properties: {body},\n)\n")
    write_asset(f"Materials/{name}.umat", text)
    return f"path:Materials/{name}.umat"


def renderer(mesh="cube", material_ref="", color=(1, 1, 1), shadows=True) -> str:
    return comp("MeshRenderer", mesh=f"builtin:{mesh}" if ":" not in mesh else mesh,
                material=material_ref, color=rgb(*color), cast_shadows=shadows)


# ---- The interface --------------------------------------------------------------------------

# A preset's anchor min, anchor max and pivot (fractions of the parent from its top left).
ANCHORS = {
    "top_left": ((0, 0), (0, 0), (0, 0)),
    "top": ((0.5, 0), (0.5, 0), (0.5, 0)),
    "top_right": ((1, 0), (1, 0), (1, 0)),
    "left": ((0, 0.5), (0, 0.5), (0, 0.5)),
    "center": ((0.5, 0.5), (0.5, 0.5), (0.5, 0.5)),
    "right": ((1, 0.5), (1, 0.5), (1, 0.5)),
    "bottom_left": ((0, 1), (0, 1), (0, 1)),
    "bottom": ((0.5, 1), (0.5, 1), (0.5, 1)),
    "bottom_right": ((1, 1), (1, 1), (1, 1)),
    "stretch": ((0, 0), (1, 1), (0.5, 0.5)),
    "stretch_top": ((0, 0), (1, 0), (0.5, 0)),
    "stretch_bottom": ((0, 1), (1, 1), (0.5, 1)),
    "stretch_left": ((0, 0), (0, 1), (0, 0.5)),
    "stretch_right": ((1, 0), (1, 1), (1, 0.5)),
    "stretch_horizontal": ((0, 0.5), (1, 0.5), (0.5, 0.5)),
}


def rect(anchor="center", pos=(0, 0), size=(100, 40), pivot=None) -> str:
    amin, amax, piv = ANCHORS[anchor]
    f = lambda t: tuple(float(x) for x in t)
    return comp("UiRect", anchor_min=f(amin), anchor_max=f(amax), pivot=f(pivot or piv),
                position=f(pos), size=f(size))


# The samples' look.
INK = (0.93, 0.95, 0.98)
DIM = (0.62, 0.66, 0.74)
PANEL = (0.055, 0.065, 0.085)


def effects(**kw) -> str:
    base = {"shadow": False}
    base.update(kw)
    return comp("UiEffects", **base)


def glass(blur=16.0, shadow=True) -> str:
    return effects(shadow=shadow, shadow_color=rgba(0, 0, 0, 0.45), shadow_offset=(0.0, 10.0),
                   shadow_softness=28.0, background_blur=E("Blur"), blur_radius=blur,
                   backdrop_saturation=1.3, tint_color=rgba(0.6, 0.7, 0.9, 0.06),
                   outline=True, outline_color=rgba(1, 1, 1, 0.07), outline_width=1.0,
                   outline_position=E("Inside"))


class Scene:
    """A scene being built: lines of `umbara-cli batch`, run by build()."""

    def __init__(self, name: str):
        self.name = name
        self.lines: list[str] = []

    @staticmethod
    def _q(token: str) -> str:
        if "'" not in token:
            return "'" + token + "'"
        assert "\\" not in token, token
        return '"' + token.replace('"', '\\"') + '"'

    def _line(self, cmd: str, *args, **opts):
        out = [cmd] + [self._q(str(a)) for a in args]
        for k, v in opts.items():
            if v is None or v is False:
                continue
            flag = "--" + k.rstrip("_").replace("_", "-")
            values = v if isinstance(v, list) else [v]
            for x in values:
                if x is True:
                    out.append(flag)
                else:
                    if isinstance(x, tuple):
                        x = ",".join(f"{float(c):g}" for c in x)
                    out += [flag, self._q(str(x))]
        self.lines.append(" ".join(out))

    def comment(self, text: str):
        self.lines.append("# " + text)

    def spawn(self, name: str, *components: str, parent=None, at=None, rot=None, scale=None, tag=None, layer=None):
        self._line("spawn", name, parent=parent, at=at, rotation=rot, scale=scale,
                   component=list(components) or None, tag=tag, layer=layer)
        return (parent + "/" + name) if parent else name

    def set(self, entity: str, *components: str, at=None, rot=None, scale=None, remove=None, delete=False,
            active=None, name=None):
        self._line("set", entity, at=at, rotation=rot, scale=scale, component=list(components) or None,
                   remove=remove, delete=delete, name=name,
                   active=None if active is None else ("true" if active else "false"))

    def lighting(self, **fields):
        self._line("scene", lighting="(" + ", ".join(f"{k}: {ron(v)}" for k, v in fields.items()) + ")")

    # -- widgets --

    def panel(self, name, parent, anchor, pos, size, color=PANEL, alpha=0.62, radius=18.0, blur=True, extra=()):
        return self.spawn(name, rect(anchor, pos, size),
                          comp("UiImage", color=with_alpha(color, alpha), corner_radius=float(radius)),
                          glass() if blur else effects(), *extra, parent=parent)

    def image(self, name, parent, anchor, pos, size, color=(1, 1, 1), alpha=1.0, radius=0.0, extra=(), **img):
        return self.spawn(name, rect(anchor, pos, size),
                          comp("UiImage", color=with_alpha(color, alpha), corner_radius=float(radius),
                               raycast_target=False, **img), *extra, parent=parent)

    def text(self, name, parent, anchor, pos, size, text, font_size=24, color=INK, alpha=1.0,
             align="Left", valign="Middle", wrap=False, extra=(), **more):
        return self.spawn(name, rect(anchor, pos, size),
                          comp("UiText", text=text, font_size=float(font_size), color=with_alpha(color, alpha),
                               align=E(align), vertical_align=E(valign), wrap=wrap, **more),
                          *extra, parent=parent)

    def button(self, name, parent, anchor, pos, size, label, slots=(), accent=(0.35, 0.65, 1.0),
               font_size=22, radius=10.0, base=(0.16, 0.18, 0.23), extra=()):
        """A rounded button whose image is white, so the button's colours show as they are."""
        lift = tuple(min(1.0, c + 0.1) for c in base)
        path = self.spawn(name, rect(anchor, pos, size),
                          comp("UiImage", color=rgba(1, 1, 1, 1), corner_radius=float(radius)),
                          comp("UiButton", normal_color=rgba(*base), hover_color=rgba(*lift),
                               pressed_color=rgba(*accent)),
                          effects(outline=True, outline_color=rgba(1, 1, 1, 0.08), outline_width=1.0,
                                  outline_position=E("Inside")),
                          *((scripts(*slots),) if slots else ()), *extra, parent=parent)
        self.text("Label", path, "stretch", (0, 0), (0, 0), label, font_size=font_size, align="Center")
        return path

    def slider(self, name, parent, anchor, pos, size, value, lo, hi, slots=(), whole=False, accent=(0.35, 0.65, 1.0)):
        return self.spawn(name, rect(anchor, pos, size),
                          comp("UiSlider", value=float(value), min=float(lo), max=float(hi), whole_numbers=whole,
                               track_color=rgba(0.2, 0.22, 0.27), fill_color=rgba(*accent),
                               handle_color=rgba(0.97, 0.98, 1)),
                          *((scripts(*slots),) if slots else ()), parent=parent)

    def toggle(self, name, parent, anchor, pos, size, label, on, slots=(), accent=(0.35, 0.65, 1.0), font_size=21):
        path = self.spawn(name, rect(anchor, pos, size),
                          comp("UiToggle", is_on=on, box_color=rgba(0.2, 0.22, 0.27), check_color=rgba(*accent)),
                          *((scripts(*slots),) if slots else ()), parent=parent)
        if label:
            self.text("Label", path, "stretch", (18, 0), (-36, 0), label, font_size=font_size)
        return path

    def dropdown(self, name, parent, anchor, pos, size, options, value=1, slots=(), font_size=20):
        return self.spawn(name, rect(anchor, pos, size),
                          comp("UiDropdown", options=list(options), value=value, font_size=float(font_size),
                               text_color=rgba(*INK), background=rgba(0.16, 0.18, 0.23),
                               list_color=rgba(0.11, 0.12, 0.16), highlight_color=rgba(0.26, 0.34, 0.5)),
                          effects(outline=True, outline_color=rgba(1, 1, 1, 0.08), outline_width=1.0,
                                  outline_position=E("Inside")),
                          *((scripts(*slots),) if slots else ()), parent=parent)

    def header(self, title: str, subtitle: str, accent, canvas="Canvas"):
        """Every sample's top bar: its title, what it shows, and the way back (also Escape)."""
        bar = self.panel("Header", canvas, "top_left", (24, 24), (760, 104), radius=18.0)
        self.image("Accent", bar, "left", (18, 0), (6, 60), color=accent, radius=3.0)
        self.text("Title", bar, "top_left", (40, 16), (560, 40), title, font_size=34)
        self.text("Subtitle", bar, "top_left", (40, 56), (536, 30), subtitle, font_size=19, color=DIM, overflow=E("Ellipsis"))
        self.button("Back", bar, "right", (-22, 0), (150, 52), "‹  Menu  (Esc)", font_size=19,
                    slots=[slot("Shared/SceneButton", scene="Menu", hotkey="escape")], accent=accent)

    def canvas(self, name="Canvas", *extra):
        return self.spawn(name, comp("Canvas"), *extra)

    # -- building --

    def build(self, keep_defaults=("Main Camera", "Directional Light", "Post Process Volume")):
        rel = f"Scenes/{self.name}.uscene"
        run([CLI, "new-scene", str(ROOT), rel, "--force"])
        pre = [f"set {self._q(e)} --delete" for e in ("Main Camera", "Directional Light", "Post Process Volume",
                                                      "Ground", "Cube") if e not in keep_defaults]
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8", newline="\n") as f:
            f.write("\n".join(pre + self.lines) + "\n")
            batch = f.name
        try:
            run([CLI, "batch", str(ROOT), self.name, batch], quiet=True)
        finally:
            os.unlink(batch)
        print(f"built {rel} ({len(self.lines)} lines)")


def run(args, quiet=False):
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"failed: {' '.join(args[:4])}")
    if not quiet and r.stdout.strip():
        pass
    return r.stdout


def prefab(path: str, *components: str, scale=None) -> Asset:
    """Makes Assets/<path> (a .uprefab) of one entity with these components, as Create Prefab
    does (in a scratch scene, removed afterwards), keeping its GUID when it's made again."""
    target = ASSETS / path
    meta = target.with_name(target.name + ".meta")
    old = meta.read_text(encoding="utf-8") if meta.exists() else None
    for f in (target, meta):
        if f.exists():
            f.unlink()
    work = "_Prefab Work"
    sc = Scene(work)
    name = pathlib.Path(path).stem
    sc.spawn(name, *components, scale=scale)
    sc._line("prefab", name, path=path)
    sc.build(keep_defaults=())
    for f in (ASSETS / f"Scenes/{work}.uscene", ASSETS / f"Scenes/{work}.uscene.meta"):
        if f.exists():
            f.unlink()
    if old:
        meta.write_text(old, encoding="utf-8", newline="\n")
    return Asset(path)
