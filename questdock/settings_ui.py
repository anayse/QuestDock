"""One in-panel settings surface; navigation never creates child windows."""
import tkinter as tk
from questdock.flat_button import FlatButton
from questdock.slim_scrollbar import SlimScrollbar
from questdock.styled_slider import OpacitySlider
from questdock.desktop_geometry import clamp_position, work_area

BG='#141925'; INK='#0d1019'; TEXT='#eef0fa'; MUTED='#9aa4bd'
FONT='Microsoft YaHei UI'


class SettingsUI:
    def open_settings(self,page='基础设置'):
        if not self.show_settings:
            if self.root.state()!='normal':self.toggle_panel()
            self.root.update_idletasks()
            self.remember_panel()
            self.settings_geometry=self.root.geometry()
            self.show_settings=True
            width=min(720,self.root.winfo_screenwidth()-32)
            height=min(max(560,self.root.winfo_height()),self.root.winfo_screenheight()-80)
            x=max(0,min(self.root.winfo_x(),self.root.winfo_screenwidth()-width))
            y=max(0,min(self.root.winfo_y(),self.root.winfo_screenheight()-height-40))
            self.root.geometry(f'{width}x{height}+{x}+{y}')
            self.settings_surface=tk.Frame(self.canvas,bg=BG)
            header=tk.Frame(self.settings_surface,bg=INK,padx=20,pady=14)
            header.pack(fill='x')
            title=tk.Label(header,text='设置',font=(FONT,15,'bold'),bg=INK,fg=TEXT)
            title.pack(side='left')
            self.settings_header=header
            self.settings_drag=None
            for widget in (header,title):
                widget.configure(cursor='fleur')
                widget.bind('<ButtonPress-1>',self.start_settings_drag)
                widget.bind('<B1-Motion>',self.move_settings_drag)
                widget.bind('<ButtonRelease-1>',self.end_settings_drag)
            self.form_button(header,'返回任务栏',self.close_settings,False).pack(side='right')
            nav=tk.Frame(self.settings_surface,bg=INK,width=166,padx=10,pady=20)
            nav.pack(side='left',fill='y');nav.pack_propagate(False)
            self.settings_navigation={}
            for name in ('基础设置','任务类型','版本与自动更新'):
                button=FlatButton(nav,text=name,anchor='w',font=(FONT,10),bg=INK,fg=MUTED,padx=12,pady=13,command=lambda n=name:self.select_settings(n))
                button.pack(fill='x',pady=3);self.settings_navigation[name]=button
            self.settings_right=tk.Frame(self.settings_surface,bg=BG,padx=24,pady=22)
            self.settings_right.pack(side='left',fill='both',expand=True)
        self.select_settings(page)
        self.draw()

    def start_settings_drag(self,event):
        self.settings_drag=None
        if not self.settings.get('position_locked',False):
            self.settings_drag=(event.x_root,event.y_root,self.root.winfo_x(),self.root.winfo_y())
        return 'break'

    def move_settings_drag(self,event):
        if self.settings_drag and not self.settings.get('position_locked',False):
            sx,sy,x,y=self.settings_drag
            if (sx,sy)==(event.x_root,event.y_root) and (x,y)==(self.root.winfo_x(),self.root.winfo_y()):
                return 'break'
            x,y=clamp_position(x+event.x_root-sx,y+event.y_root-sy,
                               self.root.winfo_width(),self.root.winfo_height(),work_area(self.root))
            self.root.geometry(f'+{x}+{y}')
            # Restore the compact size at the new position when settings closes.
            size=self.settings_geometry.split('+')[0].split('-')[0]
            self.settings_geometry=f'{size}+{x}+{y}'
            self.settings.update(panel_x=x,panel_y=y)
        return 'break'

    def end_settings_drag(self,event):
        if self.settings_drag:self.move_settings_drag(event);self.save()
        self.settings_drag=None
        return 'break'

    def close_settings(self):
        if not self.show_settings:return
        self.settings_surface.destroy()
        self.root.geometry(self.settings_geometry)
        self.root.attributes('-alpha',self.opacity.get()/100)
        self.root.update_idletasks()
        self.show_settings=False
        self.draw()

    def select_settings(self,page):
        self.settings_page=page
        for name,button in self.settings_navigation.items():
            button.configure(bg='#29283f' if name==page else INK,fg='#c4baff' if name==page else MUTED)
        if page=='任务类型':self.type_settings(embedded=True)
        elif page=='版本与自动更新':self.update_settings(embedded=True)
        else:self.basic_settings()

    def settings_form(self,title,subtitle,height=0):
        for child in self.settings_right.winfo_children():child.destroy()
        frame=tk.Frame(self.settings_right,bg=BG);frame.pack(fill='both',expand=True)
        tk.Label(frame,text=title,bg=BG,fg=TEXT,font=(FONT,16,'bold'),anchor='w').pack(fill='x')
        tk.Label(frame,text=subtitle,bg=BG,fg=MUTED,font=(FONT,9),wraplength=430,justify='left',anchor='w').pack(fill='x',pady=(8,20))
        frame.action_bar=tk.Frame(frame,bg=BG,pady=12);frame.action_bar.pack(side='bottom',fill='x')
        canvas=tk.Canvas(frame,bg=BG,highlightthickness=0)
        bar=SlimScrollbar(frame,canvas.yview);bar.pack(side='right',fill='y')
        canvas.pack(fill='both',expand=True);canvas.configure(yscrollcommand=bar.set)
        body=tk.Frame(canvas,bg=BG);body._overlay_host=True
        window=canvas.create_window(0,0,anchor='nw',window=body)
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width))
        def wheel(e):
            if canvas.winfo_exists() and body.winfo_reqheight()>canvas.winfo_height():
                canvas.yview_scroll(-int(e.delta/120),'units')
            return 'break'
        def bind_scroll():
            def walk(widget):
                widget.bind('<MouseWheel>',wheel)
                for child in widget.winfo_children():walk(child)
            if body.winfo_exists():walk(body)
        frame.after_idle(bind_scroll)
        return frame,body

    def basic_settings(self):
        frame,body=self.settings_form('基础设置','调整桌面显示与交互方式，修改后立即生效。')
        options=[('位置锁定','固定任务栏与悬浮球的位置。',self.settings.get('position_locked',False),self.toggle_position_lock),
                 ('贴边自动收起','悬浮球靠近屏幕边缘时收起。',self.settings.get('edge_hide',True),self.toggle_edge_hide),
                 ('任务面板置顶','让任务栏保持在其他应用上方。',bool(self.root.attributes('-topmost')),self.toggle_pin)]
        for title,desc,value,action in options:
            row=tk.Frame(body,bg=BG,pady=12);row.pack(fill='x')
            labels=tk.Frame(row,bg=BG);labels.pack(side='left')
            tk.Label(labels,text=title,font=(FONT,11),bg=BG,fg=TEXT).pack(anchor='w')
            tk.Label(labels,text=desc,font=(FONT,9),bg=BG,fg=MUTED).pack(anchor='w',pady=(5,0))
            def toggle(fn=action):fn();self.basic_settings()
            self.form_button(row,'已开启' if value else '已关闭',toggle,False).pack(side='right')
        tk.Frame(body,bg='#292f42',height=1).pack(fill='x',pady=16)
        tk.Label(body,text='不透明度',font=(FONT,11),bg=BG,fg=TEXT).pack(anchor='w')
        line=tk.Frame(body,bg=BG);line.pack(fill='x',pady=12)
        label=tk.Label(line,text=f'{round(self.opacity.get())}%',width=5,bg=BG,fg='#c4baff');label.pack(side='right')
        def opacity(value):self.set_opacity(value);label.configure(text=f'{round(float(value))}%')
        OpacitySlider(line,self.opacity,opacity,self.save).pack(side='left',fill='x',expand=True)
        self.form_button(frame.action_bar,'恢复默认显示与尺寸',self.recover_display,False).pack(side='left')
