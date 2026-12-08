# Coral bleaching in the Florida Keys

This repository archives the data preparation, modeling, visualizations, and final deliverables for the Florida Keys coral bleaching project. The analysis uses 2,865 matched survey visits from 2005–2026. The map also includes an illustrative 2027 scenario.

- [Live interactive map](https://belladai36.github.io/florida-keys-coral-bleaching/)
- [Final report PDF](report/coral_bleaching_final_report.pdf)
- [Presentation](presentation/Florida_Keys_Coral_Bleaching_With_Interactive_Maps.pptx)

## Project files

| Path | Contents |
| --- | --- |
| `data/raw/` | Compressed snapshots of the two original field survey exports |
| `data/processed/` | Matched survey and colony datasets and the reef-temperature pilot input |
| `docs/` | Source manifests, metadata, data dictionary, and cleaning documentation |
| `scripts/` | Data acquisition, cleaning, model fitting, validation, and plotting |
| `map/` | Standalone HTML, template, R builder, and archived predictions |
| `report/` | LaTeX source, figures, and compiled report |
| `presentation/` and `outputs/` | Slides, animations, diagnostic figures, and cleaning audits |

## Reproduce the main results

Run the commands below from the repository root. The map requires the R package `jsonlite`. The Python analysis uses NumPy, pandas, SciPy, Matplotlib, and Pillow. The download scripts use Requests and Beautiful Soup.

```sh
mkdir -p outputs/rebuilt
Rscript scripts/02_model_development.R data/processed/florida_keys_model_ready.csv outputs/rebuilt
Rscript map/05_interactive_map.R outputs/rebuilt/survey_predictions.csv outputs/rebuilt/interactive-map.html
```

For the additional-predictor analysis, decompress the colony data first:

```sh
gzip -dc data/processed/florida_keys_colonies_merged.csv.gz > data/processed/florida_keys_colonies_merged.csv
Rscript scripts/07_validate_additional_predictors.R data/processed
```

To rebuild the final report, run `latexmk -pdf coral_bleaching_final_report.tex` from `report/`.

## Source data and cleaning

Field observations were provided by the Florida Fish and Wildlife Conservation Commission’s Fish and Wildlife Research Institute (FWC-FWRI) through the [Florida DRM and FRRP survey archive](https://coraldrm.org/DataDownload/DrmDataDownload). The environmental inputs come from NOAA Coral Reef Watch [DHW](https://oceanwatch.pifsc.noaa.gov/erddap/griddap/CRW_dhw_v1_0.html) and [SST](https://oceanwatch.pifsc.noaa.gov/erddap/griddap/CRW_sst_v3_1.html). The annual raw NOAA grids and logger time series live at their sources. This archive keeps their acquisition and matching code, source metadata, and matched analysis inputs. See `docs/noaa_download_manifest.json` for the recorded NOAA requests and the report references for the logger archive.

For a fresh field-to-satellite join, unpack both field exports into `data/raw/`, recreate `data/raw/noaa/` from the NOAA manifest, and run `python3 scripts/clean_merge_coral.py`. Use the archived processed CSV to reproduce the project's fitted models without downloading the gridded data.
