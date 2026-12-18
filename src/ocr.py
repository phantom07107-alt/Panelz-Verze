"""Isolated Tesseract OCR. A native failure cannot corrupt the Python process."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

def executable():
    locations = [shutil.which("tesseract")]
    if os.name == "nt":
        locations += [str(Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Tesseract-OCR"/"tesseract.exe")]
    for path in locations:
        if path and Path(path).is_file(): return path
    raise RuntimeError("Tesseract not installed. Run Setup.bat or install Tesseract 5.")

class OCRProcessor:
    def __init__(self, strict=True):
        self.exe=executable()
    def _read(self, path, psm):
        proc=subprocess.run([self.exe,str(path),"stdout","-l","eng","--psm",str(psm)],capture_output=True,timeout=90,env={**os.environ,"OMP_THREAD_LIMIT":"2"})
        if proc.returncode:
            raise RuntimeError(proc.stderr.decode("utf-8","replace")[-400:])
        return proc.stdout.decode("utf-8","replace").strip()
    def extract_text(self, image_path):
        try: text=self._read(image_path,11)
        except (RuntimeError, subprocess.TimeoutExpired) as error:
            try:
                with tempfile.TemporaryDirectory() as directory, Image.open(image_path) as image:
                    image.thumbnail((1600,1600))
                    retry=Path(directory)/"retry.png";image.convert("RGB").save(retry)
                    text=self._read(retry,6)
            except Exception as failure:
                raise RuntimeError(f"OCR failed twice on {Path(image_path).name}: {failure}") from error
        return [{"text":line,"is_sfx":False} for line in text.splitlines() if line.strip()]
    def cleanup(self): pass
