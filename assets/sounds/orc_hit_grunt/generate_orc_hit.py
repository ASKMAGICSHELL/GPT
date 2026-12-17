#!/usr/bin/env python3
"""Procedural, stylized fantasy orc hit grunt; Python standard library only."""
import math, random, struct, wave
from pathlib import Path

SAMPLE_RATE = 48000
DURATION = 1.05
OUTPUT = Path(__file__).with_name("orc_hit_grunt.wav")
SEED = 271828

def smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

def envelope(t):
    attack = smoothstep(t / 0.035)
    first = math.exp(-((t - 0.19) / 0.16) ** 2)
    second = 0.82 * math.exp(-((t - 0.57) / 0.22) ** 2)
    tail = math.exp(-max(0.0, t - 0.72) * 5.8)
    return attack * (first + second) * tail

def synth():
    rng = random.Random(SEED)
    samples = []
    phase = 0.0
    for i in range(int(SAMPLE_RATE * DURATION)):
        t = i / SAMPLE_RATE
        env = envelope(t)
        f0 = 112.0 - 30.0 * smoothstep(t / 0.82) + 2.8 * math.sin(2 * math.pi * 5.1 * t)
        phase += 2.0 * math.pi * f0 / SAMPLE_RATE
        voiced = 0.0
        for h in range(1, 19):
            freq = h * f0
            formant = (1.00 * math.exp(-((freq - 420.0) / 260.0) ** 2)
                     + 0.62 * math.exp(-((freq - 920.0) / 420.0) ** 2)
                     + 0.20 * math.exp(-((freq - 1550.0) / 520.0) ** 2))
            voiced += (formant / (h ** 0.82)) * math.sin(h * phase + 0.13 * math.sin(phase * 0.17))
        noise = rng.uniform(-1.0, 1.0)
        breath_env = (0.22 * math.exp(-((t - 0.075) / 0.09) ** 2)
                    + 0.10 * math.exp(-((t - 0.48) / 0.16) ** 2))
        rough = noise * breath_env
        body = 0.22 * math.sin(2.0 * math.pi * (58.0 - 9.0 * t) * t)
        value = math.tanh(env * (0.72 * voiced + rough + body) * 1.55) * 0.78
        fade = min(1.0, max(0.0, (DURATION - t) / 0.045))
        samples.append(max(-1.0, min(1.0, value * fade)))
    with wave.open(str(OUTPUT), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(b"".join(struct.pack("<h", int(s * 32767)) for s in samples))
    print(f"Created: {OUTPUT}")
    print(f"Format: {SAMPLE_RATE} Hz, mono, 16-bit PCM, {DURATION:.2f} s")

if __name__ == "__main__":
    synth()
