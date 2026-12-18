"""Free offline speech or explicitly selected network speech providers."""
import asyncio
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
from src.elevenlabs_tts import synthesize, DEFAULT_VOICE_ID, DEFAULT_MODEL_ID

def ffmpeg_path():
    exe=shutil.which("ffmpeg")
    if exe:return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise RuntimeError("FFmpeg not installed. Run Setup.bat.")

def run(args, **kwargs):
    p=subprocess.run(args,capture_output=True,**kwargs)
    if p.returncode:raise RuntimeError("Media command failed: "+p.stderr.decode("utf-8","replace")[-600:])
    return p

def duration(ffmpeg, path):
    p=subprocess.run([ffmpeg,"-hide_banner","-i",str(path)],capture_output=True)
    match=re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)",p.stderr.decode("utf-8","replace"))
    if not match:raise RuntimeError("Could not measure generated audio.")
    h,m,s=map(float,match.groups())
    return h*3600+m*60+s

VOICES = {"dramatic_male":"en-US-ChristopherNeural","energetic_male":"en-US-GuyNeural","calm_female":"en-US-JennyNeural","deep_male":"en-US-AndrewNeural","storyteller_uk":"en-GB-RyanNeural","dramatic_female":"en-US-AriaNeural"}

def offline_speech(text, target, ffmpeg):
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory); raw=root/"words.txt"; raw.write_text(text,encoding="utf-8");wav=root/"voice.wav"
        if os.name=="nt":
            script=root/"speak.ps1"
            script.write_text("""param([string]$InputFile,[string]$OutputFile)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  $s.SetOutputToWaveFile($OutputFile)
  $s.Speak([IO.File]::ReadAllText($InputFile,[Text.Encoding]::UTF8))
} finally { $s.Dispose() }
""",encoding="ascii")
            run(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script),str(raw),str(wav)],timeout=300)
        elif exe:= (shutil.which("espeak-ng") or shutil.which("espeak")):
            run([exe,"-f",str(raw),"-w",str(wav)],timeout=300)
        elif shutil.which("ffmpeg"):
            # System FFmpeg often ships with libflite; avoid filter path escaping.
            run([ffmpeg,"-y","-f","lavfi","-i","flite=textfile=words.txt:voice=slt",str(wav)],cwd=root,timeout=300)
        else:raise RuntimeError("Install espeak-ng for offline speech on Linux.")
        run([ffmpeg,"-y","-i",str(wav),"-ar","44100","-ac","1","-c:a","libmp3lame",str(target)],timeout=300)

def make_ass(text, seconds, output, portrait=False):
    def timestamp(x):
        cs=round(x*100); h,cs=divmod(cs,360000);m,cs=divmod(cs,6000);s,cs=divmod(cs,100)
        return f"{h}:{m:02}:{s:02}.{cs:02}"
    words=text.split(); groups=[words[i:i+9] for i in range(0,len(words),9)]
    lines=["[Script Info]","ScriptType: v4.00+","PlayResX: 720" if portrait else "PlayResX: 1280","PlayResY: 1280" if portrait else "PlayResY: 720","[V4+ Styles]","Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding","Style: Default,Arial,30,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,2,1,2,65,65,40,1","[Events]","Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    consumed=0
    for group in groups:
        start=seconds*consumed/len(words);consumed+=len(group);end=seconds*consumed/len(words)
        safe=" ".join(group).replace("{","(").replace("}",")").replace(chr(92),"/")
        caption=r"\N".join(textwrap.wrap(safe,48))
        lines.append(f"Dialogue: 0,{timestamp(start)},{timestamp(end)},Default,,0,0,0,,{caption}")
    Path(output).write_text("\n".join(lines)+"\n",encoding="utf-8")

class TTSGenerator:
    def __init__(self,voice="dramatic_male",provider="local",elevenlabs_voice_id=None):
        self.provider=provider;self.voice=VOICES.get(voice,voice);self.voice_id=elevenlabs_voice_id or DEFAULT_VOICE_ID
        self.model=os.getenv("ELEVENLABS_MODEL_ID",DEFAULT_MODEL_ID);self.ffmpeg_exe=ffmpeg_path()
    def cache_key(self,text,format_type):
        return repr((self.provider,self.voice,self.voice_id,self.model,text,format_type,"v1"))
    def generate_sync(self,text,audio,subtitle,format_type):
        target=Path(audio); tmp=target.with_suffix(".tmp.mp3")
        try:
            if self.provider=="local":offline_speech(text,tmp,self.ffmpeg_exe)
            elif self.provider=="edge":
                import edge_tts
                asyncio.run(edge_tts.Communicate(text,self.voice).save(str(tmp)))
            elif self.provider=="elevenlabs":
                synthesize(text,tmp,voice_id=self.voice_id,model_id=self.model,api_key=os.getenv("ELEVENLABS_API_KEY"))
            else:raise ValueError("Unknown speech provider")
            seconds=duration(self.ffmpeg_exe,tmp)
            if seconds<=0:raise RuntimeError("Empty speech audio")
            make_ass(text,seconds,subtitle,format_type=='shorts')
            os.replace(tmp,target)
            return str(target),subtitle,seconds
        finally:tmp.unlink(missing_ok=True)
