# Automated audio qualification

`fleurs-da_dk-test.json` is the Increment 7a machine-readable qualification report for all 20 mapped Danish candidates. It verifies pinned bytes and PCM structure, decodes each WAV with FFmpeg, measures duration, silence, full-scale samples, integrated loudness, loudness range, and true peak, and applies speaker-diversity gates.

Hard integrity failures prevent selection. Loudness extremes are flags, not automatic language-label rejections: the report identifies individual within-speaker outliers and the quietest/loudest speaker subgroups when the subgroup median spread is material. Human decisions from the one-time review are not inputs to qualification or the deterministic 10-clip selection.

Regenerate the report from the prepared cache with:

```sh
python3 scripts/qualify_fleurs_audio.py
```

The report records the exact candidate and audio-index hashes, rules version, FFmpeg version, measurement method, thresholds, per-clip results, subgroup summaries, and selected candidate IDs. It does not modify the live quiz manifest or source audio.

The current run qualifies all 20 candidates and selects 10 with a `4/3/3` speaker distribution. Speaker groups 1 and 3 are the flagged low/high volume sub-datasets, with median integrated loudness of -39.38 and -18.27 LUFS; group 2 is -28.28 LUFS. The 21.11 LU total spread triggers `normalizationRecommended`. Five group-3 clips also have positive true peak. There are no within-speaker loudness outliers, so no individual clip-listening queue is required.

`five-language-fleurs-test.json` applies the generalized Increment 8 rules to 100 candidates across five languages. It records 87 hard-check passes and the complete failure reasons for the remaining 13; every one of the 15 live selections passes. The report includes per-speaker distributions and the selected clips' reproducible normalization recipes. Derived outputs target -23 LUFS and remain below -1 dBTP, with independent checksums and byte lengths.
