# Data placeholders

Datasets are not stored unpacked to keep the repository pushable. Use the provided zip to restore the SisFall subset:

1) Unzip `submission/SisFall_subset_data_2025-12-16.zip` into this folder so you get `大创/data/SisFall/ADL` and `大创/data/SisFall/FALL`.
2) (Optional) If you need KFall/MobiAct/UniMiB_SHAR, download them from the official sources and place them under this directory using the same naming convention.

All training/evaluation scripts accept `--data-root 大创/data`.
