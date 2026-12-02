"""保证无论从哪个目录启动 pytest，都能 import 到 backend/app。"""
import sys
from pathlib import Path

后端根 = Path(__file__).resolve().parent
if str(后端根) not in sys.path:
    sys.path.insert(0, str(后端根))
