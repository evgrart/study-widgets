"""Actual checkbox, chart annotation, day drilldown, and reversible live exclusion."""
from datetime import datetime,date
from pathlib import Path
import tempfile,json
import tkinter as tk
from unittest.mock import patch
from study_core import Store,Timer,COLORS,MOSCOW
from verify_timer import Clock
from widget import App,dpi_setup


def main():
    dpi_setup();clock=Clock(datetime(2026,11,4,12,tzinfo=MOSCOW))
    with tempfile.TemporaryDirectory() as d,patch('widget.now_moscow',side_effect=clock.wall),patch('stats_window.now_moscow',side_effect=clock.wall):
        folder=Path(d);store=Store(folder/'test.sqlite3');cid=store.save_category('ML',COLORS[1])
        store.add_time({(cid,'2026-11-03'):3600,(cid,'2026-11-04'):7200})
        timer=Timer(store,clock.read,clock.wall);root=tk.Tk();root.withdraw()
        errors=[];root.report_callback_exception=lambda *e:errors.append(str(e[1]))
        app=App(root,folder,timer,native=False)
        root.geometry('860x1300+20000+20000');root.deiconify();root.update()
        app.toggle(cid);app.show_stats();stats=app.stats
        stats.window.geometry('1800x1200+20000+20000');stats.follow_current=False
        stats.anchor=date(2026,11,4);stats.set_mode('week');root.update()
        assert stats.report.total==10800
        app.day_off.set(True);app.toggle_day_off();root.update();stats.redraw()
        assert stats.report.total==3600 and stats.report.average_active_day==3600
        assert stats.chart.find_withtag('day-off')
        region=next(r for r in stats.day_regions if r[4]==date(2026,11,4))
        assert 'Выходной' in region[5]
        stats.set_mode('day');root.update();stats.redraw()
        assert stats.report.total==0 and stats.report.excluded_total==7200
        assert 'Выходной' in stats.period.cget('text')
        assert stats.cards[0][1].cget('text')=='—'
        clock.advance(15);timer.tick();stats.refresh()
        assert stats.report.total==0 and timer.category_time(cid,'2026-11-04')==7215
        app.day_off.set(False);app.toggle_day_off();root.update()
        assert stats.report.total==7215 and timer.active==cid
        app.show_page('sleep');root.update()
        pane=app.sleep_page;pane.navigate(-1)
        assert [child.cget('text') for child in pane.inner.winfo_children()
                if isinstance(child,tk.Checkbutton)]==['Не спал']
        app.show_page('timer')
        checkbox=next(child for child in app.activity_percent.master.winfo_children() if isinstance(child,tk.Checkbutton))
        checkbox.invoke()
        assert store.days_off()=={'2026-11-03'}
        assert app.day_off.get() and 'выходной' in app.date_text.cget('text')
        app.close()
        store=Store(folder/'test.sqlite3')
        assert store.days_off()=={'2026-11-03'} and store.totals()[(cid,'2026-11-04')]==7215
        store.close();assert not errors,errors
    print(json.dumps(dict(day_off_toggle=True,annotated_in_charts=True,live_time_preserved=True,
                         exclusions_reversible=True,checkbox_only_on_timer=True,persisted=True)))


if __name__=='__main__':main()
