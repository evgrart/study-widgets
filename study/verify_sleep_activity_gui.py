"""Check selected-day activity against the existing statistics calculation."""
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import tkinter as tk
from unittest.mock import patch

from study_core import Store, Timer, MOSCOW, COLORS
from verify_timer import Clock
from widget import App, dpi_setup


def main():
    dpi_setup()
    clock=Clock(datetime(2026,11,5,12,tzinfo=MOSCOW))
    with tempfile.TemporaryDirectory() as directory, \
         patch('widget.now_moscow',side_effect=clock.wall), \
         patch('sleep_view.now_moscow',side_effect=clock.wall), \
         patch('sleep_days.now_moscow',side_effect=clock.wall):
        folder=Path(directory);store=Store(folder/'test.sqlite3')
        cid=store.save_category('ML',COLORS[1])
        store.add_time({(cid,'2026-11-05'):7200})
        timer=Timer(store,clock.read,clock.wall)
        root=tk.Tk();root.withdraw();errors=[]
        root.report_callback_exception=lambda *args:errors.append(str(args[1]))
        app=App(root,folder,timer,native=False)
        root.geometry('860x1300+20000+20000');root.deiconify();root.update()
        assert app.activity_percent.cget('text')=='—'
        app.show_page('sleep');root.update();pane=app.sleep_page
        assert pane.activity_percent.cget('text')=='—'
        wake=clock.wall().replace(hour=8)
        pane.data.save(None,wake,day='2026-11-05');pane.refresh(force=True)
        assert pane.activity_percent.cget('text')=='50.0 %'
        assert pane.activity_detail.cget('text')=='2 ч 00 мин учёбы / 4 ч 00 мин бодрствования'
        app.tab_buttons['timer'].invoke();root.update()
        percent=app.activity_percent
        checkbox=next(child for child in percent.master.winfo_children() if isinstance(child,tk.Checkbutton))
        assert percent.cget('text')=='50.0 %'
        assert checkbox.winfo_x()==0 and percent.winfo_x()+percent.winfo_width()==percent.master.winfo_width()
        assert abs((checkbox.winfo_y()+checkbox.winfo_height()/2)-(percent.winfo_y()+percent.winfo_height()/2))<=1
        clock.advance(3600);app.refresh()
        assert percent.cget('text')=='40.0 %'
        app.tab_buttons['sleep'].invoke();root.update()
        assert pane.activity_percent.cget('text')=='40.0 %'
        app.toggle(cid);clock.advance(600);timer.tick();pane.refresh()
        assert pane.activity_percent.cget('text')=='41.9 %'
        app.tab_buttons['timer'].invoke();root.update()
        checkbox.invoke()
        assert percent.cget('text')=='—'
        app.tab_buttons['sleep'].invoke();root.update()
        assert pane.activity_percent.cget('text')=='—'
        assert pane.activity_detail.cget('text')=='Выходной'
        app.tab_buttons['timer'].invoke();root.update()
        checkbox.invoke()
        app.tab_buttons['sleep'].invoke();root.update()
        assert pane.activity_percent.cget('text')=='41.9 %'
        previous=wake-timedelta(days=1)
        pane.data.save(previous.replace(hour=18),previous,day='2026-11-04')
        store.add_time({(cid,'2026-11-04'):3600});timer.totals=store.totals()
        pane.navigate(-1)
        assert pane.activity_percent.cget('text')=='9.6 %'
        assert timer.active==cid and str(timer.active_day)=='2026-11-05'
        app.tab_buttons['timer'].invoke();root.update()
        assert percent.cget('text')=='9.6 %'
        app.tab_buttons['sleep'].invoke();root.update()
        pane.navigate(-1)
        assert pane.activity_percent.cget('text')=='—'
        assert not pane.activity_detail.cget('text')
        app.close();assert not errors,errors
    print('Study percentage on both tabs: alignment, live totals, selected date and days off verified')


if __name__=='__main__':main()
