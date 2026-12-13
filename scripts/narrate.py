"""Run with ~/AI/Qwen3-TTS/.venv/bin/python scripts/narrate.py [vehicle keys]."""
import ast
import os
from pathlib import Path
import re
import subprocess
import sys
import time

os.environ.update(HF_HUB_OFFLINE="1", PYTORCH_ENABLE_MPS_FALLBACK="1")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/audio"
STYLE = """像一位科技博主向朋友推荐刚发现的工具。声音清晰、自信，开头带一点好奇。
介绍核心功能时强调关键词，讲操作步骤时稍微放慢，给听众跟上的时间。
整体节奏紧凑，避免夸张推销。"""

def scan():
    html = (ROOT / "index.html").read_text()
    for section in ("CARS", "GALLERY"):
        block = html.split(f"const {section} = [", 1)[1].split("\n];", 1)[0]
        rows = re.split(r"\n\s*\{\s*(?=key\s*:)", block)[1:]
        if not rows:
            raise ValueError(f"No vehicle entries found in {section}")
        for row in rows:
            key, name, tag = [re.search(field + r"\s*:\s*'([^']+)'", row)[1]
                              for field in ("key", "name", "tag")]
            spots = ast.literal_eval(re.search(r"spots\s*:\s*(\[.*?\])", row, re.S)[1])
            voice = re.search(r"voice\s*:\s*'([^']+)'", row)
            yield (voice[1] if voice else key), name + "。" + tag + "看这里：" + "，".join(spots) + "。"

def main():
    # 主展区（CARS）优先：同一个 key 在图鉴里复用同一段配音，
    # 但 3D 展台文案不同的车可以用 voice: 'xxx3d' 单独出一段。
    jobs = {}
    for voice, text in scan():
        if not re.fullmatch(r"[a-z0-9_-]+", voice):
            raise ValueError(f"Invalid vehicle voice: {voice}")
        jobs.setdefault(voice, text)
    OUT.mkdir(parents=True, exist_ok=True)
    keys = sys.argv[1:] or [k for k in jobs if not (OUT / f"{k}.mp3").exists()]
    if set(keys) - jobs.keys():
        raise SystemExit(f"Available keys: {', '.join(jobs)}")
    if not keys:
        return
    import torch
    from qwen_tts import Qwen3TTSModel

    model = Qwen3TTSModel.from_pretrained(
        str(Path.home() / "AI/Qwen3-TTS/models/CustomVoice"),
        device_map="mps", dtype=torch.float32, attn_implementation="eager")
    for i in range(0, len(keys), 3):
        batch = keys[i:i+3]
        start = time.monotonic()
        print("Generating", batch, flush=True)
        waves, rate = model.generate_custom_voice(
            text=[jobs[k] for k in batch], language="Chinese", speaker="Vivian",
            instruct=STYLE, max_new_tokens=400)
        for key, wave in zip(batch, waves, strict=True):
            duration = len(wave) / rate
            print(key, duration, time.monotonic()-start, flush=True)
            if not 6 < duration < 32:
                raise ValueError(key)
            tmp = OUT / f"{key}.tmp.mp3"
            subprocess.run(["ffmpeg","-loglevel","error","-y","-f","f32le","-ar",str(rate),
                            "-ac","1","-i","-","-b:a","96k",str(tmp)],
                           input=wave.astype("float32").tobytes(), check=True)
            tmp.replace(OUT / f"{key}.mp3")

if __name__ == "__main__":
    main()
