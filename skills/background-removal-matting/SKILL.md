---
name: background-removal-matting
description: Background removal / subject cutouts at two quality tiers. Stills and composites use BiRefNet-lite dichotomous segmentation (hair-grade alpha); realtime facecam/video-call uses MediaPipe Selfie Segmenter. Never ship a low-res feathered mask as a still cutout — Dave's ruling 2026-12-14 ("1985 paintbrush").
---

# Background Removal / Matting

Reverse of obs-backgroundremoval (royshil/umireon) at
`~/workspace/obs-bgremoval-reverse/` — see REVERSE.md there.

## Tier 1 — stills, composites, character cutouts (default for images)

BiRefNet-lite (MIT, ZhengPeng7), ONNX, in `~/workspace/obs-bgremoval-reverse/`:

    cd ~/workspace/obs-bgremoval-reverse
    ~/workspace/nougenshards/.venv/bin/python cutout.py IN \
      --model birefnet-lite-512-q8.onnx --threads 2 \
      --out OUT.png --preview PREVIEW.jpg

- 512×512 quantized model is what fits this VM (6GB shared limit);
  measured 18s/image CPU. Alpha preserves hair strands, weapon hilts,
  fine detail. Salient-object model: keeps attached props/vehicles as
  part of the subject.
- 1024 models on disk (`birefnet-lite-fp32.onnx`, `-fp16.onnx`) OOM here:
  fp16 has no CPU kernels, fp32 activations blow memory under load.
  Run 1024 only on blade1tb or an idle box.
- Verify visually before delivering. Check hair, hands, held objects.

## Tier 2 — realtime facecam / virtual background / video

MediaPipe Selfie Segmenter landscape 256×144 (Apache-2.0), 2.5ms/frame:

    ~/workspace/nougenshards/.venv/bin/python bgremove.py IN \
      --mode transparent|blur|color|image [--bg IMG] --out OUT
    # video: same CLI, .mp4 in/out, --temporal 0.35 --every N --enhance

- Close-up portrait framing only. Full-body stills keep floor/props —
  that is the 1985 failure mode; use Tier 1 for stills.
- Soft threshold + feather + temporal smoothing built in.

## Rules

- Quality bar is Dave's: 2185, not 1985. If the edge looks erased with
  a paintbrush, it is not done — move up a tier.
- No code copied from the GPL plugin; models Apache-2.0 / MIT.
- Upgrade path: Robust Video Matting for hair-grade video alpha,
  BiRefNet full/HR-matting on bigger hardware. Same pipeline shape.
