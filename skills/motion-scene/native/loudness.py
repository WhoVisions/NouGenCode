"""Loudness measurement, EBU R128 / ITU-R BS.1770 invariants.

Donor: Loudness Dock. Reversed native: K-weighted momentary (400 ms),
short-term (3 s) and gated integrated LUFS, loudness range (LRA),
true-peak estimate, gain-to-target and normalization. Pure code on float
sample lists, mono (list[float]) or interleaved frames (list[tuple]).
YouTube reference target is -14 LUFS integrated.
"""
import math

YOUTUBE_TARGET_LUFS = -14.0
ABS_GATE_LUFS = -70.0
REL_GATE_LU = -10.0        # integrated relative gate
LRA_REL_GATE_LU = -20.0    # LRA relative gate
_OFFSET = -0.691           # BS.1770 calibration offset


def _channels(samples):
    """Normalize input to list of per-channel float lists."""
    if not samples:
        return [[]]
    first = samples[0]
    if isinstance(first, (list, tuple)):
        n = len(first)
        return [[float(fr[c]) for fr in samples] for c in range(n)]
    return [[float(s) for s in samples]]


def _biquad_coeffs(sample_rate):
    """K-weighting pair: high shelf (stage 1) + high-pass (stage 2)."""
    # Stage 1 shelf
    f0, gain_db, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = math.tan(math.pi * f0 / sample_rate)
    vh = 10.0 ** (gain_db / 20.0)
    vb = vh ** 0.4996667741545416
    a0 = 1.0 + k / q + k * k
    shelf = ((vh + vb * k / q + k * k) / a0,
             2.0 * (k * k - vh) / a0,
             (vh - vb * k / q + k * k) / a0,
             2.0 * (k * k - 1.0) / a0,
             (1.0 - k / q + k * k) / a0)
    # Stage 2 high-pass (RLB)
    f0, q = 38.13547087602444, 0.5003270373238773
    k = math.tan(math.pi * f0 / sample_rate)
    a0 = 1.0 + k / q + k * k
    hp = (1.0, -2.0, 1.0,
          2.0 * (k * k - 1.0) / a0,
          (1.0 - k / q + k * k) / a0)
    return shelf, hp


def _run_biquad(x, coeffs):
    b0, b1, b2, a1, a2 = coeffs
    out = [0.0] * len(x)
    x1 = x2 = y1 = y2 = 0.0
    for i, s in enumerate(x):
        y = b0 * s + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out[i] = y
        x2, x1 = x1, s
        y2, y1 = y1, y
    return out


def k_weight(samples, sample_rate=48000):
    """K-weighted per-channel signals (list of channels)."""
    shelf, hp = _biquad_coeffs(sample_rate)
    return [_run_biquad(_run_biquad(ch, shelf), hp)
            for ch in _channels(samples)]


def _block_energies(chans, sample_rate, block_s, hop_s):
    """Mean-square energy (summed over channels) per overlapping block."""
    n = len(chans[0]) if chans else 0
    block = max(1, int(round(block_s * sample_rate)))
    hop = max(1, int(round(hop_s * sample_rate)))
    if n == 0:
        return []
    if n <= block:
        starts = [0]
        block = n
    else:
        starts = list(range(0, n - block + 1, hop))
    # prefix sums of squares per channel for O(1) block energy
    prefixes = []
    for ch in chans:
        pref = [0.0] * (n + 1)
        acc = 0.0
        for i, s in enumerate(ch):
            acc += s * s
            pref[i + 1] = acc
        prefixes.append(pref)
    energies = []
    for st in starts:
        e = sum(p[st + block] - p[st] for p in prefixes) / block
        energies.append(e)
    return energies


def _energy_to_lufs(e):
    if e <= 0.0:
        return float("-inf")
    return _OFFSET + 10.0 * math.log10(e)


def momentary(samples, sample_rate=48000):
    """Momentary loudness series, 400 ms blocks, 75% overlap (LUFS)."""
    chans = k_weight(samples, sample_rate)
    return [_energy_to_lufs(e)
            for e in _block_energies(chans, sample_rate, 0.4, 0.1)]


def short_term(samples, sample_rate=48000):
    """Short-term loudness series, 3 s blocks, 100 ms hop (LUFS)."""
    chans = k_weight(samples, sample_rate)
    return [_energy_to_lufs(e)
            for e in _block_energies(chans, sample_rate, 3.0, 0.1)]


def integrated(samples, sample_rate=48000):
    """Gated integrated loudness (LUFS): absolute -70, relative -10 LU."""
    chans = k_weight(samples, sample_rate)
    energies = _block_energies(chans, sample_rate, 0.4, 0.1)
    kept = [e for e in energies if _energy_to_lufs(e) > ABS_GATE_LUFS]
    if not kept:
        return float("-inf")
    ungated = _energy_to_lufs(sum(kept) / len(kept))
    rel = ungated + REL_GATE_LU
    kept = [e for e in kept if _energy_to_lufs(e) > rel]
    if not kept:
        return float("-inf")
    return _energy_to_lufs(sum(kept) / len(kept))


def _percentile(sorted_vals, pct):
    if not sorted_vals:
        return float("-inf")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = pct / 100.0 * (len(sorted_vals) - 1)
    lo = int(math.floor(rank))
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = rank - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def loudness_range(samples, sample_rate=48000):
    """LRA (LU): 95th - 10th percentile of gated short-term loudness."""
    st = [v for v in short_term(samples, sample_rate)
          if v > ABS_GATE_LUFS]
    if not st:
        return 0.0
    integ = integrated(samples, sample_rate)
    if math.isfinite(integ):
        st = [v for v in st if v > integ + LRA_REL_GATE_LU] or st
    st.sort()
    return _percentile(st, 95) - _percentile(st, 10)


def true_peak(samples):
    """True-peak estimate (linear) via 4x Catmull-Rom interpolation."""
    peak = 0.0
    for ch in _channels(samples):
        n = len(ch)
        for i, s in enumerate(ch):
            peak = max(peak, abs(s))
            if 0 < i < n - 2:
                p0, p1, p2, p3 = ch[i - 1], s, ch[i + 1], ch[i + 2]
                for j in (0.25, 0.5, 0.75):
                    t = j
                    v = 0.5 * ((2 * p1) + (-p0 + p2) * t
                               + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                               + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t)
                    peak = max(peak, abs(v))
    return peak


def true_peak_dbtp(samples):
    p = true_peak(samples)
    return 20.0 * math.log10(p) if p > 0 else float("-inf")


def gain_to_target(integrated_lufs, target=YOUTUBE_TARGET_LUFS):
    """dB of gain to move integrated loudness onto target."""
    if not math.isfinite(integrated_lufs):
        return 0.0
    return target - integrated_lufs


def normalize(samples, target=YOUTUBE_TARGET_LUFS, sample_rate=48000,
              ceiling_dbtp=-1.0):
    """Gain samples to target LUFS, capped by true-peak ceiling.

    Returns (samples, applied_gain_db, limited_by_ceiling). Input shape
    (mono list or frame tuples) is preserved.
    """
    integ = integrated(samples, sample_rate)
    gain_db = gain_to_target(integ, target)
    limited = False
    tp = true_peak_dbtp(samples)
    if math.isfinite(tp) and tp + gain_db > ceiling_dbtp:
        gain_db = ceiling_dbtp - tp
        limited = True
    g = 10.0 ** (gain_db / 20.0)
    if samples and isinstance(samples[0], (list, tuple)):
        out = [tuple(s * g for s in fr) for fr in samples]
    else:
        out = [s * g for s in samples]
    return out, gain_db, limited


def measure(samples, sample_rate=48000, target=YOUTUBE_TARGET_LUFS):
    """Full meter readout as data."""
    integ = integrated(samples, sample_rate)
    mom = momentary(samples, sample_rate)
    st = short_term(samples, sample_rate)
    return {
        "integrated_lufs": integ,
        "momentary_max_lufs": max(mom) if mom else float("-inf"),
        "short_term_max_lufs": max(st) if st else float("-inf"),
        "lra_lu": loudness_range(samples, sample_rate),
        "true_peak_dbtp": true_peak_dbtp(samples),
        "target_lufs": target,
        "gain_to_target_db": gain_to_target(integ, target),
    }
