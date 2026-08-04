# Approved manifest fragments

`fleurs-da_dk-test.manifest.json` contains the first completed Danish human-review export. Its 10 clips passed the one-time calibration review and represent all three anonymous speaker groups in a `3/4/3` distribution. The source WAV identities, byte lengths, checksums, license, and attribution remain pinned.

This fragment is not part of the live quiz manifest. It still points to the original, unnormalized FLEURS mirror audio. Review measurements found a stable speaker-correlated level difference of roughly 21 dB and some full-scale samples in the loudest group. The next proof turns these findings into automated qualification and outlier rules. Later language packs will trust pinned dataset labels and will not require individual human approval.
