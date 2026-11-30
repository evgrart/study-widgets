"""Real-page date-picker fixture and sync ordering/confirmation regressions."""
from pathlib import Path
from dataclasses import replace
from datetime import date
import tempfile
import unittest
from unittest.mock import patch,Mock
from tasks_browser import TasksBrowser,parse_calendar_date,synchronize,UnsupportedTasksPage
from tasks_core import TaskStore
from playwright.sync_api import sync_playwright


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store=TaskStore(Path(self.folder.name)/'tasks.db')
        self.rows=[dict(remote_id=str(i),title=f'Task {i}',list_id='list',list_title='My Tasks',
                       due='2026-11-02',date_label='Scheduled for Nov 2, 2026',completed=False) for i in range(2)]
        self.store.merge(self.rows,['list'])

    def run_sync(self,reader):
        with patch('tasks_browser.TasksBrowser',return_value=reader),patch('tasks_browser.TaskStore',return_value=self.store), \
             patch('tasks_browser.AUTH'),patch('tasks_browser.state'):
            synchronize(Mock())

    def test_read_only_sync_reads_dates_once_without_reloading(self):
        reader=Mock();reader.snapshot.return_value=(self.rows,['list'])
        self.run_sync(reader)
        reader.ready.assert_called_once()
        reader.snapshot.assert_called_once_with(read_dates=True)

    def test_two_edits_are_sent_before_reading_completed_dates(self):
        items=self.store.items()
        for item in items:self.store.toggle(item.id)
        final=[dict(r,completed=True) for r in self.rows]
        events=[];reader=Mock()
        def snapshot(read_dates=True):
            events.append(('snapshot',read_dates))
            return (self.rows if len(events)==1 else final),['list']
        reader.snapshot.side_effect=snapshot
        reader.set_completed.side_effect=lambda task:events.append(('send',task.remote_id))
        self.run_sync(reader)
        self.assertEqual(events[0],('snapshot',False))
        self.assertEqual(events,[('snapshot',False),*(('send',t.remote_id) for t in items),
                                 ('snapshot',False),('snapshot',True)])
        self.assertTrue(all(t.completed and not t.pending for t in self.store.items()))
        self.assertTrue(all(t.due=='2026-11-02' for t in self.store.items()))

    def test_unconfirmed_server_change_remains_queued(self):
        task=self.store.items()[0];self.store.toggle(task.id)
        reader=Mock();reader.snapshot.return_value=(self.rows,['list'])
        with self.assertRaisesRegex(UnsupportedTasksPage,'server_did_not_confirm'):
            self.run_sync(reader)
        self.assertTrue(self.store.get(task.id).completed)
        self.assertEqual(self.store.get(task.id).pending,'status')

    def test_light_snapshot_cannot_create_falsely_undated_completed_task(self):
        task=self.store.items()[0];self.store.toggle(task.id)
        light=[dict(r,completed=True,due=None,date_label='') for r in self.rows]
        reader=Mock();reader.snapshot.side_effect=[(light,['list']),(light,['list']),UnsupportedTasksPage('network')]
        before=self.store.items()
        with self.assertRaises(UnsupportedTasksPage):self.run_sync(reader)
        self.assertEqual(self.store.items(),[replace(t,pending='') if t.id==task.id else t for t in before])

    def test_exact_picker_date_is_not_guessed_from_rounded_label(self):
        self.assertEqual(parse_calendar_date('30 October 2026 Selected'),date(2026,10,30))
        with self.assertRaises(UnsupportedTasksPage):parse_calendar_date('1 week ago')


def check_real_picker():
    with sync_playwright() as driver:
        browser=driver.chromium.launch(channel='msedge',headless=True)
        try:
            page=browser.new_page();reader=TasksBrowser(page)
            page.set_content('''<section data-task-list-id="list" data-num-completed="1"><h2>My Tasks</h2>
                <div role="listitem" data-id="row"><span data-task-id="row" data-aria-label="Task title" data-rendered-value="Lesson">Lesson</span>
                <button aria-label="Mark completed: Lesson" aria-pressed="true"></button>
                <div role="button" aria-label="Scheduled for 1 week ago" onclick="document.querySelector('dialog').showModal()">1 week ago</div></div></section>
                <dialog aria-label="Date picker"><span id="day">30 October 2026</span><span id="selected">Selected</span>
                <button data-date-num="30" aria-pressed="true" aria-labelledby="day selected"></button>
                <button onclick="window.cancelled=true;document.querySelector('dialog').close()">Cancel</button>
                <button onclick="window.saved=true">Done</button></dialog>''')
            rows,lists=reader._snapshot_once()
            assert rows[0]['due']=='2026-10-30' and lists==['list']
            assert page.evaluate('window.cancelled===true && window.saved!==true')
            # Lightweight checkbox confirmation must not inspect any scheduled date.
            with patch.object(reader,'exact_date_label',side_effect=AssertionError('Date read')):
                rows,_=reader._snapshot_once(read_dates=False)
                assert rows[0]['due'] is None
        finally:browser.close()


def check_duplicate_date_controls():
    """Responsive Google rows retain a hidden copy of the editor date button."""
    with sync_playwright() as driver:
        browser=driver.chromium.launch(channel='msedge',headless=True)
        try:
            page=browser.new_page();reader=TasksBrowser(page)
            for hidden_first in (True,False):
                for method in ('exact_date_label','completed_date_label'):
                    hidden='<div role="button" aria-label="Scheduled for 1 week ago" style="display:none" onclick="window.hiddenClicked=true"></div>'
                    visible='<div role="button" aria-label="Scheduled for 1 week ago" onclick="document.querySelector(\'dialog\').showModal()">1 week ago</div>'
                    controls=hidden+visible if hidden_first else visible+hidden
                    page.set_content('''<section data-task-list-id="list" data-num-completed="1"><h2>My Tasks</h2>
                        <div role="listitem" data-id="row"><span data-task-id="row" data-aria-label="Task title">Lesson</span>
                        <input role="textbox" aria-label="Task title" value="Lesson">'''+controls+'''</div></section>
                        <dialog aria-label="Date picker"><span id="day">6 November 2026</span><span id="selected">Selected</span>
                        <button data-date-num="6" aria-pressed="true" aria-labelledby="day selected"></button>
                        <button onclick="window.cancelled=true;document.querySelector('dialog').close()">Cancel</button>
                        <button onclick="window.saved=true">Done</button></dialog>''')
                    page.evaluate('window.cancelled=window.saved=window.hiddenClicked=false')
                    assert getattr(reader,method)('row')=='Scheduled for November 6, 2026'
                    assert page.evaluate('window.cancelled && !window.saved && !window.hiddenClicked')
        finally:browser.close()


def check_picker_across_months():
    with sync_playwright() as driver:
        browser=driver.chromium.launch(channel='msedge',headless=True)
        try:
            page=browser.new_page();reader=TasksBrowser(page)
            for label, direction, month, day in [('1 week ago','Previous','November',26),
                                                 ('In 1 week','Next','January',4)]:
                year = 2026 if direction == 'Previous' else 2027
                page.set_content(f'''<button aria-label="Scheduled for {label}" onclick="calendar.showModal()">Date</button>
                   <dialog id="calendar" aria-label="Date picker">
                    <span id="first">1 December 2026</span>
                    <button data-date-num="1" aria-pressed="false" aria-labelledby="first">1</button>
                    <button aria-label="{direction} month" onclick="turnMonth()">{direction}</button>
                    <button onclick="window.cancelled=true;calendar.close()">Cancel</button>
                    <button onclick="window.saved=true">Done</button>
                   </dialog>''')
                page.evaluate('''([month,day,year])=>{
                    window.turnMonth=()=>setTimeout(()=>{
                        const first=document.querySelector('#first');
                        first.textContent=[1,month,year].join(' ');
                        const text=document.createElement('span');text.id='selected';
                        text.textContent=[day,month,year,'Selected'].join(' ');
                        const button=document.createElement('button');button.dataset.dateNum=day;
                        button.setAttribute('aria-pressed','true');button.setAttribute('aria-labelledby',text.id);
                        first.after(text,button);
                    },100)
                }''',[month,day,year])
                assert reader.picker_date_label(page.get_by_role('button',name='Scheduled for '+label)) == f'Scheduled for {month} {day}, {year}'
                assert page.evaluate('window.cancelled && !window.saved')
        finally:browser.close()


if __name__=='__main__':
    unittest.main(exit=False)
    check_real_picker()
    check_duplicate_date_controls()
    check_picker_across_months()
    print('Exact date picker read and lightweight snapshot: OK')
