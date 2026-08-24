# Verified development environment

Verified on 24 August 2026:

- WSL Linux, x86-64;
- Python 3.14.4;
- Pillow 12.3.0;
- NumPy 2.5.2;
- PyTorch 2.13.0+cpu;
- torchvision 0.28.0+cpu;
- pytest 9.1.1;
- ruff 0.16.4.

No CUDA device was visible in this environment, so the official CPU-only PyTorch wheels are pinned.
This avoids installing unused CUDA libraries and makes the desktop development environment explicit.

Recreate it with:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install -e . --no-deps
```

Verify it with:

```bash
.venv/bin/ruff check .
.venv/bin/pytest
.venv/bin/python -c "import torch, torchvision; print(torch.__version__, torchvision.__version__)"
```

The Raspberry Pi environment will be locked separately because its ARM runtime and benchmarking
controls are part of the experimental variables.

## Agronomist reviewer application

The local reviewer was verified in the same WSL environment with:

- Node.js 24.19.0;
- Astro 7.2.4;
- `@astrojs/node` 11.1.4;
- Sharp 0.35.3;
- TypeScript 6.0.3.

Exact JavaScript dependencies are recorded in `reviewer/package-lock.json`. The production build
runs `astro check` and uses the standalone Node adapter; telemetry is disabled in all package
scripts so validation does not write outside the project workspace.
