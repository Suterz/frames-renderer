"""Daily visual routes. Documentary assets are admitted only by a trusted rights catalog."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageOps

from .compose import font_for
from .grounding import NeedsReview


def asset_root():
    return Path(os.getenv("DAILY_ASSET_CACHE", Path.home() / "ai/autonomous-daily/approved-assets"))


def subject_path(root, subject):
    key = hashlib.sha256(subject.encode()).hexdigest()
    return root / f"approved-{key}.json"


def approve_discovery(visual):
    if not visual.get("discovery"):
        return
    root = asset_root()
    target = subject_path(root, visual["subject"])
    with NamedTemporaryFile(mode="w", dir=root, delete=False) as pending:
        json.dump({"rights": visual["rights"], "phone_sha256": visual["phone_sha256"]}, pending)
    Path(pending.name).replace(target)


def label(draw, text, x, y, size, width, *, wrap=False):
    font = font_for(text, size)
    if draw.textlength(text, font=font) > width:
        if wrap:
            words = text.split()
            splits = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
            fits = [lines for lines in splits if all(draw.textlength(line, font=font) <= width for line in lines)]
            if fits:
                first, second = min(fits, key=lambda lines: abs(len(lines[0]) - len(lines[1])))
                draw.text((x, y), first, font=font, fill="#202c37")
                draw.text((x, y + size), second, font=font, fill="#202c37")
                return
        raise NeedsReview(f"exact graphic label does not fit: {text}")
    draw.text((x, y), text, font=font, fill="#202c37")


def ray_paths(data, size, draw):
    """Draw straight paths to a common target and stop rays at an opaque disk."""
    w, h = size
    emitter, disk, screen = (data.get(key) for key in ("emitter", "disk", "screen"))
    groups = ((emitter, 3), (disk, 3), (screen, 2))
    if any(not isinstance(row, list) or len(row) != size_
           or any(type(v) not in (int, float) or not math.isfinite(v) for v in row)
           for row, size_ in groups):
        raise NeedsReview("ray diagram needs emitter endpoints, an opaque disk and a screen point")
    ex, ey1, ey2 = emitter
    ox, oy, radius = disk
    sx, sy = screen
    target_mode = data.get("target_mode", "fixed")
    if target_mode not in {"fixed", "nearest-partial"}:
        raise NeedsReview("unknown screen target mode")
    if not (.08 <= ex < ox-radius < ox+radius < sx <= .92 and .02 <= radius <= .11
            and .20 <= ey1 < ey2 <= .70 and .20 <= sy <= .70
            and .20 <= oy-radius*w/h < oy+radius*w/h <= .70):
        raise NeedsReview("keep the emitter, opaque disk and target distinct and above captions")

    r = radius*w
    cx, cy = ox*w, oy*h

    def trace(y, target):
        start = (ex*w, y*h)
        dx, dy = target[0]-start[0], target[1]-start[1]
        zx, zy = start[0]-cx, start[1]-cy
        a = dx*dx + dy*dy
        b = 2*(zx*dx + zy*dy)
        c = zx*zx + zy*zy - r*r
        discriminant = b*b - 4*a*c
        t = (-b - math.sqrt(discriminant)) / (2*a) if discriminant >= 0 else 2
        blocked = 0 < t < 1
        end = (start[0]+t*dx, start[1]+t*dy) if blocked else target
        return start, end, blocked

    if target_mode == "nearest-partial":
        # Require a visible run of partially lit screen, not a single
        # near-tangent sample that disappears at phone size. Stay near the
        # authored hint when both edges are available.
        eligible = []
        for probe in range(203, 698):
            if all(trace(ey1, (sx*w, y*h))[2] != trace(ey2, (sx*w, y*h))[2]
                   for y in ((probe-3)/1000, probe/1000, (probe+3)/1000)):
                eligible.append(probe/1000)
        if not eligible:
            raise NeedsReview("no resolvable partially lit screen point for this authored geometry")
        sy = min(eligible, key=lambda y: (abs(y-sy), y))
    target = (sx*w, sy*h)
    rays = []
    for y in (ey1, ey2):
        start, end, blocked = trace(y, target)
        draw.line((start, end), fill="#a33e40" if blocked else "#a15c08", width=max(3, round(w*.012)))
        rays.append({"emitter_y": y, "reaches_target": not blocked,
                     "endpoint": [round(end[0]/w, 6), round(end[1]/h, 6)]})
    if data.get("require_partial") and len({ray["reaches_target"] for ray in rays}) != 2:
        raise NeedsReview("the authored screen point does not distinguish an open path from a blocked path")
    draw.line((ex*w, ey1*h, ex*w, ey2*h), fill="#a15c08", width=max(4, round(w*.023)))
    draw.line((sx*w, h*.20, sx*w, h*.70), fill="#314d5c", width=max(3, round(w*.01)))
    draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill="#314d5c")
    dot = max(3, round(w*.013))
    draw.ellipse((target[0]-dot, target[1]-dot, target[0]+dot, target[1]+dot), fill="#a15c08")

    names = data.get("labels")
    if not isinstance(names, list) or len(names) != 3 or any(not isinstance(x, str) or not x.strip() for x in names):
        raise NeedsReview("ray diagram needs three explicit labels for the emitter, disk and screen")
    for name, x in zip(names, (.08, .385, .69), strict=True):
        label(draw, name, w*x, h*.735, round(w*.034), w*.23)
    proof = {"emitter": emitter, "disk": disk, "screen": [sx, sy], "rays": rays, "labels": names}
    if target_mode != "fixed":
        proof.update(screen_hint=screen, target_mode=target_mode)
    return proof


def visible_fraction(emitter, disk, screen):
    """Fraction of a straight source segment visible at one point on a screen."""
    ex, lower, upper = emitter
    ox, oy, radius = disk
    sx, sy = screen
    dx, dy = sx-ox, sy-oy
    divisor = dx*dx-radius*radius
    offset = radius*math.sqrt(dx*dx+dy*dy-radius*radius)
    slopes = ((dx*dy-offset)/divisor, (dx*dy+offset)/divisor)
    near, far = sorted(sy+(ex-sx)*slope for slope in slopes)
    obscured = max(0, min(far, upper)-max(near, lower))
    return min(1, max(0, 1-obscured/(upper-lower)))


def shadow_bands(data, size, draw):
    w, h = size
    scene = data.get("scene")
    widths = data.get("widths")
    names = data.get("labels")
    if (not isinstance(scene, list) or len(scene) != 6
            or not isinstance(widths, list) or len(widths) != 2
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in (*scene, *widths))
            or not isinstance(names, list) or len(names) != 2 or names[0] == names[1]
            or any(not isinstance(name, str) or not name.strip() for name in names)):
        raise NeedsReview("shadow bands require a shared scene, two source widths and two distinct labels")
    ex, center, ox, oy, radius, sx = scene
    if not (.08 <= ex < ox-radius < ox+radius < sx <= .92 and .02 <= radius <= .11
            and .30 <= center <= .60 and .28 <= oy <= .65
            and .006 <= min(widths) < max(widths) <= .34):
        raise NeedsReview("shadow-band comparison needs a valid shared geometry and distinct source widths")
    top, bottom = round(h*.255), round(h*.72)
    disk = (ox*w, oy*h, radius*w)
    framing = data.get("framing", "fixed")
    if framing not in {"fixed", "shared-fit"}:
        raise NeedsReview("unknown screen framing")
    low, high = top/h, bottom/h
    if framing == "shared-fit":
        # Scan a virtual wall; both conditions get the same window and y
        # transform. The authored geometry is left in its own coordinates.
        samples = [point/600 for point in range(-600, 1201)]
        covered = []
        for width in widths:
            emitter = (ex*w, (center-width/2)*h, (center+width/2)*h)
            covered.extend(y for y in samples if visible_fraction(emitter, disk, (sx*w, y*h)) < .995)
        if not covered or min(covered) == samples[0] or max(covered) == samples[-1]:
            raise NeedsReview("could not fit the entire shadow to a common bounded display")
        margin = max(.02, (max(covered)-min(covered))*.12)
        low, high = min(covered)-margin, max(covered)+margin
    proof = []
    for width, name, x in zip(widths, names, (.13, .56), strict=True):
        label(draw, name, x*w, h*.195, round(w*.036), w*.32, wrap=True)
        lit = (250, 206, 107)
        dark = (28, 39, 51)
        partial = []
        emitter = (ex*w, (center-width/2)*h, (center+width/2)*h)
        for y in range(top, bottom+1):
            screen_y = (low + (high-low)*(y-top)/(bottom-top))*h
            fraction = visible_fraction(emitter, disk, (sx*w, screen_y))
            if .01 < fraction < .99:
                partial.append(y)
            ink = tuple(round(a+(b-a)*fraction) for a, b in zip(dark, lit, strict=True))
            draw.line((x*w, y, (x+.30)*w, y), fill=ink)
        if not partial or min(partial) == top or max(partial) == bottom:
            raise NeedsReview("an authored shadow transition is absent or clipped by the screen crop")
        proof.append({"label": name, "source_width": width,
                      "partial_height_fraction": round(len(partial)/h, 6)})
    ordered = sorted(proof, key=lambda row: row["source_width"])
    if ordered[1]["partial_height_fraction"]-ordered[0]["partial_height_fraction"] < .01:
        raise NeedsReview("the authored source widths do not establish a readable band difference")
    result = {"scene": scene, "bands": proof, "quantity": "visible source fraction (geometric schematic)"}
    if framing == "shared-fit":
        result.update(framing=framing, shared_wall_range=[round(low, 6), round(high, 6)])
    return result


def exact(data, size, target):
    w, h = size
    image = Image.new("RGB", size, "#faf6ed")
    draw = ImageDraw.Draw(image)
    operation = data.get("operation")
    if operation == "ray-paths":
        proof = ray_paths(data, size, draw)
    elif operation == "shadow-bands":
        proof = shadow_bands(data, size, draw)
    elif operation == "bars":
        rows, unit = data.get("rows"), data.get("unit")
        if not isinstance(rows, list) or not 2 <= len(rows) <= 5 or not isinstance(unit, str) or not unit:
            raise NeedsReview("bars need two to five labeled values and a unit")
        for row in rows:
            if (not isinstance(row, list) or len(row) != 2 or not isinstance(row[0], str) or not row[0]
                    or type(row[1]) not in (int, float) or not math.isfinite(row[1]) or not 0 <= row[1] <= 1e12):
                raise NeedsReview("invalid label or nonnegative bar value")
        if len({row[0] for row in rows}) != len(rows):
            raise NeedsReview("bar labels must distinguish the values")
        scale = max(value for _, value in rows)
        if not scale:
            raise NeedsReview("all values are zero; there is no positive bar scale")
        for i, (name, value) in enumerate(rows):
            y = round(h * (.18 + .12*i))
            label(draw, f"{name}: {value} {unit}", w*.08, y, round(w*.043), w*.84)
            if value:
                draw.rectangle((w*.08, y+h*.042, w*(.08+.84*value/scale), y+h*.069), fill="#126c83")
        proof = {"rows": rows, "unit": unit, "shared_max": scale}
    elif operation == "meters":
        meters = data.get("meters")
        if not isinstance(meters, list) or len(meters) != 2 or any(not isinstance(m, dict) for m in meters):
            raise NeedsReview("meter comparison requires two persistent objects")
        names = [meter.get("object") for meter in meters]
        if any(not isinstance(name, str) or not name for name in names) or names[0] == names[1]:
            raise NeedsReview("meter objects must have distinct labels")
        probes = []
        for i, meter in enumerate(meters):
            x = round(w*(.06+.46*i))
            y = round(h*.20)
            readings = meter.get("readings")
            if not isinstance(readings, list) or not 1 <= len(readings) <= 3:
                raise NeedsReview("meter requires one to three readings")
            draw.rounded_rectangle((x,y,x+w*.42,y+h*.55), radius=round(w*.028), outline="#314d5c", width=4)
            label(draw, names[i], x+w*.025, y+h*.025, round(w*.042), w*.37)
            labels = set()
            for j, reading in enumerate(readings):
                if (not isinstance(reading, dict)
                        or not all(isinstance(reading.get(key), str) and reading[key] for key in ("label", "display"))
                        or type(reading.get("focus")) is not bool):
                    raise NeedsReview("invalid structured meter reading")
                if reading["label"] in labels:
                    raise NeedsReview("a meter cannot contain two readings with the same label")
                labels.add(reading["label"])
                yy = y + h*(.11 + .13*j)
                probes.append({"object": names[i], "label": reading["label"], "display": reading["display"],
                               "focus": reading["focus"], "point": [(x+w*.39)/w, (yy+h*.05)/h]})
                if reading["focus"]:
                    draw.rounded_rectangle((x+w*.015,yy-h*.012,x+w*.405,yy+h*.095),
                                           radius=round(w*.015), fill="#ffe0a6")
                label(draw, reading["label"], x+w*.026, yy, round(w*.033), w*.37)
                size_pt = round(w*.049)
                # A worked equation needs more horizontal space than a scalar
                # reading, while still being legible in the phone-size export.
                if " = " in reading["display"]:
                    size_pt = round(w*.034)
                label(draw, reading["display"], x+w*.026, yy+h*.043, size_pt, w*.37)
        proof = {"meters": meters, "focus_probes": probes}
    elif operation == "projection":
        vertices = data.get("vertices")
        if not isinstance(vertices, list) or not 3 <= len(vertices) <= 64:
            raise NeedsReview("projection requires one shared polygon")
        for point in vertices:
            if (not isinstance(point, list) or len(point) != 2
                    or not all(type(v) in (int, float) and math.isfinite(v) for v in point)
                    or not -175 <= point[0] <= 175 or not -80 <= point[1] <= 80):
                raise NeedsReview("projection coordinates outside the supported domain")
        if max(x for x, _ in vertices) - min(x for x, _ in vertices) >= 180:
            raise NeedsReview("antimeridian crossings require a split polygon")
        radians = [(math.radians(x), math.radians(y)) for x, y in vertices]
        projections = (
            ("Mercator", [(x, math.asinh(math.tan(y))) for x, y in radians]),
            ("Cylindrical equal-area", [(x, math.sin(y)) for x, y in radians]),
        )
        for i, (name, points) in enumerate(projections):
            y = h*(.15+.34*i)
            label(draw, name, w*.08, y, round(w*.044), w*.84)
            rect = (w*.08, y+h*.05, w*.92, y+h*.29)
            draw.rectangle(rect, outline="#516275", width=3)
            mapped = [(w*.5 + x*w*.13, y+h*.17 - v*h*.045) for x, v in points]
            if len(set((round(x*360/w), round(y*640/h)) for x, y in mapped)) < 3:
                raise NeedsReview("projected polygon is too small to distinguish at phone size")
            draw.polygon(mapped, fill="#126c83")
        proof = {"shared_vertices": vertices, "projections": dict(projections)}
    else:
        raise NeedsReview(f"unsupported exact visual operation: {operation!r}")
    image.save(target)
    return {"route": "exact", "operation": operation, "proof": proof}


def documentary(data, size, target):
    root = asset_root()
    catalog = root / "catalog.json"
    subject = data.get("subject")
    if not isinstance(subject, str):
        raise NeedsReview("authentic visual requires a documentary catalog subject")
    entry = json.loads(catalog.read_text()).get(subject) if catalog.exists() else None
    previous = subject_path(root, subject)
    if not entry and previous.exists():
        entry = json.loads(previous.read_text())
    discovery = None
    route = "reuse"
    if not entry and os.getenv("DAILY_IMAGE_DISCOVERY"):
        root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root) as folder:
            try:
                process = subprocess.run([os.environ["DAILY_IMAGE_DISCOVERY"], subject, folder],
                                         check=True, timeout=60, capture_output=True, text=True)
                discovery = json.loads(process.stdout)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                raise NeedsReview("documentary search did not return a verifiable item") from error
            target.with_name("image-discovery.json").write_text(json.dumps(discovery))
            if "error" in discovery:
                raise NeedsReview(f"documentary search: {discovery['error']}")
            image_hash = discovery["rights"]["sha256"]
            if re.fullmatch(r"[a-f0-9]{64}", image_hash) is None:
                raise NeedsReview("broker did not return a valid original hash")
            candidate = Path(folder) / image_hash
            if hashlib.sha256(candidate.read_bytes()).hexdigest() != image_hash:
                raise NeedsReview("retrieved original differs from provider receipt")
            candidate.replace(root / image_hash)
        entry = discovery
        route = "retrieved"
    if not entry:
        raise NeedsReview(f"no cleared original for authentic visual: {subject}")
    rights = entry.get("rights", {})
    required = ("page", "file", "creator", "credit", "basis", "rights_page", "checked", "sha256")
    if (rights.get("commercial_editorial") is not True or rights.get("resize") is not True
            or not all(isinstance(rights.get(k), str) and rights[k] for k in required)
            or any(urlsplit(rights[k]).scheme != "https" for k in ("page", "file", "rights_page"))
            or len(rights["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in rights["sha256"])):
        raise NeedsReview("documentary original lacks verifiable editorial rights and attribution")
    original = root / rights["sha256"]
    if not original.exists() and os.getenv("DAILY_ASSET_FETCH_PROGRAM"):
        # Rights approval precedes acquisition. The broker writes only its output
        # file and cannot select a different original.
        with NamedTemporaryFile(dir=root) as pending:
            try:
                subprocess.run([os.environ["DAILY_ASSET_FETCH_PROGRAM"], rights["file"], pending.name],
                               check=True, timeout=35, capture_output=True)
                if hashlib.sha256(Path(pending.name).read_bytes()).hexdigest() != rights["sha256"]:
                    raise NeedsReview("retrieved original differs from the rights record")
                os.link(pending.name, original)
                route = "retrieved"
            except FileExistsError:
                pass
            except (OSError, subprocess.SubprocessError) as error:
                raise NeedsReview(f"cleared documentary original is inaccessible: {subject}") from error
    if not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest() != rights["sha256"]:
        raise NeedsReview("cleared original absent or its hash changed")
    with Image.open(original) as decoded:
        if (decoded.format not in ("JPEG", "PNG") or decoded.width * decoded.height > 30_000_000
                or min(decoded.size) < 480):
            raise NeedsReview("original dimensions or format unsuitable")
        oriented = ImageOps.exif_transpose(decoded)
        if oriented.convert("RGBA").getchannel("A").getextrema()[0] != 255:
            raise NeedsReview("documentary photograph contains transparency")
        w, h = size
        image = Image.new("RGB", size, "#faf6ed")
        photo = ImageOps.contain(oriented.convert("RGB"), (round(w*.90), round(h*.55)))
        if min(photo.width*360/w, photo.height*640/h) < 110:
            raise NeedsReview("documentary photograph is too small in portrait composition")
        placement = ((w-photo.width)//2, round(h*.18))
        ImageOps.contain(oriented.convert("RGB"), (900, 900)).save(target.with_name("documentary-original-preview.png"))
        image.paste(photo, placement)
        image.save(target)
        return {"route": route, "subject": subject, "rights": rights, "placement": [*placement, *photo.size],
                "discovery": discovery,
                "decoded_dimensions": list(decoded.size), "transform": "fit without crop; EXIF orientation applied"}
