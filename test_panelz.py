from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import shutil
import fitz
from PIL import Image
from src.processing import pdf_to_images
from src.long_recap import prepare_job, analyze_job, approve_chapters, state_for, review_stats, render_job, Paused
from src.audio import ffmpeg_path, duration
from src.ocr import executable

def sample(path, tall=False):
    with fitz.open() as doc:
        p=doc.new_page(width=400,height=4000 if tall else 250)
        for y in range(45,int(p.rect.height),350):
            p.insert_text((25,y),"We will build a bridge.", fontsize=21)
        doc.save(path)

class PanelzTests(TestCase):
    def test_tall_pdf(self):
        with TemporaryDirectory() as d:
            root=Path(d);source=root/'scroll.pdf';sample(source,True)
            frames=pdf_to_images(source,root/'frames')
            self.assertGreater(len(frames),4)
            for frame in frames:
                with Image.open(frame) as im:
                    self.assertLessEqual(im.width,1400)
                    self.assertLessEqual(im.height,2600)
    def test_800_manifest(self):
        with TemporaryDirectory() as d:
            root=Path(d);source=root/'sample.pdf';sample(source)
            job=prepare_job(root/'job',[source]*800,'Original comics',5.5,skip_cover=False)
            self.assertEqual(len(job['chapters']),800)
            self.assertEqual(job['words_per_chapter'],60)
    def test_ocr_failure_recovery(self):
        from src.ocr import OCRProcessor
        with TemporaryDirectory() as d, mock.patch('src.ocr.executable',return_value='fake'):
            p=Path(d)/'frame.png';Image.new('RGB',(100,100)).save(p)
            ocr=OCRProcessor()
            with mock.patch.object(ocr,'_read',side_effect=[RuntimeError('native failure'),'Dialogue']) as run:
                self.assertEqual(ocr.extract_text(p)[0]['text'],'Dialogue')
                self.assertEqual(run.call_count,2)
    def test_real_offline_pipeline(self):
        try: executable(); ffmpeg_path()
        except RuntimeError as e:self.skipTest(str(e))
        import os
        if os.name!='nt' and not (shutil.which('espeak') or shutil.which('espeak-ng') or shutil.which('ffmpeg')):self.skipTest('No local speech engine')
        with TemporaryDirectory() as d:
            root=Path(d);one=root/'1.pdf';two=root/'2.pdf';sample(one);sample(two)
            folder=root/'job'
            job=prepare_job(folder,[one,two],'Test',.25,skip_cover=False,model='extractive')
            analyze_job(folder,chapter_limit=1)
            self.assertEqual(review_stats(folder)['drafted'],1)
            analyze_job(folder)
            for c in job['chapters']:
                text=state_for(folder,c)['scenes'][0]['narration'].lower()
                self.assertIn('bridge',text)
            approve_chapters(folder,[1])
            preview=render_job(folder,provider='local',chapter_limit=1)
            self.assertTrue(preview.is_file())
            self.assertFalse((folder/'final_recap_video.mp4').exists())
            approve_chapters(folder,[2])
            final=render_job(folder,provider='local')
            self.assertTrue(final.is_file())
            self.assertGreater(duration(ffmpeg_path(),final),1)
            self.assertEqual(render_job(folder,provider='local'),final)
