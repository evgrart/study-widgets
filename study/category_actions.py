"""Anchored day-only reset and manual time corrections."""
import tkinter as tk

PANEL,TEXT,MUTED,LINE='#20252E','#F2F3F5','#9DA5B3','#3B424F'


class CategoryActions:
    def __init__(self,app,category,day,anchor):
        self.app,self.category,self.day,self.anchor=app,category,day,anchor
        self.removed=None
        self.editor=None
        self.direction=1
        p=app.p
        window=self.window=tk.Toplevel(app.root)
        window.withdraw()
        window.overrideredirect(True)
        window.transient(app.root)
        window.configure(bg=LINE)
        body=self.body=tk.Frame(window,bg=PANEL,padx=p(10),pady=p(6))
        body.pack(fill='both',expand=True,padx=1,pady=1)
        self.summary=tk.Label(body,text='',
                              bg=PANEL,fg=MUTED,font=('Segoe UI',9),anchor='w')
        self.action=tk.Button(body,text='Очистить',command=self.clear,
            bg=PANEL,fg='#F1A0AA',activebackground='#3A2931',activeforeground='#FFD6DC',
            disabledforeground=MUTED,bd=0,relief='flat',anchor='w',cursor='hand2',
            font=('Segoe UI',10),padx=p(8),pady=p(3))
        self.action.pack(fill='x')
        options=dict(bg=PANEL,fg=TEXT,activebackground=LINE,activeforeground=TEXT,
                     disabledforeground=MUTED,bd=0,relief='flat',anchor='w',cursor='hand2',
                     font=('Segoe UI',10),padx=p(8),pady=p(3))
        self.add_action=tk.Button(body,text='Добавить',command=lambda:self.show_adjustment(1),**options)
        self.add_action.pack(fill='x')
        self.subtract_action=tk.Button(body,text='Отнять',command=lambda:self.show_adjustment(-1),**options)
        self.subtract_action.pack(fill='x')
        if app.timer.category_time(category['id'],day)<=0:
            self.action.configure(state='disabled')
            self.subtract_action.configure(state='disabled')
        self.outside_binding=app.root.bind('<Button-1>',lambda event:self.close(),add='+')
        window.bind('<Escape>',lambda event:self.close())
        window.bind('<Return>',lambda event:self.apply_adjustment() if self.editor is not None else None)
        window.bind('<FocusOut>',lambda event:window.after_idle(self.check_focus))
        self.place()
        window.deiconify();window.lift();window.focus_force()

    def place(self):
        app,anchor,window=self.app,self.anchor,self.window
        p=app.p
        window.update_idletasks()
        width=max(p(130),window.winfo_reqwidth());height=window.winfo_reqheight()
        x=min(anchor.winfo_rootx()+p(8),app.root.winfo_screenwidth()-width-p(8))
        y=anchor.winfo_rooty()-height-p(6)
        if y<app.root.winfo_rooty():y=anchor.winfo_rooty()+anchor.winfo_height()+p(6)
        y=max(0,min(y,app.root.winfo_screenheight()-height-p(8)))
        window.geometry(f'{width}x{height}+{max(0,x)}+{y}')

    def show_error(self,text):
        self.summary.configure(text=text,fg='#F1A0AA',wraplength=self.app.p(240))
        self.summary.pack(fill='x',before=self.action)
        self.place()

    def show_adjustment(self,direction):
        self.direction=direction
        self.summary.pack_forget()
        if self.editor is None:
            p=self.app.p
            self.editor=tk.Frame(self.body,bg=PANEL)
            self.editor.pack(fill='x',pady=(p(8),0))
            tk.Frame(self.editor,bg=LINE,height=1).pack(fill='x',pady=(0,p(8)))
            fields=tk.Frame(self.editor,bg=PANEL)
            fields.pack(fill='x')
            self.hours=tk.StringVar(value='0')
            self.minutes=tk.StringVar(value='0')
            for column,(label,variable) in enumerate([('Часы',self.hours),('Минуты',self.minutes)]):
                tk.Label(fields,text=label,bg=PANEL,fg=MUTED,font=('Segoe UI',9)).grid(
                    row=0,column=column,sticky='w',padx=p(8))
                entry=tk.Entry(fields,textvariable=variable,width=7,bg=LINE,fg=TEXT,
                    insertbackground=TEXT,relief='flat',font=('Segoe UI',11))
                entry.grid(row=1,column=column,padx=p(8),pady=(p(4),p(8)),ipady=p(3))
                if column==1:self.minutes_entry=entry
            self.submit=tk.Button(self.editor,command=self.apply_adjustment,bg=PANEL,fg=TEXT,
                activebackground=LINE,activeforeground=TEXT,bd=0,relief='flat',cursor='hand2',
                font=('Segoe UI',10),padx=p(8),pady=p(5),anchor='w')
            self.submit.pack(fill='x')
        self.submit.configure(text='Добавить' if direction>0 else 'Отнять')
        self.place()
        self.minutes_entry.focus_set()
        self.minutes_entry.selection_range(0,'end')

    def apply_adjustment(self):
        if self.editor is None:return
        try:
            hours=int(self.hours.get().strip() or '0')
            minutes=int(self.minutes.get().strip() or '0')
            if hours<0 or minutes<0 or hours+minutes<=0:
                raise ValueError('Укажи время больше нуля.')
            self.app.timer.adjust_category_day(self.category['id'],self.day,
                                               self.direction*(hours*3600+minutes*60))
        except ValueError as error:
            self.show_error('Введи часы и минуты целыми числами.' if 'invalid literal' in str(error) else str(error))
            return
        except Exception:
            self.show_error('Не удалось сохранить. Попробуй ещё раз.')
            return
        self.app.category_time_changed()
        self.close()

    def clear(self):
        try:
            self.removed=self.app.timer.clear_category_day(self.category['id'],self.day)
        except Exception:
            self.show_error('Не удалось сохранить. Попробуй ещё раз.')
            return
        self.app.category_time_changed()
        self.summary.pack_forget()
        self.action.configure(text='↶  Отменить',command=self.undo,fg=TEXT,
                              activebackground=LINE,activeforeground=TEXT)
        self.subtract_action.configure(state='disabled')
        self.place()

    def undo(self):
        if self.removed is None:return
        try:self.app.timer.restore_category_time(self.removed)
        except Exception:
            self.show_error('Не удалось восстановить. Попробуй ещё раз.')
            return
        self.removed=None
        self.app.category_time_changed()
        self.close()

    def check_focus(self):
        if not self.window.winfo_exists():return
        focused=self.window.focus_get()
        if focused is None or focused.winfo_toplevel()!=self.window:self.close()

    def close(self):
        if getattr(self.app,'category_actions',None) is self:self.app.category_actions=None
        if self.outside_binding:
            self.app.root.unbind('<Button-1>',self.outside_binding)
            self.outside_binding=None
        if self.window.winfo_exists():self.window.destroy()
        self.app.root.after_idle(self.app.dark_title)
