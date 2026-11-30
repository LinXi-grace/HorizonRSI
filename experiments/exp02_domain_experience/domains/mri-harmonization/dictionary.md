# Multisite structural MRI image-quality measurements

`anatomical_quality.csv` joins two MRIQC tables for the ABIDE collection. Each row is a T1-weighted image, with a release-specific site code and up to three human quality ratings. Labels –1, 0, and 1 denote exclude, doubtful and accept, respectively. Blank ratings are missing. `scan` is an arbitrary row sequence assigned here. No identifying images or demographics accompany this release.

Measurements include contrast-to-noise measures, smoothness (FWHM), voxel spacing, background artefacts, and separate tissue intensity summaries. Comparisons between sites may also reflect differences between sampled subjects. This is cross-sectional data. Consult the accompanying paper for MRIQC definitions and conventions. The source tables are the MRIQC v0.15.2 release under `mriqc/data/csv`, originally assembled for the Esteban et al. study. [Pinned release](https://github.com/nipreps/mriqc/tree/0.15.2/mriqc/data/csv).
