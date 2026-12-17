#!/usr/bin/env python3
"""Version 2: larger, deeper and more resonant stylized orc hit grunt."""
import math, random, struct, wave
from pathlib import Path
SAMPLE_RATE = 48000
DURATION = 1.18
OUTPUT = Path(__file__).with_name("orc_hit_grunt_v2.wav")
SEED = 314159

def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

def envelope(t):
    attack = smoothstep(t / 0.045)
    main = math.exp(-((t - 0.22) / 0.20) ** 2)
    second = 0.72 * math.exp(-((t - 0.66) / 0.25) ** 2)
    decay = math.exp(-max(0.0, t - 0.78) * 4.2)
    return attack * (main + second) * decay

def synth():
    rng = random.Random(SEED)
    frames = []
    phase = sub_phase = 0.0
    for i in range(int(SAMPLE_RATE * DURATION)):
        t = i / SAMPLE_RATE
        env = envelope(t)
        f0 = 76.0 - 27.0 * smoothstep(t / 0.92) + 1.3 * math.sin(2.0 * math.pi * 3.2 * t)
        phase += 2.0 * math.pi * f0 / SAMPLE_RATE
        sub_phase += 2.0 * math.pi * (f0 * 0.5) / SAMPLE_RATE
        voice = 0.0
        for h in range(1, 25):
            freq = h * f0
            formant = (1.25 * math.exp(-((freq - 185.0) / 145.0) ** 2)
                     + 0.72 * math.exp(-((freq - 510.0) / 260.0) ** 2)
                     + 0.24 * math.exp(-((freq - 980.0) / 420.0) ** 2))
            voice += formant / (h ** 0.72) * math.sin(h * phase + 0.10 * math.sin(phase * 0.11))
        chest = 0.30 * math.sin(sub_phase) + 0.17 * math.sin(2.0 * phase)
        growl = 0.13 * math.sin(2.0 * math.pi * (145.0 + 18.0 * math.sin(2.0 * math.pi * 2.1 * t)) * t)
        breath = rng.uniform(-1.0, 1.0)
        breath_shape = 0.15 * math.exp(-((t - 0.085) / 0.11) ** 2) + 0.07 * math.exp(-((t - 0.53) / 0.18) ** 2)
        raw = env * (0.92 * voice + chest + growl + breath * breath_shape)
        value = math.tanh(raw * 1.85) * 0.88
        fade = min(1.0, max(0.0, (DURATION - t) / 0.055))
        frames.append(max(-1.0, min(1.0, value * fade)))
    with wave.open(str(OUTPUT), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(b"".join(struct.pack("<h", int(s * 32767)) for s in frames))
    print(f"Created: {OUTPUT}")
    print(f"Format: {SAMPLE_RATE} Hz, mono, 16-bit PCM, {DURATION:.2f} s")

if __name__ == "__main__":
    synth()
