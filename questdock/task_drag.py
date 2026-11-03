"""Long-press task reordering, with an overlay and edge scrolling."""
class TaskDrag:
    def cancel_task_drag(self):
        job=getattr(self,'task_drag_job',None)
        if job:self.root.after_cancel(job)
        self.task_drag_job=None;self.task_drag=None
        self.canvas.delete('drag-preview');self.canvas.configure(cursor='arrow')

    def arm_task_drag(self,e):
        self.cancel_task_drag()
        if self.tab!='任务' or self.show_settings or self.pressed:return
        if not (12<=e.x<=self.w-12 and self.content_top<=e.y<self.content_bottom):return
        index=int((e.y-self.content_top+self.scroll)//132);rows=self.get_rows()
        if index>=len(rows) or (e.y-self.content_top+self.scroll)%132>123:return
        self.task_drag=dict(task=rows[index],x=e.x,y=e.y,active=False,target=None)
        self.task_drag_job=self.root.after(300,self.start_task_drag)

    def start_task_drag(self):
        self.task_drag_job=None
        if not getattr(self,'task_drag',None):return
        self.task_drag['active']=True;self.pressed=None
        self.task_drag_tick()

    def task_drag_tick(self):
        drag=getattr(self,'task_drag',None)
        if not drag or not drag['active'] or self.closing:return
        y=drag['y'];old=self.scroll
        if y<self.content_top+28:self.scroll=max(0,self.scroll-12)
        elif y>self.content_bottom-28:self.scroll=min(self.max_scroll,self.scroll+12)
        if old!=self.scroll:self.draw()
        self.paint_task_drag()
        self.task_drag_job=self.root.after(30,self.task_drag_tick)

    def paint_task_drag(self):
        drag=self.task_drag;c=self.canvas;c.delete('drag-preview');c.configure(cursor='fleur')
        rows=self.get_rows();source=drag['task'];y=drag['y']
        group=lambda t:(t['claimed'],bool(t.get('tracked')))
        eligible=[i for i,t in enumerate(rows) if group(t)==group(source)]
        if not eligible:return
        index=min(eligible,key=lambda i:abs(i-int((y-self.content_top+self.scroll)//132)))
        drag['target']=rows[index]
        line=self.content_top+index*132-self.scroll+(123 if index>rows.index(source) else 0)
        line=max(self.content_top,min(self.content_bottom,line))
        c.create_line(14,line,self.w-14,line,fill='#ac9cff',width=3,tags='drag-preview')
        top=max(self.content_top,min(self.content_bottom-60,y-30))
        c.create_rectangle(22,top,self.w-18,top+58,fill='#30364b',outline='#c6bcff',width=2,tags='drag-preview')
        c.create_text(34,top+17,text=self.fit_text(source['title'],self.w-80,10),fill='#eef0fa',anchor='w',tags='drag-preview')
        c.create_text(34,top+40,text='松手放置 · 同一置顶/完成分组内排序',fill='#c6bcff',anchor='w',tags='drag-preview')

    def finish_task_drag(self,e):
        drag=getattr(self,'task_drag',None)
        if not drag:return False
        active=drag['active'];source=drag['task'];target=drag['target']
        valid=self.content_top<=e.y<=self.content_bottom and 0<=e.x<=self.w
        self.cancel_task_drag()
        if active and valid and target and source is not target:
            rows=self.get_rows();after=rows.index(source)<rows.index(target)
            tasks=self.data['tasks'];tasks.remove(source);tasks.insert(tasks.index(target)+after,source)
            self.commit()
        return active
