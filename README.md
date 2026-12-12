# Maßburg

In MathSheet, open **CalcPlotter → Maßburg** to plot equations. You can also launch the plotter directly with `MathSheet.exe --calcplotter massburg`.

This repository contains the earlier standalone Python application for 2D and 3D plotting. It can run independently of MathSheet.

## Run the standalone application

From the root of this repository, run the following commands in PowerShell.

```powershell
python -m venv env
env\Scripts\python.exe -m pip install -r requirements.txt
env\Scripts\python.exe main.py
```
