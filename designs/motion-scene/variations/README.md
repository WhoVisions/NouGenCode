# motion-scene variations, Kaedra lane

CONFIG retargets of the universal motion scene, pushed as text only.
Binary fonts, stills, frames and MP4 renders stay local and are not in this PR.
Fonts referenced by the scenes are Syne, Space Grotesk, JetBrains Mono,
Orbitron and Michroma, self-hosted beside the local scenes.

- signal-in-motion: obsidian, purple, neon green and gold default.
  Verified locally 2026-12-14: JS errors 0, ffprobe h264 1920x1080
  yuv420p 24fps 144 frames 6.0s, stills at t 0.35, 0.65, 0.9 vision checked.
- fashion-white-gold: ivory and gold runway retarget, same eight
  instruments, CONFIG and palette material only. Stills rendered locally,
  full video render was still in flight when this branch was pushed.

Complements PR 35, which adds the landscape scene, 9:16 generator and
Python renderers. No file here overwrites a PR 35 file.
