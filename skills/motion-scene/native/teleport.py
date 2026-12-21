"""Teleport invariant, native: open LAN scene transport as pure code.

NDI-like shape without the SDK: a stream announces itself (discovery),
frames travel as sequenced packets with presentation timestamps, and the
receiver reorders them in a jitter buffer against a playout delay.
Sockets are a surface concern; this module owns the wire format, the
buffer discipline, and the bandwidth math.
"""
import json
import struct
from dataclasses import dataclass, asdict

MAGIC = b"NGTP"
VERSION = 1
_ANNOUNCE = struct.Struct(">4sB")          # magic, version
_HEADER = struct.Struct(">IQBI")           # seq u32, pts_ms u64, flags u8, payload_len u32
FLAG_KEYFRAME = 0x01
HEADER_SIZE = _HEADER.size


@dataclass(frozen=True)
class StreamDescriptor:
    name: str
    width: int = 1920
    height: int = 1080
    fps: float = 30.0
    codec: str = "h264"
    bitrate_kbps: int = 8000
    audio_channels: int = 2
    sample_rate: int = 48000

    def __post_init__(self):
        if not self.name:
            raise ValueError("name required")
        for f in ("width", "height", "fps", "bitrate_kbps",
                  "audio_channels", "sample_rate"):
            if getattr(self, f) <= 0:
                raise ValueError(f"{f} must be positive")


def encode_announce(desc: StreamDescriptor) -> bytes:
    """Discovery announce: magic + version + JSON descriptor."""
    body = json.dumps(asdict(desc), separators=(",", ":"),
                      sort_keys=True).encode()
    return _ANNOUNCE.pack(MAGIC, VERSION) + body


def decode_announce(data: bytes) -> StreamDescriptor:
    if len(data) < _ANNOUNCE.size:
        raise ValueError("announce too short")
    magic, version = _ANNOUNCE.unpack_from(data)
    if magic != MAGIC:
        raise ValueError("bad magic")
    if version != VERSION:
        raise ValueError(f"unsupported version {version}")
    return StreamDescriptor(**json.loads(data[_ANNOUNCE.size:]))


@dataclass(frozen=True)
class PacketHeader:
    seq: int
    pts_ms: int
    keyframe: bool
    payload_len: int


def pack_packet(seq: int, pts_ms: int, payload: bytes,
                keyframe: bool = False) -> bytes:
    flags = FLAG_KEYFRAME if keyframe else 0
    return _HEADER.pack(seq & 0xFFFFFFFF, pts_ms, flags, len(payload)) + payload


def unpack_packet(data: bytes):
    """-> (PacketHeader, payload). Raises on truncated/oversized frames."""
    if len(data) < HEADER_SIZE:
        raise ValueError("packet shorter than header")
    seq, pts_ms, flags, payload_len = _HEADER.unpack_from(data)
    payload = data[HEADER_SIZE:]
    if len(payload) != payload_len:
        raise ValueError(
            f"payload_len {payload_len} != actual {len(payload)}")
    return PacketHeader(seq, pts_ms, bool(flags & FLAG_KEYFRAME),
                        payload_len), payload


class Receiver:
    """Jitter buffer: reorder by seq, release in order once a packet's
    playout time (pts + delay) arrives, drop late/duplicate, count loss
    when a gap's playout time passes without the missing packet."""

    def __init__(self, playout_delay_ms: float = 120.0):
        if playout_delay_ms < 0:
            raise ValueError("playout_delay_ms must be >= 0")
        self.delay = float(playout_delay_ms)
        self._buf = {}          # seq -> (pts_ms, payload, keyframe)
        self._next = None       # next seq to release
        self.stats = {"received": 0, "released": 0, "lost": 0,
                      "late": 0, "duplicates": 0}

    def insert(self, seq: int, pts_ms: int, payload: bytes,
               keyframe: bool = False) -> bool:
        self.stats["received"] += 1
        if seq in self._buf:
            self.stats["duplicates"] += 1
            return False
        if self._next is not None and seq < self._next:
            self.stats["late"] += 1
            return False
        self._buf[seq] = (pts_ms, payload, keyframe)
        return True

    def insert_packet(self, data: bytes) -> bool:
        header, payload = unpack_packet(data)
        return self.insert(header.seq, header.pts_ms, payload,
                           header.keyframe)

    def release(self, now_ms: float):
        """Packets due for playout at now_ms, in seq order.
        Each: (seq, pts_ms, payload, keyframe)."""
        out = []
        while self._buf:
            if self._next is None:
                first = min(self._buf)
                if self._buf[first][0] + self.delay > now_ms:
                    break
                self._next = first
            if self._next in self._buf:
                pts, payload, key = self._buf[self._next]
                if pts + self.delay > now_ms:
                    break
                out.append((self._next, pts, payload, key))
                del self._buf[self._next]
                self._next += 1
                self.stats["released"] += 1
            else:
                nxt = min(self._buf)
                if self._buf[nxt][0] + self.delay > now_ms:
                    break       # gap may still fill before playout
                self.stats["lost"] += nxt - self._next
                self._next = nxt
        return out

    @property
    def buffered(self) -> int:
        return len(self._buf)


def bandwidth_mbps(desc: StreamDescriptor) -> float:
    """Wire rate: video bitrate + PCM16 audio."""
    audio = desc.audio_channels * desc.sample_rate * 16 / 1e6
    return desc.bitrate_kbps / 1000.0 + audio


def raw_bandwidth_mbps(desc: StreamDescriptor,
                       bits_per_pixel: float = 12.0) -> float:
    """Uncompressed reference rate (12bpp = 4:2:2 8-bit)."""
    return desc.width * desc.height * desc.fps * bits_per_pixel / 1e6


def headroom(desc: StreamDescriptor, link_mbps: float) -> dict:
    """LAN headroom check: fits = under link, comfortable = <=70% used."""
    if link_mbps <= 0:
        raise ValueError("link_mbps must be positive")
    used = bandwidth_mbps(desc)
    return {"used_mbps": used,
            "headroom_mbps": link_mbps - used,
            "utilization": used / link_mbps,
            "fits": used < link_mbps,
            "comfortable": used <= 0.7 * link_mbps}
