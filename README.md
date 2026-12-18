# Panelz Verze

**Free, local-first desktop software for turning your own comic PDFs into narrated recap videos.**

Choose hundreds of chapter PDFs, organize them, draft a script locally, inspect and correct it, generate narration, and combine the rendered chapters into one uninterrupted MP4. No subscription is required for the local workflow.

> **Early release (v0.1):** The real offline PDF → OCR → speech → subtitled MP4 pipeline is tested on Linux with synthetic original sample pages. The Windows installer, Ollama text/vision quality, optional live APIs, and a full 400–800-chapter production render still need field testing. The target runtime is an estimate, not a guarantee.

## Install on Windows

1. Download the source ZIP using **Code → Download ZIP**, then extract it.
2. Double-click **Setup.bat**. It checks/installs Python 3.12, Tesseract OCR, FFmpeg and Ollama using Windows Package Manager, installs the Python dependencies, downloads the local Qwen text model, runs tests, and starts the app. Installation may need internet, several GB of downloads, and normal vendor prompts.
3. In future, double-click **Launch.bat**.

If setup reports an error, leave that window open and report the exact error in Issues. Do not share API keys or personal files. Python 3.12 and Windows 10/11 are the intended setup. A GPU helps Ollama but is not required for OCR or rendering.

## Use it

1. Add one PDF per chapter or a folder of PDFs; sort by filename, then check the order.
2. Enter your series title and optionally character background. Only skip the first/last page if they really are a cover/credits.
3. For a first test, select 3 chapters, use 720p and choose a short approximate duration (minimum 0.25 h). For a long job, choose your desired duration such as 5.5 hours.
4. Create a new job in a folder with plenty of free disk space. PDFs stay on disk and are not copied.
5. Analyze the first three chapters. Inspect and edit their scripts and selected images. Approve only accurate narration, then render a preview.
6. Analyze all chapters, review and approve, select a speech provider, then render the final video. The output is `final_recap_video.mp4` in the job folder.
7. Pause safely between operations, and use **Open saved job** to resume after closing. Keep the original PDFs and job folder unchanged.

### Free and optional services

| Component | Default | Other options |
|---|---|---|
| PDF processing | Local PyMuPDF; bounded image crops | Landscape and portrait output |
| OCR | Local Tesseract (English), subprocess retries | Review uncertain/blank dialogue manually |
| Script | Local Ollama `qwen2.5:3b` | Enter `extractive` for model-free OCR drafts that require editing |
| Vision | Off | Optional `qwen2.5vl:3b`: download from the setup tab |
| Narration | Offline Windows SAPI; Linux eSpeak or FFmpeg/flite | Edge-TTS online; ElevenLabs with your own API key |
| Rendering | Local FFmpeg H.264/AAC, approximate word-timed subtitles | 720p/1080p, landscape/portrait |
| Publishing | Nothing is uploaded | Uplika local manifest or optional unpublished draft after confirmation |

The local voice is basic compared with premium neural voices. Edge-TTS is an unofficial online integration, and ElevenLabs and Uplika are third-party services with their own terms, prices, quotas, and availability. They are **not** promised to be free. Live Uplika OAuth and upload functionality is experimental; if incompatible, use the manifest and upload manually. No public post is ever made automatically.

### Linux

Install Python 3.12, Tkinter, Tesseract English data, FFmpeg with H.264/ASS support, eSpeak-ng, and optionally Ollama from their official sources. In a terminal:
```sh
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-optional.txt  # optional online integrations
ollama pull qwen2.5:3b                    # only for AI narration
python -m unittest discover -v
python desktop_app.py
```

### Reliability and limitations

- Supports an 800-entry job manifest; no hard-coded chapter ceiling. Processes one PDF page and a small group of frames at a time.
- Long webtoon strips are rasterized in bounded, chronological overlapping crops. OCR runs in a separate process with a smaller-image retry. Errors are shown rather than silently dropping frames.
- Page groups, script approvals and rendered scenes are checkpointed on disk. Keep source files unchanged; failures can be retried.
- One representative image per narration scene, not every panel. Static framing with letterboxing; no advanced camera animation yet.
- AI text and visual models can hallucinate or omit context, especially with 3B models. Check story accuracy. Blank/difficult scenes need manual narration. Captions are approximate word-group timings, not exact speech alignment.
- A 4–7 hour video at 145 words/minute needs approximately 35,000–61,000 words. Model output, selected material, and speech rate determine real runtime. Several hours or days of processing and tens of GB of intermediate files may be needed. Uplika may reject videos above its file-size/platform limits.
- No personal files or API keys are bundled. Local OCR and Ollama run on your machine; online voice providers receive approved narration and Uplika receives only the video and metadata you choose to upload.

## Development and verification

```sh
python -m unittest discover -v
```

Tests cover 800 entries, long-strip rasterization, isolated OCR retry, genuine two-chapter OCR/offline speech/FFmpeg rendering and resume, plus mocked ElevenLabs and Uplika contract/manifest checks. Tests never spend API credits or publish. Real integration tests require local Tesseract, FFmpeg and offline speech availability; skips indicate missing dependencies.

## Credits and license

Original implementation of the Panelz Verze workflow, inspired by the comic recap software category and by [ManhwaForge](https://github.com/allwin-antony/ManhwaForge). This repository does not redistribute its upstream source. Thanks to [Ollama](https://github.com/ollama/ollama), [Tesseract](https://github.com/tesseract-ocr/tesseract), [PyMuPDF](https://github.com/pymupdf/PyMuPDF), [FFmpeg](https://ffmpeg.org/), [ElevenLabs](https://github.com/elevenlabs/elevenlabs-python) and [Uplika](https://github.com/uplika/uplika-mcp). Dependencies and model weights retain their own licenses. Panelz Verze code is licensed under AGPL-3.0; see LICENSE.

Only process and publish comics you own or are authorized to use. The software does not download comics or provide rights to reproduce third-party artwork or stories. Respect publishing-platform policies, rights and synthetic media disclosure rules.
