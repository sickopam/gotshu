import os
from pathlib import Path

test_path = Path("../360-images/Nike Air Force 1 Low Supreme Black/img01.jpg").resolve()
print(test_path)
print("✅ Exists?" , test_path.exists())
print("👀 Readable?", os.access(str(test_path), os.R_OK))
