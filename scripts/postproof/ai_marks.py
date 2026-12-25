"""Marks that image generators and editors leave in a file: C2PA content credentials, IPTC DigitalSourceType, prompts.

A mark is evidence. A missing mark is not: most apps remove metadata when a picture is saved, sent or uploaded.
"""
import re
from pathlib import Path

from PIL import Image

HEAD = 32 * 1024 * 1024  # videos can be large: read the first and the last part only
SOURCE_TYPE = re.compile(rb"digitalsourcetype[^A-Za-z]{0,40}(?:http[^\"'<>\s]{0,60}/)?(trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia)", re.I)
C2PA = re.compile(rb"jumb.{0,40}c2pa|c2pa\.(?:claim|assertions|signature|actions)|urn:c2pa:|urn:uuid:[^\0]{36}[^\0]{0,20}c2pa", re.S)
GENERATORS = re.compile(r"\b(stable[ -]?diffusion|midjourney|dall[·. -]?e|comfyui|invokeai|novelai|adobe firefly|firefly image|automatic1111|"
                        r"fooocus|leonardo\.ai|ideogram|flux\.1|made with google ai|imagen|openai|grok)\b", re.I)
FIELDS = {271: "Make", 305: "Software", 315: "Artist", 270: "ImageDescription", 33432: "Copyright"}


def read(path):
    size = Path(path).stat().st_size
    with open(path, "rb") as f:
        if size <= 2 * HEAD:
            return f.read()
        data = f.read(HEAD)
        f.seek(-HEAD, 2)
        return data + f.read()


def _texts(path):
    """Text fields of a picture: PNG chunks, comments, EXIF."""
    out = {}
    try:
        with Image.open(path, formats=["PNG", "JPEG", "WEBP", "GIF"]) as im:
            for k, v in im.info.items():
                if isinstance(v, bytes) and k == "comment":
                    v = v.decode("utf-8", "replace")
                if isinstance(v, str) and isinstance(k, str):
                    out[k] = v
            exif = im.getexif()
            for tag, name in FIELDS.items():
                if exif.get(tag):
                    out[name] = str(exif.get(tag)).strip("\0 ")
            comment = exif.get_ifd(0x8769).get(0x9286)
            if isinstance(comment, bytes) and len(comment) > 8:
                raw = comment[8:]
                codec = ("utf-16-be" if raw[:1] == b"\0" else "utf-16-le") if comment[:7] == b"UNICODE" else "utf-8"
                out["UserComment"] = raw.decode(codec, "replace").strip("\0 ")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        pass
    return out


def scan(path):
    """{"verdict": "ai" | "ai_edited" | "credentials" | "none", "why": [short reasons]}"""
    data, why, verdict = read(path), [], "none"
    kinds = {m.group(1).decode().lower() for m in SOURCE_TYPE.finditer(data)}
    if "trainedalgorithmicmedia" in kinds:
        verdict = "ai"
        why.append("IPTC DigitalSourceType: trainedAlgorithmicMedia")
    elif kinds:
        verdict = "ai_edited"
        why.append("IPTC DigitalSourceType: compositeWithTrainedAlgorithmicMedia")
    texts = _texts(path)
    for key in ("parameters", "UserComment"):
        if re.search(r"\bSteps: \d+.*\bSampler: ", texts.get(key, ""), re.S):
            verdict = "ai"
            why.append("Stable Diffusion settings in the file")
            break
    if re.search(r'"class_type"\s*:', texts.get("prompt", "")):
        verdict = "ai"
        why.append("ComfyUI workflow in the file")
    if any(k in texts for k in ("invokeai_metadata", "sd-metadata", "Dream")):
        verdict = "ai"
        why.append("InvokeAI settings in the file")
    for key in ("Software", "Make", "Artist", "ImageDescription", "Description", "Copyright", "Credit"):
        if (m := GENERATORS.search(texts.get(key, ""))) and verdict != "ai":
            verdict = "ai"
            why.append(f"{key}: {m.group(0)}")
    if C2PA.search(data):
        why.append("content credentials (C2PA) in the file")
        if verdict == "none":
            verdict = "credentials"
    return {"verdict": verdict, "why": why}
