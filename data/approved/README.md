# Approved manifest fragments

`fleurs-da_dk-test.manifest.json` contains the first completed Danish human-review export. Its 10 clips passed the one-time calibration review and represent all three anonymous speaker groups in a `3/4/3` distribution. The source WAV identities, byte lengths, checksums, license, and attribution remain pinned.

This fragment is not part of the live quiz manifest. It still points to the original, unnormalized FLEURS mirror audio. The completed automated qualification report supersedes its human decisions for future selection: all 20 candidates qualify, and a deterministic `4/3/3` selection is recorded in `data/qualification/fleurs-da_dk-test.json`. The measured 21.11 LU speaker-subgroup spread still makes normalization advisable before live integration. Later language packs will trust pinned dataset labels and will not require individual human approval.

`five-language-fleurs-test.manifest.json` is the automated Increment 8 export. It interleaves three speaker-distinct clips for each of Swedish, Danish, German, US English, and Finnish. Every entry pins the verified remote original, qualification outcome, speaker key, and normalized derivative recipe and integrity. This fragment is the source of the current live server manifest.
