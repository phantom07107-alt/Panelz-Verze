"""Panelz Verze: local Windows desktop workflow for long recap projects."""
import os
from pathlib import Path
import json
import queue
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

from PIL import Image, ImageTk
from src.long_recap import (prepare_job, read_json, natural_key, analyze_job, render_job,
    state_for, review_stats, update_scene, approve_chapters, Paused, atomic_json)

ROOT=Path(__file__).resolve().parent

class Studio(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('Panelz Verze');self.geometry('1160x760');self.minsize(960,650)
        self.configure(bg='#111827');self.files=[];self.job_dir=None;self.job=None;self.worker=None;self.stop=threading.Event();self.events=queue.Queue();self.photo=None;self.active_scene=None
        self.style=ttk.Style(self);self.style.theme_use('clam')
        self.style.configure('.',font=('Segoe UI',10),background='#111827',foreground='#E5E7EB',fieldbackground='#1F2937')
        self.style.configure('TFrame',background='#111827');self.style.configure('TLabel',background='#111827',foreground='#E5E7EB')
        self.style.configure('Header.TLabel',font=('Segoe UI',22,'bold'),foreground='#F9FAFB')
        self.style.configure('Muted.TLabel',foreground='#A5B4C5');self.style.configure('TButton',background='#263549',foreground='#F9FAFB',padding=7)
        self.style.map('TButton',background=[('active','#3E5068'),('disabled','#1D2939')]);self.style.configure('Accent.TButton',background='#2563EB',foreground='white',font=('Segoe UI',10,'bold'))
        self.style.map('Accent.TButton',background=[('active','#1D4ED8'),('disabled','#263549')]);self.style.configure('TEntry',fieldbackground='#1F2937',foreground='#F9FAFB',insertcolor='white')
        self.style.configure('TCombobox',fieldbackground='#1F2937',foreground='#F9FAFB',selectbackground='#1F2937',selectforeground='#F9FAFB');self.style.map('TCombobox',fieldbackground=[('readonly','#1F2937')],foreground=[('readonly','#F9FAFB')]);self.style.configure('TNotebook',background='#111827',borderwidth=0);self.style.configure('TNotebook.Tab',background='#1F2937',foreground='#CDD7E4',padding=(17,10));self.style.map('TNotebook.Tab',background=[('selected','#2563EB')],foreground=[('selected','white')]);self.style.configure('Treeview',background='#1F2937',fieldbackground='#1F2937',foreground='#E5E7EB',rowheight=27);self.style.configure('Treeview.Heading',background='#29374A',foreground='#F9FAFB');self.style.map('Treeview',background=[('selected','#2563EB')]);self.style.configure('Horizontal.TProgressbar',background='#2563EB',troughcolor='#29374A',bordercolor='#29374A')
        self.option_add('*TCombobox*Listbox.background','#1F2937');self.option_add('*TCombobox*Listbox.foreground','#F9FAFB')
        top=ttk.Frame(self,padding=(22,16,22,10));top.pack(fill='x');ttk.Label(top,text='Panelz Verze',style='Header.TLabel').pack(side='left');ttk.Button(top,text='Open saved job',command=self.open_job).pack(side='right')
        self.job_label=ttk.Label(self,text='No job selected',style='Muted.TLabel',padding=(22,0));self.job_label.pack(fill='x')
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=14,pady=8)
        self.setup=ttk.Frame(self.tabs,padding=16);self.review=ttk.Frame(self.tabs,padding=16);self.render=ttk.Frame(self.tabs,padding=16)
        self.tabs.add(self.setup,text='1   Chapters & settings');self.tabs.add(self.review,text='2   Review scripts');self.tabs.add(self.render,text='3   Render & publish')
        self.build_setup();self.build_review();self.build_render()
        bottom=ttk.Frame(self,padding=(22,4,22,16));bottom.pack(fill='x',before=self.tabs,side='bottom');self.progress=ttk.Progressbar(bottom,mode='determinate');self.progress.pack(fill='x');status_line=ttk.Frame(bottom);status_line.pack(fill='x',pady=(7,0));self.status=tk.StringVar(value='Ready');ttk.Label(status_line,textvariable=self.status,wraplength=850).pack(side='left');self.pause_button=ttk.Button(status_line,text='Pause after current step',command=self.pause,state='disabled');self.pause_button.pack(side='right')
        self.protocol('WM_DELETE_WINDOW',self.close);self.after(150,self.poll)

    def build_setup(self):
        a=self.setup;a.columnconfigure(0,weight=3);a.columnconfigure(1,weight=2);a.rowconfigure(1,weight=1)
        toolbar=ttk.Frame(a);toolbar.grid(row=0,column=0,sticky='ew',columnspan=2,pady=(0,10));ttk.Button(toolbar,text='Add chapter PDFs',style='Accent.TButton',command=self.add_files).pack(side='left');ttk.Button(toolbar,text='Add folder of PDFs',command=self.add_folder).pack(side='left',padx=6);ttk.Button(toolbar,text='Sort by filename',command=self.sort_files).pack(side='left');ttk.Button(toolbar,text='Remove selected',command=self.remove_files).pack(side='left',padx=6)
        self.filelist=ttk.Treeview(a,columns=('number','name'),show='headings',selectmode='extended');self.filelist.heading('number',text='#');self.filelist.heading('name',text='Chapter PDF — ordered as shown');self.filelist.column('number',width=60,stretch=False);self.filelist.column('name',width=470);self.filelist.grid(row=1,column=0,sticky='nsew',padx=(0,10));
        scroll=ttk.Scrollbar(a,orient='vertical',command=self.filelist.yview);self.filelist.configure(yscrollcommand=scroll.set);scroll.grid(row=1,column=0,sticky='nse',padx=(0,10))
        settings=ttk.Frame(a);settings.grid(row=1,column=1,sticky='nsew',padx=(13,0));settings.columnconfigure(0,weight=1)
        self.title_var=tk.StringVar(value='');self.hours=tk.StringVar(value='1.0');self.model=tk.StringVar(value='qwen2.5:3b');self.vision=tk.BooleanVar(value=False);self.vision_model=tk.StringVar(value='qwen2.5vl:3b');self.resolution=tk.StringVar(value='720p');self.skip_cover=tk.BooleanVar(value=False);self.skip_end=tk.BooleanVar(value=False)
        for label,var in [('Series title',self.title_var),('Target runtime (hours, approximate)',self.hours),('Text model (or extractive for manual review)',self.model)]:
            ttk.Label(settings,text=label).pack(anchor='w',pady=(5,3));ttk.Entry(settings,textvariable=var).pack(fill='x')
        ttk.Label(settings,text='Story background / character names (optional)').pack(anchor='w',pady=(10,3));self.context=tk.Text(settings,height=4,wrap='word',bg='#1F2937',fg='#F9FAFB',insertbackground='white',relief='flat',padx=8,pady=6);self.context.pack(fill='x')
        ttk.Checkbutton(settings,text='Skip first page of each chapter (cover)',variable=self.skip_cover).pack(anchor='w',pady=(7,0));ttk.Checkbutton(settings,text='Skip final page (only if credits)',variable=self.skip_end).pack(anchor='w')
        ttk.Checkbutton(settings,text='Optional AI vision on representative frames',variable=self.vision).pack(anchor='w',pady=(7,3));ttk.Entry(settings,textvariable=self.vision_model).pack(fill='x');ttk.Button(settings,text='Install selected vision model (optional)',command=self.install_vision).pack(anchor='w',pady=4)
        ttk.Label(settings,text='Video quality').pack(anchor='w',pady=(3,2));ttk.Combobox(settings,textvariable=self.resolution,state='readonly',values=['720p','1080p','720p portrait','1080p portrait']).pack(fill='x');ttk.Label(settings,text='720p is recommended for long jobs on a 16 GB PC.\nThe model estimates length; no invented content or padding.',style='Muted.TLabel',wraplength=330).pack(anchor='w',pady=(6,0))
        buttons=ttk.Frame(a);buttons.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(12,0));self.count=ttk.Label(buttons,text='0 chapters',style='Muted.TLabel');self.count.pack(side='left');ttk.Button(buttons,text='Move up',command=lambda:self.move_file(-1)).pack(side='left',padx=8);ttk.Button(buttons,text='Move down',command=lambda:self.move_file(1)).pack(side='left');ttk.Button(buttons,text='Create new job',style='Accent.TButton',command=self.new_job).pack(side='right')

    def build_review(self):
        a=self.review;bar=ttk.Frame(a);bar.pack(fill='x',pady=(0,10));ttk.Button(bar,text='Analyze first 3 chapters',command=lambda:self.analyze(3)).pack(side='left');ttk.Button(bar,text='Analyze all / resume',style='Accent.TButton',command=lambda:self.analyze(None)).pack(side='left',padx=7);ttk.Button(bar,text='Refresh',command=self.refresh_review).pack(side='left');ttk.Button(bar,text='Export script',command=self.export_script).pack(side='right');self.stats=ttk.Label(a,text='Select a saved job to begin.',style='Muted.TLabel');self.stats.pack(fill='x',pady=(0,10))
        pane=ttk.Panedwindow(a,orient='horizontal');pane.pack(fill='both',expand=True);left=ttk.Frame(pane);right=ttk.Frame(pane,padding=(10,0));pane.add(left,weight=1);pane.add(right,weight=2)
        self.chapters=ttk.Treeview(left,columns=('ch','status'),show='headings',selectmode='browse');self.chapters.heading('ch',text='Chapter');self.chapters.heading('status',text='Status');self.chapters.column('ch',width=260);self.chapters.column('status',width=90);self.chapters.pack(side='left',fill='both',expand=True); chapter_scroll=ttk.Scrollbar(left,orient='vertical',command=self.chapters.yview);chapter_scroll.pack(side='right',fill='y');self.chapters.configure(yscrollcommand=chapter_scroll.set);self.chapters.bind('<<TreeviewSelect>>',self.select_chapter)
        self.scene_strip=ttk.Combobox(right,state='readonly');self.scene_strip.pack(fill='x');self.scene_strip.bind('<<ComboboxSelected>>',self.select_scene)
        scene_row=ttk.Frame(right);scene_row.pack(fill='both',expand=True,pady=8);self.preview=ttk.Label(scene_row,text='Select a chapter and scene',anchor='center');self.preview.pack(side='left',fill='both',expand=False,padx=(0,12));self.script=tk.Text(scene_row,height=10,wrap='word',bg='#1F2937',fg='#F9FAFB',insertbackground='white',font=('Segoe UI',12),relief='flat',padx=10,pady=10);self.script.pack(side='left',fill='both',expand=True)
        ttk.Label(right,text='Review the selected scene. Change its narration if needed, then save it.',style='Muted.TLabel',wraplength=550).pack(fill='x');actions=ttk.Frame(right);actions.pack(fill='x',pady=8);ttk.Button(actions,text='Save scene edit',command=self.save_scene).pack(side='left');ttk.Button(actions,text='Approve chapter',command=self.approve_current).pack(side='left',padx=5);ttk.Button(actions,text='Approve all drafted chapters…',command=self.approve_all).pack(side='right')

    def build_render(self):
        a=self.render;ttk.Label(a,text='One final video',style='Header.TLabel').pack(anchor='w');ttk.Label(a,text='Chapters render as resumable parts; the app combines them into one MP4. You can pause between steps.',style='Muted.TLabel',wraplength=880).pack(anchor='w',pady=(5,18))
        self.provider=tk.StringVar(value='Local (free, offline)');self.key=tk.StringVar(value=os.getenv('ELEVENLABS_API_KEY',''));self.voice_id=tk.StringVar(value='JBFqnCBsd6RMkjVDRZzb');self.edge_voice=tk.StringVar(value='dramatic_male');self.caption_var=tk.StringVar(value='');self.post_title=tk.StringVar(value='Manhwa recap')
        settings=ttk.Frame(a);settings.pack(fill='x');settings.columnconfigure(1,weight=1)
        ttk.Label(settings,text='Narration provider').grid(row=0,column=0,sticky='w',pady=6);ttk.Combobox(settings,textvariable=self.provider,values=['Local (free, offline)','ElevenLabs','Edge-TTS (online)'],state='readonly').grid(row=0,column=1,sticky='ew',padx=12)
        ttk.Label(settings,text='ElevenLabs API key (session only)').grid(row=1,column=0,sticky='w',pady=6);ttk.Entry(settings,textvariable=self.key,show='•').grid(row=1,column=1,sticky='ew',padx=12)
        ttk.Label(settings,text='ElevenLabs voice ID').grid(row=2,column=0,sticky='w',pady=6);ttk.Entry(settings,textvariable=self.voice_id).grid(row=2,column=1,sticky='ew',padx=12)
        ttk.Label(settings,text='Edge voice preset').grid(row=3,column=0,sticky='w',pady=6);ttk.Combobox(settings,textvariable=self.edge_voice,state='readonly',values=['dramatic_male','energetic_male','calm_female','deep_male','storyteller_uk','dramatic_female']).grid(row=3,column=1,sticky='ew',padx=12)
        self.cost=ttk.Label(a,text='Approve scripts to estimate narration length and characters.',style='Muted.TLabel',wraplength=900);self.cost.pack(anchor='w',pady=14)
        row=ttk.Frame(a);row.pack(fill='x');ttk.Button(row,text='Render final video / resume',style='Accent.TButton',command=self.start_render).pack(side='left');ttk.Button(row,text='Render first 3 preview',command=lambda:self.start_render(preview=True)).pack(side='left',padx=7);ttk.Button(row,text='Play final MP4',command=self.play).pack(side='left',padx=7);ttk.Button(row,text='Open job folder',command=self.open_folder).pack(side='left')
        ttk.Separator(a).pack(fill='x',pady=20);ttk.Label(a,text='YouTube publishing draft',font=('Segoe UI',15,'bold')).pack(anchor='w');ttk.Label(a,text='Create a local manifest; public publishing is never automatic. Uplika may have upload-size limits.',style='Muted.TLabel',wraplength=850).pack(anchor='w',pady=6)
        ttk.Label(a,text='YouTube title').pack(anchor='w');ttk.Entry(a,textvariable=self.post_title).pack(fill='x',pady=(2,5));ttk.Label(a,text='Description').pack(anchor='w');ttk.Entry(a,textvariable=self.caption_var).pack(fill='x',pady=(2,6));draft=ttk.Frame(a);draft.pack(fill='x');ttk.Button(draft,text='Prepare Uplika manifest',command=self.prepare_publish).pack(side='left');ttk.Button(draft,text='Create online draft…',command=self.online_draft).pack(side='left',padx=7);ttk.Button(draft,text='Open Uplika dashboard',command=lambda:webbrowser.open('https://uplika.com/dashboard/connections')).pack(side='left')

    def busy(self):return self.worker is not None and self.worker.is_alive()
    def guarded(self):
        if self.busy():messagebox.showinfo('Job running','Pause or wait for the current task.');return False
        return True
    def add_files(self):
        if not self.guarded():return
        for f in filedialog.askopenfilenames(title='Choose chapter PDFs',filetypes=[('PDF documents','*.pdf')]):
            if f not in self.files:self.files.append(f)
        self.refresh_files()
    def add_folder(self):
        if not self.guarded():return
        folder=filedialog.askdirectory(title='Folder containing chapter PDFs')
        if folder:
            for f in sorted(Path(folder).glob('*.pdf'),key=natural_key):
                if str(f) not in self.files:self.files.append(str(f))
            self.refresh_files()
    def sort_files(self):
        if self.guarded():self.files.sort(key=natural_key);self.refresh_files()
    def remove_files(self):
        if self.guarded():
            for idx in sorted([int(x) for x in self.filelist.selection()],reverse=True):del self.files[idx]
            self.refresh_files()
    def move_file(self,direction):
        if not self.guarded():return
        sel=self.filelist.selection()
        if len(sel)!=1:return
        i=int(sel[0]);j=i+direction
        if 0<=j<len(self.files):self.files[i],self.files[j]=self.files[j],self.files[i];self.refresh_files();self.filelist.selection_set(str(j))
    def refresh_files(self):
        self.filelist.delete(*self.filelist.get_children())
        for i,f in enumerate(self.files):self.filelist.insert('','end',iid=str(i),values=(i+1,Path(f).name))
        self.count.config(text=f'{len(self.files)} chapters selected')
    def new_job(self):
        if not self.guarded():return
        if not self.files:messagebox.showerror('No PDFs','Add your chapter PDFs first.');return
        parent=filedialog.askdirectory(title='Choose folder where the new video job will be saved')
        if not parent:return
        from datetime import datetime
        folder=Path(parent)/('Panelz_Verze_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
        try:
            self.job=prepare_job(folder,self.files,self.title_var.get(),float(self.hours.get()),self.skip_cover.get(),self.skip_end.get(),self.model.get(),self.vision_model.get() if self.vision.get() else '',self.context.get('1.0','end'),self.resolution.get());self.job_dir=folder
            self.set_job();self.tabs.select(self.review);messagebox.showinfo('Job ready',f'{len(self.files)} chapters queued.\nEstimated target: {self.job["words_per_chapter"]} words per chapter.\nStart with the first 3 chapters or analyze all.')
        except Exception as e:messagebox.showerror('Cannot create job',str(e))
    def open_job(self):
        if not self.guarded():return
        folder=filedialog.askdirectory(title='Select the saved Panelz Verze job folder')
        if not folder:return
        try:
            job=read_json(Path(folder)/'job.json')
            if not job or 'chapters' not in job:raise ValueError('This is not a saved Panelz Verze job.')
            self.job=job;self.job_dir=Path(folder);self.files=[x['pdf'] for x in job['chapters']];self.refresh_files();self.title_var.set(job['title']);self.hours.set(str(job['hours']));self.model.set(job['model']);self.vision.set(bool(job.get('vision_model')));self.vision_model.set(job.get('vision_model') or 'qwen2.5vl:3b');self.resolution.set(job['resolution']);self.set_job();self.tabs.select(self.review)
        except Exception as e:messagebox.showerror('Cannot open job',str(e))
    def set_job(self):
        self.job_label.config(text=f'{self.job["title"]}  •  {len(self.job["chapters"])} chapters  •  {self.job_dir}');self.post_title.set(self.job['title']+' – Manhwa recap');self.refresh_review();self.status.set('Job loaded. Analysis settings were saved when the job was created.')
    def start_worker(self,fn,success):
        if not self.guarded():return
        self.stop.clear();self.progress['value']=0;self.pause_button.config(state='normal');self.status.set('Working…')
        # Success label is sent only after fn has finished.
        def actual():
            try:
                result=fn();self.events.put(('done',success,result))
            except Paused as e:self.events.put(('paused',str(e)))
            except Exception as e:self.events.put(('error',str(e)))
        self.worker=threading.Thread(target=actual,daemon=True);self.worker.start()
    def notify(self,stage,current,total,message):self.events.put(('progress',current,total,message))
    def poll(self):
        try:
            while True:
                e=self.events.get_nowait();tag=e[0]
                if tag=='progress':self.progress['maximum']=max(1,e[2]);self.progress['value']=e[1];self.status.set(e[3])
                elif tag=='confirm':
                    review, event, answer=e[1:]
                    handles='\n'.join(f"{r.get('platform')}: {r.get('handle')}" for r in review['accounts'])
                    answer.append(messagebox.askyesno('Confirm Uplika draft upload',f"Upload this video as an unpublished draft?\n\n{handles}\n\n{review['draft']['content']}"));event.set()
                elif tag in ('done','error','paused'):
                    self.pause_button.config(state='disabled');self.status.set(e[1]);self.refresh_review()
                    if tag=='error':messagebox.showerror('Job stopped — you can resume',e[1])
                    elif tag=='done':messagebox.showinfo('Complete',e[1]+(f'\n{e[2]}' if e[2] else ''))
        except queue.Empty:pass
        self.after(150,self.poll)
    def pause(self):self.stop.set();self.status.set('Pause requested. Finishing the current operation safely…')
    def analyze(self,limit):
        if not self.job_dir:messagebox.showinfo('Create a job','Add chapter PDFs and create or open a job first.');return
        folder=self.job_dir;self.start_worker(lambda:analyze_job(folder,self.notify,self.stop,limit),'Analysis finished. Review the generated scripts.')
    def install_vision(self):
        if not self.guarded():return
        model=self.vision_model.get().strip()
        if not model:return
        if not model.replace(':','').replace('.','').replace('-','').replace('/','').isalnum():messagebox.showerror('Invalid model','Use a valid Ollama model name.');return
        if not messagebox.askyesno('Download model',f'Download {model}? This may require several GB and take time. The vision model is optional.'):return
        def work():
            exe=shutil.which('ollama')
            if not exe:raise RuntimeError('Ollama command not found. Reopen this app after installing Ollama.')
            p=subprocess.Popen([exe,'pull',model],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
            for line in p.stdout:
                if self.stop.is_set():p.terminate();p.wait();raise Paused('Model download paused.')
                if line.strip():self.notify('model',0,1,line.strip()[-200:])
            if p.wait()!=0:raise RuntimeError('Ollama model download failed.')
        self.start_worker(work,'Vision model downloaded. Enable it when creating a new job.')
    def refresh_review(self):
        if not self.job_dir:return
        sel=self.chapters.selection();self.chapters.delete(*self.chapters.get_children())
        for c in self.job['chapters']:
            st=state_for(self.job_dir,c);status='Approved' if st.get('approved') else ('Review' if st.get('scenes') is not None else 'Pending');self.chapters.insert('','end',iid=str(c['id']),values=(f'{c["id"]}. {c["name"]}',status))
        stat=review_stats(self.job_dir);msg=f'{stat["drafted"]}/{stat["chapters"]} drafted   •   {stat["approved"]} approved   •   {stat["words"]:,} words   •   ~{stat["estimated_hours"]:.2f} h at 145 wpm'
        self.stats.config(text=msg);self.cost.config(text=msg+f'\nApproximate ElevenLabs text characters: {stat["characters"]:,}. Credit usage depends on model and plan. Check your account quota before rendering.')
        if sel and self.chapters.exists(sel[0]):self.chapters.selection_set(sel[0])
    def select_chapter(self,_=None):
        if not self.job_dir or not self.chapters.selection():return
        i=int(self.chapters.selection()[0]);state=state_for(self.job_dir,self.job['chapters'][i-1]);scenes=state.get('scenes') or []
        self.scene_strip['values']=[f'Scene {n+1} — source group {s["page"]}' for n,s in enumerate(scenes)];self.active_scene=None
        if scenes:self.scene_strip.current(0);self.select_scene()
        else:self.scene_strip.set('');self.script.delete('1.0','end');self.preview.config(image='',text='Awaiting analysis')
    def select_scene(self,_=None):
        if not self.chapters.selection():return
        i=int(self.chapters.selection()[0]);n=self.scene_strip.current()
        if n<0:return
        state=state_for(self.job_dir,self.job['chapters'][i-1]);s=state['scenes'][n];self.active_scene=(i,n);self.script.delete('1.0','end');self.script.insert('1.0',s['narration'])
        try:
            with Image.open(s['image']) as im:
                im.thumbnail((230,375));self.photo=ImageTk.PhotoImage(im.copy());self.preview.config(image=self.photo,text='')
        except Exception:self.preview.config(image='',text='Image unavailable')
    def save_scene(self):
        if not self.active_scene or not self.guarded():return
        try:update_scene(self.job_dir,*self.active_scene,self.script.get('1.0','end'));self.refresh_review();self.status.set('Scene saved. Re-approve chapter when ready.')
        except Exception as e:messagebox.showerror('Cannot save',str(e))
    def approve_current(self):
        if not self.guarded() or not self.chapters.selection():return
        i=int(self.chapters.selection()[0]);
        try:approve_chapters(self.job_dir,[i]);self.refresh_review();self.status.set('Chapter approved.')
        except Exception as e:messagebox.showerror('Cannot approve',str(e))
    def approve_all(self):
        if not self.guarded() or not self.job_dir:return
        ids=[c['id'] for c in self.job['chapters'] if state_for(self.job_dir,c).get('scenes') is not None]
        if not ids:return
        if messagebox.askyesno('Approve scripts',f'Approve all {len(ids)} drafted chapters? Only do this after reviewing narration for accuracy and rights to use the material.'):
            try:approve_chapters(self.job_dir,ids);self.refresh_review()
            except Exception as e:messagebox.showerror('Cannot approve',str(e))
    def export_script(self):
        if not self.job_dir:return
        path=self.job_dir/'all_chapter_scripts.txt';lines=[]
        for c in self.job['chapters']:
            st=state_for(self.job_dir,c);lines.append(f'CHAPTER {c["id"]}: {c["name"]}');lines.extend(s['narration'] for s in st.get('scenes') or []);lines.append('')
        path.write_text('\n'.join(lines),encoding='utf-8');self.open_path(path)
    def start_render(self,preview=False):
        if not self.job_dir:return
        stat=review_stats(self.job_dir)
        if preview:
            if any(not state_for(self.job_dir,c).get('approved') for c in self.job['chapters'][:3]):
                messagebox.showwarning('Review incomplete','Analyze and approve the first three chapters first.');return
        elif stat['approved']!=stat['chapters']:messagebox.showwarning('Review incomplete','Analyze and approve every chapter first.');return
        provider='elevenlabs' if self.provider.get()=='ElevenLabs' else ('edge' if self.provider.get().startswith('Edge') else 'local');key=self.key.get().strip();self.refresh_review()
        if provider=='elevenlabs' and not key:messagebox.showwarning('API key missing','Paste your ElevenLabs API key in the masked field.');return
        if not messagebox.askyesno('Start render',f'Render {min(3,stat["chapters"]) if preview else stat["chapters"]} approved chapters?\nEstimated {stat["estimated_hours"]:.2f} hours, {stat["characters"]:,} narration characters. Online voices may have fees or service limits. Long jobs require disk space and time. You can pause and resume.'):return
        folder=self.job_dir;voice=self.voice_id.get().strip();edge=self.edge_voice.get();os.environ['ELEVENLABS_API_KEY']=key
        self.start_worker(lambda:render_job(folder,provider,voice,edge,self.notify,self.stop,chapter_limit=3 if preview else None),'Preview MP4 created in job folder.' if preview else 'Final recap video created.')
    def open_path(self,path):
        if os.name=='nt':os.startfile(str(path))
        else:subprocess.Popen(['xdg-open',str(path)])
    def open_folder(self):
        if self.job_dir:self.open_path(self.job_dir)
    def play(self):
        if self.job_dir:
            path=self.job_dir/'final_recap_video.mp4'
            if path.exists():self.open_path(path)
            else:messagebox.showinfo('Video not ready','Render the approved chapters first.')
    def prepare_publish(self):
        if not self.job_dir:return
        from src.uplika import make_manifest
        try:
            manifest=make_manifest(self.job_dir/'final_recap_video.mp4',self.post_title.get(),self.caption_var.get(),['youtube']);path=self.job_dir/'final_recap_video.uplika.json';atomic_json(path,manifest);messagebox.showinfo('Draft prepared',f'Local Uplika manifest created: {path}\nNothing was uploaded or published. Open Uplika to review and upload manually.');self.open_folder()
        except Exception as e:messagebox.showerror('Cannot prepare draft',str(e))
    def online_draft(self):
        if not self.job_dir or not self.guarded():return
        from src.uplika import make_manifest,run_draft
        try: manifest=make_manifest(self.job_dir/'final_recap_video.mp4',self.post_title.get(),self.caption_var.get(),['youtube'])
        except Exception as e:messagebox.showerror('Cannot create draft',str(e));return
        if not messagebox.askyesno('Connect Uplika','Open Uplika OAuth authorization in your browser? The app will show the selected account before uploading. Nothing is published publicly.'):return
        def confirm(review):
            event=threading.Event();answer=[];self.events.put(('confirm',review,event,answer));event.wait();return answer[0]
        def work():
            result=run_draft(manifest,confirm=confirm)
            if result is None:raise Paused('Draft creation cancelled. Nothing was posted.')
            path=self.job_dir/'uplika_draft_receipt.json';atomic_json(path,result);return path
        self.start_worker(work,'Uplika draft request finished. Verify its status in the Uplika dashboard.')
    def close(self):
        if self.busy():messagebox.showinfo('Job running','Click Pause and wait for the current operation to finish before closing.');return
        self.destroy()

if __name__=='__main__':
    os.chdir(ROOT);Studio().mainloop()
