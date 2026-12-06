#!/usr/bin/env python3
"""Generate one still per scene with SD-Turbo (free, runs on CPU, no API key).

    ../.venv-media/bin/python scripts/make_images.py part1     (run from studio/)

Reads src/script/<part>.json. Each scene with "image_prompt" gets public/parts/<part>/<image>.
Existing images are kept, so a rerun only makes new ones. About 15 seconds per image on CPU.
"""
import json, os, sys
import torch
from diffusers import AutoPipelineForText2Image
from PIL import Image, ImageEnhance, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
W, H = 512, 912  # generate at this size (multiple of 8), then upscale to 1080x1920
MODEL = "stabilityai/sd-turbo"


def main():
    part = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "script", f"{part}.json"), encoding="utf-8") as fh:
        script = json.load(fh)
    out_dir = os.path.join(STUDIO, "public", "parts", part)
    os.makedirs(out_dir, exist_ok=True)
    style = script.get("style", "cinematic, moody lighting, photorealistic, detailed")

    jobs = []
    for i, sc in enumerate(script["scenes"]):
        for k, prompt in enumerate(sc.get("image_prompts", [])):
            jobs.append((f"img_{i:02d}_{k}.png", prompt))
    if not jobs:
        print("no image_prompts in script")
        return
    pipe = None
    for name, prompt in jobs:
        dst = os.path.join(out_dir, name)
        if os.path.exists(dst):
            print("keep", name)
            continue
        if pipe is None:
            pipe = AutoPipelineForText2Image.from_pretrained(MODEL, torch_dtype=torch.float32).to("cpu")
        img = pipe(f"{prompt}, {style}", num_inference_steps=2, guidance_scale=0.0, height=H, width=W).images[0]
        grade(img).save(dst)
        print("made", name, flush=True)


def grade(img):
    """Upscale to 1080x1920 and grade: softer contrast, less saturation, light sharpening."""
    img = img.resize((1080, 1920), Image.LANCZOS)
    img = ImageEnhance.Contrast(img).enhance(1.06)
    img = ImageEnhance.Color(img).enhance(0.82)
    img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    return img


if __name__ == "__main__":
    main()
