"""Manual corrections preserve active sessions, original days and statistics."""
from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from study_core import Store,Timer,COLORS
from stats_core import build_report
from verify_timer import Clock


class AdjustTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.folder.name)/'test.sqlite3')
        self.a=self.store.save_category('ML',COLORS[0]);self.b=self.store.save_category('C++',COLORS[1])
        self.store.add_time({(self.a,'2026-11-03'):3600,(self.a,'2026-11-04'):1800,
                             (self.b,'2026-11-03'):600})
        self.clock=Clock();self.timer=Timer(self.store,self.clock.read,self.clock.wall)

    def tearDown(self):
        self.timer.close();self.folder.cleanup()

    def test_add_and_subtract_persist_and_update_statistics(self):
        self.timer.adjust_category_day(self.a,'2026-11-03',900)
        self.timer.adjust_category_day(self.a,'2026-11-03',-300)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),4200)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-04'),1800)
        self.assertEqual(self.timer.category_time(self.b,'2026-11-03'),600)
        report=build_report(self.timer.totals,self.store.categories(),'day',date(2026,11,3))
        self.assertEqual(report.total,4800)
        reopened=Store(self.store.path)
        try:self.assertEqual(reopened.totals(),self.timer.totals)
        finally:reopened.close()

    def test_add_to_empty_day_and_subtract_more_than_available(self):
        self.assertEqual(self.timer.adjust_category_day(self.a,'2026-11-05',120),120)
        self.assertEqual(self.timer.adjust_category_day(self.a,'2026-11-05',-900),-120)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-05'),0)
        self.assertEqual(self.store.totals(),self.timer.totals)

    def test_running_session_is_flushed_and_continues_after_zero(self):
        self.timer.start(self.a,'2026-11-03');self.clock.advance(12.5)
        self.timer.adjust_category_day(self.a,'2026-11-03',-10000)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),0)
        self.assertEqual(self.timer.active,self.a)
        self.assertEqual(self.timer.active_day,date(2026,11,3))
        self.clock.advance(5);self.timer.tick();self.timer.flush()
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),5)
        self.assertEqual(self.store.totals(),self.timer.totals)

    def test_editing_past_day_does_not_move_another_running_session(self):
        self.timer.start(self.a,'2026-11-04');self.clock.advance(7)
        self.timer.adjust_category_day(self.b,'2026-11-03',60)
        self.assertEqual(self.timer.active,self.a)
        self.assertEqual(self.timer.active_day,date(2026,11,4))
        self.assertEqual(self.timer.category_time(self.a,'2026-11-04'),1807)
        self.assertEqual(self.timer.category_time(self.b,'2026-11-03'),660)

    def test_merged_period_corrections_keep_original_day_buckets(self):
        self.store.groups.set('2026-11-03',True)
        self.timer.adjust_category_day(self.a,'2026-11-04',600)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),6000)
        self.timer.adjust_category_day(self.a,'2026-11-04',-3000)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),3000)
        self.store.groups.set('2026-11-03',False)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),3000)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-04'),0)
        self.assertEqual(self.timer.category_time(self.b,'2026-11-03'),600)

    def test_failed_correction_does_not_forget_saved_running_time(self):
        self.timer.start(self.a,'2026-11-03');self.clock.advance(12)
        with patch.object(self.store,'adjust_category_day',side_effect=OSError('Disk error')):
            with self.assertRaises(OSError):self.timer.adjust_category_day(self.a,'2026-11-03',600)
        self.assertEqual(self.timer.active,self.a)
        self.assertEqual(self.timer.category_time(self.a,'2026-11-03'),3612)
        self.assertEqual(self.store.totals(),self.timer.totals)

    def test_invalid_amount_or_unknown_category_leaves_totals_unchanged(self):
        before=self.store.totals()
        for amount in [0,True,float('nan'),float('inf'),10**1000,'60']:
            with self.assertRaises(ValueError):self.timer.adjust_category_day(self.a,'2026-11-03',amount)
        with self.assertRaises(ValueError):self.timer.adjust_category_day(999,'2026-11-03',60)
        self.assertEqual(self.store.totals(),before)
        self.assertEqual(self.timer.totals,before)


if __name__=='__main__':unittest.main()
