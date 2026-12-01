"""Reversible links between calendar dates after explicitly sleepless nights."""
from datetime import date,timedelta


class DayGroups:
    def __init__(self,db):
        self.db=db
        db.executescript('''CREATE TABLE IF NOT EXISTS sleepless_nights(day TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS merged_sleep_edits(
                day TEXT NOT NULL,end_day TEXT NOT NULL,wake_at TEXT,bed_at TEXT,
                PRIMARY KEY(day,end_day));''')

    def nights(self):return {r[0] for r in self.db.execute('SELECT day FROM sleepless_nights')}

    def start(self,day):
        day=date.fromisoformat(str(day));nights=self.nights()
        while day>date.min and (day-timedelta(days=1)).isoformat() in nights:day-=timedelta(days=1)
        return day

    def end(self,day):
        day=self.start(day);nights=self.nights()
        while day<date.max and day.isoformat() in nights:day+=timedelta(days=1)
        return day

    def set(self,day,enabled):
        day=date.fromisoformat(str(day)).isoformat()
        if enabled and day==date.max.isoformat():raise ValueError('No following day is available.')
        with self.db:
            if enabled:self.db.execute('INSERT OR IGNORE INTO sleepless_nights(day) VALUES(?)',(day,))
            else:self.db.execute('DELETE FROM sleepless_nights WHERE day=?',(day,))

    def calendar_groups(self):
        """Map every linked date to the calendar dates sharing its wake period."""
        nights = {date.fromisoformat(day) for day in self.nights()}
        groups = {}
        for first in sorted(nights):
            if first.isoformat() in groups:
                continue
            days = [first]
            while days[-1] in nights and days[-1] < date.max:
                days.append(days[-1] + timedelta(days=1))
            members = tuple(day.isoformat() for day in days)
            groups.update(dict.fromkeys(members, members))
        return groups

    def totals(self, values, *, split_groups=()):
        groups = self.calendar_groups()
        totals = {}
        for (cid, day), seconds in values.items():
            day = date.fromisoformat(str(day)).isoformat()
            key = (cid, groups.get(day, (day,))[0])
            totals[key] = totals.get(key, 0) + seconds
        if not split_groups:
            return totals
        result = {}
        for (cid, day), seconds in totals.items():
            members = groups.get(day, (day,)) if day in split_groups else (day,)
            for member in members:
                result[cid, member] = seconds / len(members)
        return result

    def calendar_days_off(self, days_off, split_groups):
        if not split_groups:
            return set(map(str, days_off))
        groups = self.calendar_groups()
        return {member for day in map(str, days_off)
                for member in (groups.get(day, (day,)) if day in split_groups else (day,))}
