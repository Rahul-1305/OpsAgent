import os,sys,subprocess,venv
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
venv_dir=root/".venv"
py=venv_dir/("Scripts/python.exe" if os.name=="nt" else "bin/python")
if not py.exists():venv.EnvBuilder(with_pip=True).create(venv_dir)
subprocess.check_call([str(py),"-m","pip","install","-r","requirements.txt"])
print("OpsAgent: http://127.0.0.1:8002 (Ctrl+C stops the server)",flush=True)
subprocess.call([str(py),"-m","uvicorn","app:app","--host","127.0.0.1","--port","8002"])
