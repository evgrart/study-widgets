"""Exercise signed time entry through the real anchored menu with temporary data."""
from datetime import date
from pathlib import Path
import tempfile
import tkinter as tk
from unittest.mock import patch
from study_core import Store,Timer,COLORS
from verify_timer import Clock
from widget import App,dpi_setup

dpi_setup()
with tempfile.TemporaryDirectory() as folder:
    store=Store(Path(folder)/'test.sqlite3')
    a=store.save_category('ML',COLORS[0]);b=store.save_category('C++',COLORS[1])
    store.add_time({(a,'2026-11-03'):3600,(b,'2026-11-03'):600})
    clock=Clock();timer=Timer(store,clock.read,clock.wall)
    with patch('widget.now_moscow',side_effect=clock.wall):
        root=tk.Tk();errors=[];root.report_callback_exception=lambda *args:errors.append(str(args[1]))
        app=App(root,Path(folder),timer,native=False)
        root.geometry('900x1300+20000+20000');app.day=date(2026,11,3);app.follow_today=False;root.update()
        app.toggle(a);clock.advance(30)
        app.show_category_actions(a);root.update();menu=app.category_actions
        menu.add_action.invoke();root.update()
        assert menu.editor.winfo_ismapped() and menu.submit.cget('text')=='Добавить'
        assert menu.window.winfo_height()>=menu.body.winfo_reqheight()
        menu.hours.set('0');menu.minutes.set('15');menu.submit.invoke();root.update()
        assert app.category_actions is None and timer.active==a
        assert timer.category_time(a,'2026-11-03')==4530
        assert app.rows[a]['daily'].cget('text')=='01:15:30'
        assert app.total.cget('text')=='01:25:30'
        app.show_category_actions(a);root.update();menu=app.category_actions
        menu.subtract_action.invoke();root.update()
        assert menu.submit.cget('text')=='Отнять'
        menu.minutes.set('-1');menu.submit.invoke();root.update()
        assert app.category_actions is menu and timer.category_time(a,'2026-11-03')==4530
        assert menu.summary.winfo_ismapped()
        menu.minutes.set('5');menu.submit.invoke();root.update()
        assert timer.category_time(a,'2026-11-03')==4230 and timer.active==a
        assert app.rows[a]['daily'].cget('text')=='01:10:30'
        app.show_category_actions(a);root.update();menu=app.category_actions
        menu.subtract_action.invoke();menu.minutes.set('120');menu.submit.invoke();root.update()
        assert timer.category_time(a,'2026-11-03')==0 and timer.active==a
        clock.advance(3);app.tick();root.update()
        assert app.rows[a]['daily'].cget('text')=='00:00:03'
        app.change_day(1);app.show_category_actions(a);root.update();menu=app.category_actions
        assert str(menu.action.cget('state'))=='disabled'
        assert str(menu.subtract_action.cget('state'))=='disabled'
        assert str(menu.add_action.cget('state'))=='normal'
        menu.add_action.invoke();menu.hours.set('1');menu.minutes.set('30');menu.submit.invoke();root.update()
        assert timer.category_time(a,'2026-11-04')==5400
        assert timer.active_day==date(2026,11,3)
        assert timer.category_time(b,'2026-11-03')==600
        app.close();assert not errors,errors
print('Category add/subtract, validation, empty days, clamping and running session: OK')
