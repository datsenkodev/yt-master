#!/usr/bin/env python3
"""Generate one still per scene with SD-Turbo (free, runs on CPU, no API key).

    ../.venv-media/bin/python scripts/make_images.py part1     (run from studio/)

Reads src/script/<part>.json. Each scene with "image_prompt" gets public/parts/<part>/<image>.
Existing images are kept, so a rerun only makes new ones. About 15 seconds per image on CPU.
"""
import json, os, sys
import torch
from diffusers import AutoPipelineForText2Image

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(HERE)
W, H = 512, 912  # vertical, multiple of 8
MODEL = "stabilityai/sd-turbo"


def main():
    part = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "script", f"{part}.json"), encoding="utf-8") as fh:
        script = json.load(fh)
    out_dir = os.path.join(STUDIO, "public", "parts", part)
    os.makedirs(out_dir, exist_ok=True)
    style = script.get("style", "cinematic, moody lighting, photorealistic, detailed")

    todo = [(i, sc) for i, sc in enumerate(script["scenes"]) if sc.get("image_prompt")]
    if not todo:
        print("no scenes with image_prompt")
        return
    pipe = AutoPipelineForText2Image.from_pretrained(MODEL, torch_dtype=torch.float32).to("cpu")
    for i, sc in todo:
        name = f"img_{i:02d}.png"
        dst = os.path.join(out_dir, name)
        if os.path.exists(dst):
            print("keep", name)
            continue
        prompt = f"{sc['image_prompt']}, {style}"
        img = pipe(prompt, num_inference_steps=2, guidance_scale=0.0, height=H, width=W).images[0]
        img.save(dst)
        print("made", name, flush=True)


if __name__ == "__main__":
    main()
