import subprocess
import sys
import os

# خد مكان exe
base_path = os.path.dirname(sys.executable)

ui_path = os.path.join(base_path, "ui.py")

subprocess.run([sys.executable, "-m", "streamlit", "run", ui_path])