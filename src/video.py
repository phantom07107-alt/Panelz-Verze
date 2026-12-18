"""Bounded, consistent H.264/AAC scene rendering."""
from pathlib import Path
import shutil
import tempfile
from src.audio import ffmpeg_path, run, duration

class VideoEditor:
    def __init__(self,fps=24,resolution=(1280,720)):
        self.fps=fps;self.resolution=resolution;self.ffmpeg_exe=ffmpeg_path()
    def render_segment_clip(self,image,audio,output,srt_path=None):
        w,h=self.resolution
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            filters=f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x141822,setsar=1"
            if srt_path:
                shutil.copyfile(srt_path,root/"captions.ass")
                filters+=",ass=captions.ass"
            run([self.ffmpeg_exe,"-y","-loop","1","-framerate",str(self.fps),"-i",str(Path(image).resolve()),"-i",str(Path(audio).resolve()),"-vf",filters,"-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-threads","3","-c:a","aac","-b:a","128k","-ar","44100","-ac","2","-shortest","-movflags","+faststart",str(Path(output).resolve())],cwd=root,timeout=1800)
            return True
