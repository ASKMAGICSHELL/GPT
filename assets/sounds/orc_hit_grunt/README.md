# Orc Hit Grunt

Stylized, non-realistic fantasy-game vocalizations for an orc taking a hit.

## Files
- orc_hit_grunt.wav — first version.
- generate_orc_hit.py — first-version synthesis source.
- orc_hit_grunt_v2.wav — deeper, fuller second version.
- generate_orc_hit_v2.py — second-version synthesis source.
- log/ — generation logs and design/discussion notes.

## Regenerate
Requires Python 3 only; no third-party packages:
- First version: python generate_orc_hit.py
- Second version: python generate_orc_hit_v2.py

## Audio specifications
Both files are WAV, signed 16-bit PCM, 48,000 Hz, mono.
- v1: 1.05 seconds; brighter, higher-pitched grunt.
- v2: 1.18 seconds; lower chest voice, subharmonic weight, denser low harmonics.

Each generator uses a fixed random seed for reproducible output.
Every future generation/edit pass should add a timestamped entry under log/ recording the command, output, validation, and relevant user feedback.
