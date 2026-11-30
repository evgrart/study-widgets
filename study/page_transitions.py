"""Small retained-page slide transition; no screenshots, fades or timer state changes."""
import time
import tkinter as tk


class PageStack:
    def __init__(self, parent, duration=230):
        self.parent = parent
        self.duration = duration / 1000
        self.current = None
        self.previous = None
        self.job = None
        self.sign = 1
        self.fraction = 1.0
        parent.bind('<Destroy>', lambda e: self.stop() if e.widget is parent else None, add='+')

    def stop(self):
        if self.job is not None:
            try:
                self.parent.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None

    def settle(self):
        self.stop()
        if self.previous is not None:
            self.previous.place_forget()
            self.previous = None
        if self.current is not None:
            self.current.place(x=0, y=0, relwidth=1, relheight=1)
        self.fraction = 1.0

    def show(self, page, direction=1, animate=True):
        # Avoid animating hidden or off-screen windows.
        visible = (self.parent.winfo_ismapped() and self.parent.winfo_width() > 1
                   and 0 <= self.parent.winfo_rootx() < self.parent.winfo_screenwidth()
                   and 0 <= self.parent.winfo_rooty() < self.parent.winfo_screenheight())
        animate = animate and visible and self.duration > 0
        if self.current is page:
            if not animate:
                self.settle()
            return

        old = self.current
        if animate and self.previous is page:
            # The same two pages are still on screen at the start of the return slide.
            self.stop()
            start_fraction = 1.0 - self.fraction
            self.sign = -self.sign
        else:
            self.settle()
            start_fraction = 0.0
            self.sign = 1 if direction >= 0 else -1

        self.current = page
        self.previous = old
        page.lift()
        if old is None or not animate or start_fraction >= 1.0:
            self.settle()
            return

        duration = max(min(0.09, self.duration), self.duration * (1.0 - start_fraction))
        self.draw(start_fraction)
        elapsed = 0.0
        last_frame = 0.0

        def start():
            nonlocal last_frame
            last_frame = time.perf_counter()
            self.job = self.parent.after(10, step)

        def step():
            nonlocal elapsed, last_frame
            now = time.perf_counter()
            # Keep a delayed redraw from advancing the slide by several frames at once.
            elapsed += min(now - last_frame, 0.025)
            last_frame = now
            progress = min(1.0, elapsed / duration)
            eased = progress * progress * (3.0 - 2.0 * progress)
            self.draw(start_fraction + (1.0 - start_fraction) * eased)
            if progress >= 1.0:
                self.job = self.parent.after_idle(self.settle)
            else:
                self.job = self.parent.after(10, step)

        self.job = self.parent.after_idle(start)

    def draw(self, fraction):
        width = self.parent.winfo_width()
        distance = round(width * (1.0 - fraction))
        incoming_x = self.sign * distance
        self.current.place(x=incoming_x, y=0, relwidth=1, relheight=1)
        self.previous.place_configure(x=incoming_x - self.sign * width)
        self.fraction = 1.0 - distance / width
