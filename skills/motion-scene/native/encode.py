"""Encoder profile invariants -> ffmpeg argument list + validation.
Profile is data; hardware vs software path is a field, not a probe."""
from dataclasses import dataclass, field

CODECS = {
    "h264": {"sw": "libx264", "hw": {"nvenc": "h264_nvenc", "qsv": "h264_qsv",
             "videotoolbox": "h264_videotoolbox", "amf": "h264_amf"},
             "containers": ("mp4", "mkv", "mov", "ts")},
    "hevc": {"sw": "libx265", "hw": {"nvenc": "hevc_nvenc", "qsv": "hevc_qsv",
             "videotoolbox": "hevc_videotoolbox", "amf": "hevc_amf"},
             "containers": ("mp4", "mkv", "mov", "ts")},
    "av1": {"sw": "libsvtav1", "hw": {"nvenc": "av1_nvenc", "qsv": "av1_qsv",
            "amf": "av1_amf"}, "containers": ("mp4", "mkv", "webm")},
    "prores": {"sw": "prores_ks", "hw": {"videotoolbox": "prores_videotoolbox"},
               "containers": ("mov", "mkv")},
}
PRESETS = ("ultrafast","superfast","veryfast","faster","fast","medium","slow","slower")

@dataclass
class EncodeProfile:
    codec: str = "h264"
    container: str = "mp4"
    rate_control: str = "crf"          # cbr | vbr | cqp | crf
    bitrate_kbps: int = 6000
    maxrate_kbps: int = None
    quality: int = 20                  # crf/cqp value
    gop_seconds: float = 2.0
    fps: int = 24
    preset: str = "medium"
    pixel_format: str = "yuv420p"      # house default
    width: int = 1920
    height: int = 1080
    rescale: tuple = None              # (w,h) or None
    hardware: str = None               # None=software | nvenc|qsv|videotoolbox|amf
    audio_codec: str = "aac"
    audio_bitrate_kbps: int = 160
    profile: str = None                # e.g. prores profile name/index

    @property
    def encoder(self):
        c = CODECS[self.codec]
        return c["hw"][self.hardware] if self.hardware else c["sw"]

def validate(p):
    errors = []
    if p.codec not in CODECS: errors.append(f"unknown codec {p.codec!r}"); return errors
    if p.container not in CODECS[p.codec]["containers"]:
        errors.append(f"{p.codec} does not go in {p.container}")
    if p.hardware and p.hardware not in CODECS[p.codec]["hw"]:
        errors.append(f"{p.hardware} has no {p.codec} encoder")
    if p.rate_control not in ("cbr","vbr","cqp","crf"):
        errors.append(f"unknown rate control {p.rate_control!r}")
    if p.codec == "prores":
        if p.container != "mov": errors.append("prores house rule: mov container")
        if p.pixel_format not in ("yuv422p10le","yuv444p10le"):
            errors.append("prores needs 10-bit 422/444 pixel format")
        if p.rate_control not in ("cqp",): errors.append("prores is quality-based (cqp)")
    if p.rate_control == "cbr" and p.maxrate_kbps not in (None, p.bitrate_kbps):
        errors.append("cbr: maxrate must equal bitrate")
    if p.preset not in PRESETS and not p.hardware:
        errors.append(f"unknown preset {p.preset!r}")
    if p.gop_seconds <= 0: errors.append("gop must be positive")
    return errors

def streaming_profile(**kw):
    """CBR + 2s keyframes, the live invariant."""
    base = dict(rate_control="cbr", gop_seconds=2.0, preset="veryfast")
    base.update(kw); return EncodeProfile(**base)

def ffmpeg_args(p, input_path, output_path):
    errs = validate(p)
    if errs: raise ValueError("; ".join(errs))
    args = ["ffmpeg", "-y", "-i", input_path, "-c:v", p.encoder]
    if p.codec == "prores":
        args += ["-profile:v", str(p.profile if p.profile is not None else 3)]
    elif not p.hardware:
        args += ["-preset", p.preset]
    if p.rate_control == "cbr":
        args += ["-b:v", f"{p.bitrate_kbps}k", "-maxrate", f"{p.bitrate_kbps}k",
                 "-bufsize", f"{p.bitrate_kbps*2}k"]
    elif p.rate_control == "vbr":
        args += ["-b:v", f"{p.bitrate_kbps}k"]
        if p.maxrate_kbps: args += ["-maxrate", f"{p.maxrate_kbps}k",
                                     "-bufsize", f"{p.maxrate_kbps*2}k"]
    elif p.rate_control == "crf":
        args += ["-crf", str(p.quality)]
    elif p.rate_control == "cqp" and p.codec != "prores":
        args += ["-qp", str(p.quality)]
    gop = max(1, round(p.gop_seconds * p.fps))
    args += ["-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0"]
    vf = []
    if p.rescale: vf.append(f"scale={p.rescale[0]}:{p.rescale[1]}")
    vf.append(f"format={p.pixel_format}")
    args += ["-vf", ",".join(vf), "-r", str(p.fps)]
    if p.audio_codec:
        args += ["-c:a", p.audio_codec, "-b:a", f"{p.audio_bitrate_kbps}k"]
    if p.container == "mp4": args += ["-movflags", "+faststart"]
    args.append(output_path)
    return args
