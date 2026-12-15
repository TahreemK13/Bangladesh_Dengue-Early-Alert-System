# Cases Forecasting Experiment

## 1. Introduction

This directory contains exploratory dengue case forecasting experiments developed for the Bangladesh Dengue Early Alert System. The experiments investigate whether weekly patient counts can be forecast to support early-warning decisions across Bangladesh's divisions. They compare a naive baseline, SARIMAX and XGBoost for Dhaka, and evaluate a pooled XGBoost model trained on data from all eight divisions against the Dhaka-specific model.

The notebooks, supporting Python modules and experimental outputs are isolated from the main application. Raw data and the completed weekly dataset are shared through the repository-level `data` directory. These experiments are research artifacts, not the production alerting pipeline.

## 2. Directory structure

```text
Bangladesh_Dengue-Early-Alert-System/
├── index.html
├── README.md
├── requirements.txt
├── data/
│   ├── raw/
│   │   ├── cases/
│   │   └── geo/
│   └── processed/
│       ├── weekly_dengue_cases.csv
│       └── weekly_cases_complete.csv   # generated forecasting input
└── Cases Forecasting Experiment/
    ├── README.md                       # this file
    ├── notebooks/
    │   ├── 00_source_inspection.ipynb
    │   ├── 01_model_experimentation_Dhaka.ipynb
    │   ├── 02_model_experimentation_global.ipynb
    │   ├── 03_automation_test.ipynb
    │   └── outputs/
    │       ├── dhaka_model_comparison/
    │       └── global_forecasting/
    └── src/
        ├── dengue_data_preparation.py
        ├── dengue_features.py
        └── dengue_validation.py
```

The generated `weekly_cases_complete.csv` is shown at its intended location; it was not present in the supplied directory listing. Do not overwrite the existing `weekly_dengue_cases.csv` unless explicitly agreed upon by the team.

## 3. Environment setup

The following commands assume Windows PowerShell and VS Code. Run them from the root of the main repository, not from this experiment folder.

If the repository has not already been cloned:

```powershell
git clone https://github.com/TahreemK13/Bangladesh_Dengue-Early-Alert-System.git
cd Bangladesh_Dengue-Early-Alert-System
```

Create and activate a virtual environment (reuse an existing project environment if available):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If activation is blocked by PowerShell policy, commands can instead be run using `.\.venv\Scripts\python.exe` directly. Ensure the notebook kernel is available:

```powershell
python -m pip install ipykernel
```

Open the repository in VS Code, open a notebook and use **Select Kernel** to select the Python interpreter in `.venv`. The environment should include pandas, NumPy, matplotlib, scikit-learn, statsmodels and XGBoost, as required by the notebook imports. Install any missing dependencies in the same environment; do not change the shared requirements file without coordinating with the team.

## 4. Configure portable file paths

Before running any notebook, replace machine-specific absolute paths (such as `C:\\Users\\...`) with paths derived from the repository structure. Add the following setup cell near the beginning of each notebook, before local module imports or file operations.

```python
from pathlib import Path
import sys

# Locate the repository from the notebook's current working directory.
cwd = Path.cwd().resolve()
REPO_ROOT = next(
    (p for p in (cwd, *cwd.parents)
     if (p / 'requirements.txt').is_file()
     and (p / 'data' / 'raw' / 'cases').is_dir()
     and (p / 'Cases Forecasting Experiment').is_dir()),
    None,
)
if REPO_ROOT is None:
    raise FileNotFoundError('Open the notebook from within the project repository.')

EXPERIMENT_ROOT = REPO_ROOT / 'Cases Forecasting Experiment'
RAW_CASES_DIR = REPO_ROOT / 'data' / 'raw' / 'cases'
GEO_DIR = REPO_ROOT / 'data' / 'raw' / 'geo'
PROCESSED_DIR = REPO_ROOT / 'data' / 'processed'
WEEKLY_CASES_PATH = PROCESSED_DIR / 'weekly_cases_complete.csv'
SRC_DIR = EXPERIMENT_ROOT / 'src'
OUTPUT_DIR = EXPERIMENT_ROOT / 'notebooks' / 'outputs'
DHAKA_OUTPUT_DIR = OUTPUT_DIR / 'dhaka_model_comparison'
GLOBAL_OUTPUT_DIR = OUTPUT_DIR / 'global_forecasting'

for directory in (PROCESSED_DIR, DHAKA_OUTPUT_DIR, GLOBAL_OUTPUT_DIR):
    directory.mkdir(parents=True, exist_ok=True)

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

print('Repository:', REPO_ROOT)
print('Weekly input:', WEEKLY_CASES_PATH)
```

This setup works when the kernel starts in the repository root or any of its descendant directories. It also makes local modules such as `dengue_data_preparation`, `dengue_features` and `dengue_validation` importable without copying them into the notebooks directory.

### Reading source data

```python
import pandas as pd

raw_cases = pd.read_csv(
    RAW_CASES_DIR / 'kaggle_daily_division_2022_2025.csv'
)
```

Apply the same pattern to other source files wherever the notebooks reference them. For Excel sources, use `pd.read_excel(RAW_CASES_DIR / filename)`.

### Reading and writing processed data

```python
weekly_complete = pd.read_csv(WEEKLY_CASES_PATH)

# Use this conversion if the CSV contains weekly period ranges such as
# 2022-01-24/2022-01-30 and the modeling code expects W-SUN periods.
weekly_complete['week'] = pd.PeriodIndex(
    weekly_complete['week'].astype(str).str.split('/').str[0],
    freq='W-SUN',
)
```

CSV files do not preserve pandas period dtypes. If a model expects a datetime index rather than periods, follow its existing index preparation logic and verify the weekly frequency before training.

### Writing experiment outputs

```python
# Examples: use the corresponding DataFrame or model from the notebook.
# holdout_metrics.to_csv(DHAKA_OUTPUT_DIR / 'holdout_metrics.csv', index=False)
# global_summary.to_csv(GLOBAL_OUTPUT_DIR / 'global_holdout_summary.csv', index=False)
# global_model.save_model(str(GLOBAL_OUTPUT_DIR / 'global_xgboost.json'))
```

Update all file-reading, file-writing and model-saving calls, including any paths embedded in helper functions. Avoid changing the working directory with `os.chdir()` to make hard-coded paths work.

## 5. Notebook execution order

Run each notebook from top to bottom using **Restart Kernel and Run All** after configuring its paths. Complete each required stage before moving to the next notebook.

| Order | Notebook | Purpose |
| --- | --- | --- |
| 1 | `00_source_inspection.ipynb` | Inspect source data, prepare weekly observations and generate the completed weekly forecasting dataset. |
| 2 | `01_model_experimentation_Dhaka.ipynb` | Train, tune and evaluate the Dhaka-specific forecasting experiments, including naive, SARIMAX and XGBoost approaches. |
| 3 | `02_model_experimentation_global.ipynb` | Train and evaluate the pooled XGBoost model using all divisions and compare its Dhaka performance with the local model. |
| Optional | `03_automation_test.ipynb` | Test reusable pipeline components and experimental automation. |

### Step 1 — Generate the weekly forecasting dataset

Open `00_source_inspection.ipynb` and run the source inspection and data preparation cells. The intended modeling dataset contains weekly observations by division, including patient counts and the weather features used in the experiments (maximum and minimum temperature, rainfall and humidity, where available).

After the completed weekly DataFrame has been generated, save it to the shared processed data directory. If the final DataFrame is named `weekly_complete`, use:

```python
weekly_complete.to_csv(WEEKLY_CASES_PATH, index=False)
assert WEEKLY_CASES_PATH.is_file()
print(f'Saved {len(weekly_complete):,} rows to {WEEKLY_CASES_PATH}')
```

If the week or division identifiers are stored in the index, reset the relevant index before exporting so those identifiers are not lost. Use the actual final DataFrame name if different.

Before continuing, verify that the weekly dataset contains the expected eight divisions, a unique record per division and week, consistent weekly frequency, nonnegative patient counts and appropriately handled missing values. Do not automatically interpret missing surveillance records as zero cases without supporting evidence. Exclude incomplete weeks where required by the modeling methodology.

### Step 2 — Execute the Dhaka experiments

Open `01_model_experimentation_Dhaka.ipynb`. Confirm that the input path points to `WEEKLY_CASES_PATH` and that outputs are directed to `DHAKA_OUTPUT_DIR`.

Run the notebook to reproduce model training, hyperparameter tuning, temporal validation and holdout evaluation. Expected outputs include:

- `validation_metrics.csv` and `holdout_metrics.csv`
- `validation_predictions.csv` and `holdout_predictions.csv`
- `validation_horizon_metrics.csv` and `holdout_horizon_metrics.csv`
- `validation_alert_metrics.csv` and `holdout_alert_metrics.csv`
- `sarimax_tuning.csv`, `xgboost_tuning.csv` and `selection.csv`

### Step 3 — Execute the global forecasting experiments

Open `02_model_experimentation_global.ipynb`. Use the same completed weekly input, direct outputs to `GLOBAL_OUTPUT_DIR`, and update references to the local Dhaka results to use `DHAKA_OUTPUT_DIR`.

Run the notebook to reproduce the pooled XGBoost experiments and the local-versus-global comparison. Compare the models on the same Dhaka evaluation periods, horizons and metrics so the comparison is meaningful.

Expected outputs include:

- `global_division_tuning.csv`, `global_tuning_results.csv`
- `global_validation_predictions.csv`, `global_holdout_predictions.csv`
- `global_holdout_summary.csv`
- `local_vs_global_xgboost.csv`
- `model_comparison_validation.csv`, `model_comparison_holdout.csv`
- `global_xgboost.json` and `model_metadata.json`

### Step 4 — Optional automation testing

Open `03_automation_test.ipynb` to explore reusable data preparation, feature engineering and validation components. This notebook is treated as an experimental test rather than a required prerequisite for reproducing the primary results.

## 6. Reproducibility and troubleshooting

| Issue | Suggested check |
| --- | --- |
| `ModuleNotFoundError` for a package | Confirm the notebook is using the project virtual environment and install the missing dependency there. |
| Local module cannot be imported | Run the path setup cell and verify `SRC_DIR` and `sys.path`. |
| `FileNotFoundError` | Print the relevant `Path` variable and verify the file exists. Generate the weekly dataset before running modeling notebooks. |
| Weekly date parsing or unsupported index errors | Restore the expected weekly dtype and frequency after reading the CSV; check sorting, duplicate weeks and continuity within each division. |
| Missing local-versus-global comparison inputs | Run the Dhaka notebook before the global notebook. |

Preserve the original temporal splits, forecast horizons, random seeds, feature settings and model configurations when reproducing results. Fit preprocessing and tuning only on the appropriate training and validation data; reserve holdout data for final evaluation. Rerunning notebooks may overwrite existing experimental outputs with the same names, so preserve a copy if the original results are needed.

When contributing to Git, stage only the experiment directory and any explicitly agreed shared data additions. Do not commit virtual environments, `__pycache__`, notebook checkpoints, credentials or unrelated team files. Review staged changes before committing.

## 7. Conclusion

These experiments document the evaluation of alternative methods for forecasting dengue patient counts and supporting early-warning decisions. The observed model performance was insufficient to recommend moving forward with the tested forecasting approaches as a replacement for the current alerting method.

The team will continue supporting the established logistic regression alerting system as a simpler estimation approach. As more surveillance and weather data become available, the forecasting methods documented here can be revisited, refined and evaluated against the existing system using consistent temporal validation, holdout evaluation and operational alert metrics.

The notebooks, reusable modules and saved results provide a foundation for future research without introducing experimental dependencies into the current alerting application.
