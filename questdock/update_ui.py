from questdock.flat_entry import FlatEntry
"""Background update checks, verified staging, explicit restart to install."""
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk
import urllib.error
from questdock.updater import repository,check_release,download_release,http_error_message
from questdock.version import VERSION,DISPLAY_VERSION,DEFAULT_UPDATE_REPOSITORY


class UpdateUI:
    def start_update_service(self):
        self.update_busy=False;self.update_result=queue.Queue();self.update_ready=None
        self.update_status=tk.StringVar(value='当前版本 '+DISPLAY_VERSION)
        self.root.after(8000,self.automatic_update)

    def automatic_update(self):
        if self.settings.get('auto_update',True):self.check_updates(silent=True)
        self.root.after(6*60*60*1000,self.automatic_update)

    def update_settings(self,embedded=False):
        if not embedded:return self.open_settings('版本与自动更新')
        result=self.settings_form('版本与自动更新',f'QuestDock {DISPLAY_VERSION} · 正式版',420)
        if not result:return
        dialog,body=result
        tk.Label(body,text='GitHub 发布仓库',bg='#141925',fg='#9aa4bd').pack(anchor='w',pady=(8,4))
        entry=FlatEntry(body);entry.insert(0,self.settings.get('update_repository',DEFAULT_UPDATE_REPOSITORY));entry.pack(fill='x')
        tk.Label(body,text='填写 owner/repository 或完整 GitHub 地址；支持公开仓库。',bg='#141925',fg='#8791a9',wraplength=350,justify='left').pack(anchor='w',pady=6)
        enabled=tk.BooleanVar(value=self.settings.get('auto_update',True))
        tk.Checkbutton(body,text='自动检查并下载新版（每 6 小时）',variable=enabled,bg='#141925',fg='#eef0fa',activebackground='#141925',activeforeground='#eef0fa',selectcolor='#292f42').pack(anchor='w',pady=5)
        tk.Label(body,text='下载后点击“安装并重启”完成更新，任务存档保留。',bg='#141925',fg='#8791a9',wraplength=350,justify='left').pack(anchor='w',pady=4)
        tk.Label(body,textvariable=self.update_status,bg='#141925',fg='#edc583',wraplength=350,justify='left').pack(anchor='w',pady=10)
        def save(check=False):
            if self.update_busy:self.update_status.set('正在检查或下载，请稍后修改设置。');return
            try:repo=repository(entry.get()) if entry.get().strip() else ''
            except ValueError as exc:self.update_status.set(str(exc));return
            if enabled.get() and not repo:self.update_status.set('请先填写发布仓库。');return
            if repo!=self.settings.get('update_repository',DEFAULT_UPDATE_REPOSITORY):self.update_ready=None
            self.settings.update(update_repository=repo,auto_update=enabled.get());self.save()
            self.update_status.set('设置已保存。' if repo else '尚未配置发布仓库，联网更新暂不可用。')
            if check or enabled.get():self.check_updates()
        self.form_button(dialog.action_bar,'保存',save,False).pack(side='left')
        self.form_button(dialog.action_bar,'检查更新',lambda:save(True),False).pack(side='left',padx=6)
        self.form_button(dialog.action_bar,'安装并重启',self.install_ready_update).pack(side='right')

    def check_updates(self,silent=False):
        if self.update_busy:return
        repo=self.settings.get('update_repository',DEFAULT_UPDATE_REPOSITORY)
        if not repo:self.update_status.set('尚未配置 GitHub 发布仓库。');return
        self.update_busy=True;self.update_ready=None;self.update_status.set('正在检查更新…')
        from questdock.app import DATA
        folder=DATA.parent/'updates'
        def progress(message):
            self.update_result.put(('progress',message))
        def worker():
            stage='检查版本'
            try:
                release=check_release(repo,on_status=progress)
                if release is None:self.update_result.put(('current',None));return
                stage='下载更新'
                progress('发现 V'+release['version']+'，正在下载并校验…')
                staged=download_release(release,folder,on_status=progress)
                self.update_result.put(('ready',(release,staged)))
            except urllib.error.HTTPError as exc:
                self.update_result.put(('error',stage+'失败：'+http_error_message(exc)))
            except ValueError as exc:self.update_result.put(('error',stage+'失败：'+str(exc)))
            except (urllib.error.URLError,ConnectionError,TimeoutError):
                self.update_result.put(('error',stage+'失败，请检查网络、代理或证书设置。'))
            except OSError:self.update_result.put(('error',stage+'失败，请检查磁盘空间与写入权限。'))
            except Exception:self.update_result.put(('error',stage+'失败，请检查发布文件或稍后重试。'))
        threading.Thread(target=worker,daemon=True,name='QuestDock-update').start()
        self.root.after(150,lambda:self.poll_update(silent))

    def poll_update(self,silent):
        # Paint the newest status only. A fast transfer can queue 100 percentages
        # between ticks and must not delay the installation prompt.
        latest = None
        try:
            while True:
                kind,value=self.update_result.get_nowait()
                if kind!='progress':break
                latest = value
        except queue.Empty:
            if latest is not None:self.update_status.set(latest)
            if not self.closing:self.root.after(150,lambda:self.poll_update(silent))
            return
        self.update_busy=False
        if kind=='ready':
            source='经 GitHub 发布页' if value[0].get('via_web') else ''
            self.update_ready=value;self.update_status.set('V'+value[0]['version']+' 已'+source+'下载并校验，可安装并重启。')
            self.toast('新版已准备好，请在设置 → 版本与自动更新中安装')
            self.root.after(500,self.offer_update)
        elif kind=='current':self.update_status.set('当前已是最新正式版：'+DISPLAY_VERSION)
        else:self.update_status.set(value)
        if not silent and kind=='error':self.toast(value)

    def offer_update(self):
        if self.closing or not self.update_ready:return
        version=self.update_ready[0]['version']
        if getattr(self,'offered_version',None)==version:return
        if self.dialog and self.dialog.winfo_exists():
            self.root.after(3000,self.offer_update);return
        self.offered_version=version
        if self.root.state()=='withdrawn':self.toggle_panel()
        self.install_ready_update(automatic=True)

    def install_ready_update(self, *, automatic=False):
        if not self.update_ready:self.update_status.set('请先检查并下载新版。');return
        if not getattr(sys,'frozen',False):self.update_status.set('源码运行模式不覆盖 Python；请使用发布版 EXE 更新。');return
        release,source=self.update_ready
        if self.dialog and self.dialog.winfo_exists():self.dialog.destroy()
        def install():
            self.save()
            if self.save_error:self.toast('存档未保存成功，已取消重启');return
            try:
                script=source.parent/'update_install.ps1'
                shutil.copyfile(Path(__file__).parent/'resources'/'update_install.ps1',script)
                startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
                subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',str(script),'-Source',str(source),'-Target',sys.executable,'-Sha256',release['sha256'],'-AppProcessId',str(os.getpid()),'-Version',release['version']],startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError as exc:self.toast('无法启动更新：'+str(exc));return
            self.quit()
        title='发现新版 V'+release['version'] if automatic else '安装并重启'
        message=f"已校验 V{release['version']}，是否从 {DISPLAY_VERSION} 更新并重启？任务将保存，旧程序将备份。"
        if automatic:message+='取消后可在设置中稍后安装。'
        self.confirm(title,message,install)
