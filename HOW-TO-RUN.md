# How to Run This Project

A more detailed version of the quick start in the [README](README.md#-setup-and-installation). Follow the setup section for your OS, then go to [Running the notebooks](#running-the-notebooks).

Use Python 3.11–3.13. CatBoost may not have wheels for 3.14+ yet.

## macOS

**Prerequisites**

```bash
xcode-select --install        # command line tools, includes Git
```

1. Install [Homebrew](https://brew.sh/).
2. Install Python and `libomp`. LightGBM and XGBoost fail to load without `libomp`.

   ```bash
   brew install python@3.12 libomp
   ```

**Setup**

```bash
git clone https://github.com/Break-Through-Tech/Accenture-2A-predict-the-supply-chain-disruptions.git
cd Accenture-2A-predict-the-supply-chain-disruptions

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Windows

**Prerequisites**

- Python 3.12 from [python.org](https://www.python.org/downloads/windows/). In the installer, tick **Add python.exe to PATH**.
- [Git for Windows](https://git-scm.com/download/win)
- [Microsoft Visual C++ Redistributable (x64)](https://aka.ms/vs/17/release/vc_redist.x64.exe), which LightGBM, XGBoost and CatBoost need. Many machines already have it.

**Setup** (PowerShell)

```powershell
git clone https://github.com/Break-Through-Tech/Accenture-2A-predict-the-supply-chain-disruptions.git
cd Accenture-2A-predict-the-supply-chain-disruptions

py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If activation fails with "running scripts is disabled on this system", run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

In Command Prompt (cmd), activate with `.venv\Scripts\activate.bat` instead.

## Linux

**Prerequisites**

Ubuntu / Debian:

```bash
sudo apt update
sudo apt install git python3 python3-venv python3-pip libgomp1
```

Fedora:

```bash
sudo dnf install git python3 python3-pip libgomp
```

`libgomp` is the OpenMP runtime LightGBM and XGBoost need. Most desktop installs already have it.

**Setup**

```bash
git clone https://github.com/Break-Through-Tech/Accenture-2A-predict-the-supply-chain-disruptions.git
cd Accenture-2A-predict-the-supply-chain-disruptions

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If your distro's `python3` is 3.14+, install 3.12 (e.g. `sudo apt install python3.12 python3.12-venv`) and use `python3.12 -m venv .venv`.

## Running the notebooks

With the venv active, run `jupyter notebook` from the repo root and open the `notebooks/` folder. In VS Code, open the repo folder, install the Python and Jupyter extensions, and select the `.venv` kernel.

### Active synthetic-data workflow

Run these notebooks with the kernel working directory set to `notebooks/`:

| Notebook | Purpose | Input / output |
|----------|---------|----------------|
| `05_synthetic_model_a.ipynb` | Forward correlations, feature selection and Model A | Reads `data/synthetic/synthetic_supply_chain_disruption.csv`; writes `data/preprocessed/synthetic_model_ready.csv` and `results/synthetic_model_a/` |
| `06_model_a_tail_techniques.ipynb` | Model A tail-focused comparisons | Reads the synthetic model-ready table and Model A feature lists; writes `results/model_a_tail_techniques/` |
| `07_synthetic_model_b.ipynb` | Model B with historical information | Reads the synthetic data/model-ready table and Model A feature lists; writes `results/synthetic_model_b/` |

The CSV at the repository root has moved to `data/synthetic/synthetic_supply_chain_disruption.csv`. Synthetic notebook readers use `../data/synthetic/synthetic_supply_chain_disruption.csv` from `notebooks/`.

### Archived original-data workflow

The original preparation, EDA, classification/tuning, IID, forward-prediction, delay A/B, policy and coefficient-audit notebooks are in `notebooks/archive_original_data/`. Their `tuning_setup.py` and `next_week_setup.py` helpers are in that same folder. See [the archive guide](notebooks/archive_original_data/README.md) for the notebook inventory.

Run archived notebooks with the kernel working directory set to `notebooks/archive_original_data/`; their paths now use `../../data/` and `../../results/`. Their original sources are under `data/archive/`, derived tables under `data/preprocessed/archive/`, and results under `results/archive/`. Running archived preparation/tuning notebooks can overwrite those historical outputs; saved notebook outputs were preserved during organization.

To come back later, `cd` into the repo, activate the venv (`source .venv/bin/activate` or `.venv\Scripts\Activate.ps1`), and run `jupyter notebook`. After a `git pull`, rerun `pip install -r requirements.txt` in case dependencies changed.

## Troubleshooting

| Problem | OS | Fix |
|---------|----|-----|
| `ModuleNotFoundError` | All | The venv isn't active, or the notebook kernel isn't `.venv` |
| `FileNotFoundError: ../data/...` or `No module named 'tuning_setup'` | All | Use `notebooks/` for active notebooks or `notebooks/archive_original_data/` for archived notebooks |
| CatBoost won't install | All | Use Python 3.12 or 3.13 and recreate `.venv` |
| `Library not loaded: @rpath/libomp.dylib` | macOS | `brew install libomp`, then restart the kernel |
| `python3.12: command not found` | macOS | Run `brew install python@3.12`, or use whichever `python3.x` (3.11–3.13) you have |
| `'python' is not recognized` / `py` not found | Windows | Reinstall Python with **Add python.exe to PATH** ticked |
| `DLL load failed` importing LightGBM, XGBoost or CatBoost | Windows | Install the Visual C++ Redistributable linked above |
| `ensurepip is not available` when creating the venv | Linux | `sudo apt install python3-venv` (or `python3.12-venv`) |
| `libgomp.so.1: cannot open shared object file` | Linux | `sudo apt install libgomp1` / `sudo dnf install libgomp` |
