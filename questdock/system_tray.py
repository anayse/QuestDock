"""Tray callbacks are delivered to Tk through a queue."""
import queue
import ctypes
from ctypes import wintypes

def enable_taskbar(window):
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];user.GetAncestor.restype=wintypes.HWND
    user.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];user.GetWindowLongW.restype=wintypes.LONG
    user.SetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.LONG];user.SetWindowLongW.restype=wintypes.LONG
    hwnd=user.GetAncestor(window.winfo_id(),2)
    style=user.GetWindowLongW(hwnd,-20)
    user.SetWindowLongW(hwnd,-20,(style|0x40000)&~0x80)

class SystemTray:
    def __init__(self,app):
        import pystray
        from questdock.orb_art import artwork
        self.app=app;self.events=queue.Queue()
        def show(icon,item):self.events.put('show')
        def quit_app(icon,item):self.events.put('quit')
        self.icon=pystray.Icon('QuestDock',artwork(64,0,False,False),'QuestDock',pystray.Menu(pystray.MenuItem('打开任务面板',show,default=True),pystray.MenuItem('退出 QuestDock',quit_app)))
        self.icon.run_detached();self.poll()
    def poll(self):
        if self.app.closing:return
        try:
            while True:
                action=self.events.get_nowait()
                if action=='quit':self.app.quit();return
                if self.app.root.state()=='withdrawn':self.app.toggle_panel()
                else:self.app.root.lift();self.app.root.focus_force()
        except queue.Empty:pass
        self.app.root.after(100,self.poll)
    def stop(self):self.icon.stop()

def raise_owned_dialog(window,activate=True):
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];user.GetAncestor.restype=wintypes.HWND
    user.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
    user.SetWindowPos.restype=wintypes.BOOL
    user.RedrawWindow.argtypes=[wintypes.HWND,ctypes.c_void_p,wintypes.HANDLE,wintypes.UINT]
    user.RedrawWindow.restype=wintypes.BOOL
    hwnd=user.GetAncestor(window.winfo_id(),2)
    # Explicitly expose and paint the borderless native wrapper on first open.
    if not user.SetWindowPos(hwnd,wintypes.HWND(-1),0,0,0,0,0x0040|0x0001|0x0002|(0 if activate else 0x0010)):
        raise ctypes.WinError(ctypes.get_last_error())
    user.RedrawWindow(hwnd,None,None,0x0001|0x0080|0x0100|0x0400)
    if activate:window.focus_force()
