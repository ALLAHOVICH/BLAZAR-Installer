import argparse
import os
import queue
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog

from PIL import Image, ImageChops, ImageDraw, ImageTk

import installer_core as core

WIDTH, HEIGHT = 900, 560
TEXT = "#eaeef8"
MUTED = "#8e96ae"
TINY = "#545a70"
ACCENT = (255, 122, 26)
ACCENT_LIGHT = (255, 166, 86)
SECONDARY = (34, 39, 64)
SECONDARY_HOVER = (50, 58, 92)
PANEL_FILL = (16, 20, 34, 215)
PANEL_EDGE = (78, 88, 128, 255)
OK = "#78e6a0"
ERROR = "#ff6060"


def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def assets_dir():
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", base_dir()), "assets")
    return os.path.join(base_dir(), "assets")


def load_image(name, size=None):
    try:
        image = Image.open(os.path.join(assets_dir(), name)).convert("RGBA")
        if size:
            image = image.resize(size, Image.LANCZOS)
        return image
    except (OSError, ValueError):
        return None


def rounded(w, h, radius, fill, outline=None, width=2):
    scale = 4
    img = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, w * scale - 1, h * scale - 1), radius * scale,
                           fill=fill, outline=outline, width=width * scale)
    return img.resize((w, h), Image.LANCZOS)


class Button:
    def __init__(self, app, x, y, w, h, text, primary, command):
        self.app = app
        self.command = command
        self.image_n = ImageTk.PhotoImage(app.button_image(w, h, primary, False))
        self.image_h = ImageTk.PhotoImage(app.button_image(w, h, primary, True))
        app.keep(self.image_n, self.image_h)
        self.tag = "btn_%d" % id(self)
        self.item = app.canvas.create_image(x, y, anchor="nw", image=self.image_n,
                                            tags=("content", self.tag))
        color = "#181006" if primary else TEXT
        app.canvas.create_text(x + w // 2, y + h // 2, text=text, fill=color,
                               font=app.font_btn, tags=("content", self.tag))
        app.canvas.tag_bind(self.tag, "<Enter>", self.enter)
        app.canvas.tag_bind(self.tag, "<Leave>", self.leave)
        app.canvas.tag_bind(self.tag, "<Button-1>", self.click)

    def enter(self, _event):
        self.app.canvas.itemconfig(self.item, image=self.image_h)
        self.app.root.config(cursor="hand2")

    def leave(self, _event):
        self.app.canvas.itemconfig(self.item, image=self.image_n)
        self.app.root.config(cursor="")

    def click(self, _event):
        self.command()


class Check:
    def __init__(self, app, x, y, text, variable):
        self.app = app
        self.variable = variable
        self.x, self.y = x, y
        self.tag = "chk_%d" % id(self)
        self.item = app.canvas.create_image(x, y, anchor="nw",
                                            image=app.check_image(variable.get()),
                                            tags=("content", self.tag))
        app.canvas.create_text(x + 32, y + 10, anchor="w", text=text, fill=TEXT,
                               font=app.font_small, tags=("content", self.tag))
        app.canvas.tag_bind(self.tag, "<Button-1>", self.toggle)
        app.canvas.tag_bind(self.tag, "<Enter>", lambda e: app.root.config(cursor="hand2"))
        app.canvas.tag_bind(self.tag, "<Leave>", lambda e: app.root.config(cursor=""))

    def toggle(self, _event):
        self.variable.set(not self.variable.get())
        self.app.canvas.itemconfig(self.item, image=self.app.check_image(self.variable.get()))


class Setup:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("BLAZAR — установка")
        self.root.geometry("%dx%d+%d+%d" % (WIDTH, HEIGHT,
                                           (self.root.winfo_screenwidth() - WIDTH) // 2,
                                           (self.root.winfo_screenheight() - HEIGHT) // 2))
        self.root.resizable(False, False)
        self.root.configure(bg="#07080f")
        icon = load_image("icon.png", (64, 64))
        if icon:
            self.icon_photo = ImageTk.PhotoImage(icon)
            self.root.iconphoto(True, self.icon_photo)

        self.canvas = tk.Canvas(self.root, width=WIDTH, height=HEIGHT,
                                highlightthickness=0, bd=0, bg="#07080f")
        self.canvas.pack()
        self.refs = []

        self.font_title = tkfont.Font(family="Segoe UI", size=22, weight="bold")
        self.font = tkfont.Font(family="Segoe UI", size=11)
        self.font_small = tkfont.Font(family="Segoe UI", size=10)
        self.font_tiny = tkfont.Font(family="Segoe UI", size=8)
        self.font_btn = tkfont.Font(family="Segoe UI", size=11, weight="bold")

        self.target = core.install_dir()
        self.state = "welcome"
        self.busy = False
        self.progress = (0, 0)
        self.status = ""
        self.message = ""
        self.done_version = ""
        self.shortcuts = tk.BooleanVar(value=True)
        self.run_after = tk.BooleanVar(value=True)
        self.launched = False
        self.queue = queue.Queue()
        self.bar_rect = (self.panel_x() + 30, 208 + 190, WIDTH - 160 - 60, 18)

        self.draw_background()
        self.draw_page()
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.root.after(100, self.poll)

    def panel_x(self):
        return 80

    def keep(self, *items):
        self.refs.extend(items)

    def draw_background(self):
        background = load_image("background.png", (WIDTH, HEIGHT))
        nebula = load_image("nebula.png", (WIDTH, HEIGHT))
        if background and nebula:
            neb = nebula.convert("RGB").point(lambda v: int(v * 0.55))
            comp = ImageChops.add(background.convert("RGB"), neb).convert("RGBA")
        elif background:
            comp = background
        else:
            comp = Image.new("RGBA", (WIDTH, HEIGHT), (8, 10, 20, 255))
            draw = ImageDraw.Draw(comp)
            for y in range(HEIGHT):
                t = y / HEIGHT
                draw.line((0, y, WIDTH, y), fill=(int(7 + 11 * t), int(8 + 14 * t), int(16 + 26 * t), 255))
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for y in range(HEIGHT):
            alpha = int(30 + 90 * (y / HEIGHT))
            draw.line((0, y, WIDTH, y), fill=(4, 5, 10, alpha))
        comp = Image.alpha_composite(comp, overlay)
        self.bg_photo = ImageTk.PhotoImage(comp)
        self.keep(self.bg_photo)
        self.canvas.create_image(0, 0, anchor="nw", image=self.bg_photo)

        logo = load_image("logo.png", (360, 127))
        if logo:
            self.logo_photo = ImageTk.PhotoImage(logo)
            self.keep(self.logo_photo)
            self.canvas.create_image(WIDTH // 2, 30 + 63, image=self.logo_photo)
        else:
            self.canvas.create_text(WIDTH // 2, 90, text="BLAZAR", fill="#ff7a1a",
                                    font=tkfont.Font(family="Segoe UI", size=34, weight="bold"))
        self.canvas.create_text(WIDTH // 2, 178, text="У С Т А Н О В Щ И К   И Г Р Ы",
                                fill=MUTED, font=self.font_tiny)

        panel = rounded(740, 300, 18, PANEL_FILL, PANEL_EDGE, 2)
        self.panel_photo = ImageTk.PhotoImage(panel)
        self.keep(self.panel_photo)
        self.canvas.create_image(80, 208, anchor="nw", image=self.panel_photo)

    def button_image(self, w, h, primary, hover):
        if primary:
            fill = ACCENT_LIGHT if hover else ACCENT
            border = (255, 190, 120, 255)
        else:
            fill = SECONDARY_HOVER if hover else SECONDARY
            border = (96, 112, 170, 255) if hover else (64, 72, 106, 255)
        return rounded(w, h, 13, fill, border, 2)

    def check_image(self, checked):
        scale = 4
        img = Image.new("RGBA", (20 * scale, 20 * scale), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        edge = ACCENT if checked else (86, 96, 130)
        draw.rounded_rectangle((0, 0, 20 * scale - 1, 20 * scale - 1), 5 * scale,
                               fill=(22, 27, 44, 255), outline=edge, width=2 * scale)
        if checked:
            draw.line((4 * scale, 10 * scale, 9 * scale, 15 * scale), fill=ACCENT, width=3 * scale)
            draw.line((9 * scale, 15 * scale, 16 * scale, 5 * scale), fill=ACCENT, width=3 * scale)
        photo = ImageTk.PhotoImage(img.resize((20, 20), Image.LANCZOS))
        self.keep(photo)
        return photo

    def fit(self, text, font, width):
        if font.measure(text) <= width:
            return text
        cut = text
        while cut and font.measure(cut + "…") > width:
            cut = cut[:-1]
        return cut + "…"

    def draw_page(self):
        self.canvas.delete("content")
        left = 80
        top = 208
        if self.state == "welcome":
            self.canvas.create_text(left + 30, top + 26, anchor="w",
                                    text="Куда установить игру", fill=MUTED, font=self.font,
                                    tags=("content",))
            self.canvas.create_text(left + 30, top + 56, anchor="w",
                                    text=self.fit(self.target, self.font_small, 500),
                                    fill=TEXT, font=self.font_small, tags=("content",))
            Button(self, WIDTH - 80 - 30 - 160, top + 38, 160, 34, "ИЗМЕНИТЬ", False, self.choose_dir)
            installed = core.installed_version(self.target)
            if os.path.isfile(os.path.join(self.target, "BLAZAR.exe")):
                line = "Установлено: %s" % (installed or "неизвестно")
                color = OK
            else:
                line = "Игра ещё не установлена"
                color = MUTED
            self.canvas.create_text(left + 30, top + 82, anchor="w", text=line,
                                    fill=color, font=self.font_small, tags=("content",))
            Check(self, left + 30, top + 128, "Создать ярлык на рабочем столе", self.shortcuts)
            Check(self, left + 30, top + 162, "Запустить игру после установки", self.run_after)
            label = "ПЕРЕУСТАНОВИТЬ" if os.path.isfile(os.path.join(self.target, "BLAZAR.exe")) else "УСТАНОВИТЬ"
            Button(self, WIDTH - 80 - 266, top + 300 - 68, 236, 50, label, True, self.start_install)
            Button(self, WIDTH - 80 - 266 - 172, top + 300 - 68, 156, 50, "ЗАКРЫТЬ", False, self.root.destroy)
        elif self.state == "progress":
            self.canvas.create_text(WIDTH // 2, top + 60, text="Установка BLAZAR",
                                    fill=TEXT, font=self.font_title, tags=("content",))
            self.canvas.create_text(WIDTH // 2, top + 120,
                                    text=self.fit(self.status, self.font_small, 680),
                                    fill=MUTED, font=self.font_small, tags=("content",))
            bar_x, bar_y, bar_w, bar_h = self.bar_rect
            track = ImageTk.PhotoImage(rounded(bar_w, bar_h, 9, (22, 26, 42, 255),
                                               (60, 68, 100, 255), 1))
            self.keep(track)
            self.canvas.create_image(bar_x, bar_y, anchor="nw", image=track, tags=("content", "bar"))
            self.bar_fill = None
            self.percent = self.canvas.create_text(bar_x + bar_w, bar_y - 22, anchor="e",
                                                   text="", fill=TEXT, font=self.font_tiny,
                                                   tags=("content",))
            self.update_progress(*self.progress)
        elif self.state == "finish":
            planet = load_image("planet.png", (150, 150))
            if planet:
                self.planet_photo = ImageTk.PhotoImage(planet)
                self.keep(self.planet_photo)
                self.canvas.create_image(left + 30, top + 40, anchor="nw",
                                         image=self.planet_photo, tags=("content",))
            self.canvas.create_text(left + 210, top + 60, anchor="w", text="Готово",
                                    fill=OK, font=self.font_title, tags=("content",))
            self.canvas.create_text(left + 210, top + 104, anchor="w",
                                    text="BLAZAR %s установлена" % self.done_version,
                                    fill=TEXT, font=self.font, tags=("content",))
            self.canvas.create_text(left + 210, top + 138, anchor="w",
                                    text="Ярлык добавлен на рабочий стол",
                                    fill=MUTED, font=self.font_small, tags=("content",))
            Button(self, WIDTH - 80 - 266, top + 300 - 68, 236, 50, "ЗАПУСТИТЬ", True, self.launch)
            Button(self, WIDTH - 80 - 266 - 172, top + 300 - 68, 156, 50, "ЗАКРЫТЬ", False, self.root.destroy)
        elif self.state == "error":
            self.canvas.create_text(left + 30, top + 40, anchor="w",
                                    text="Не удалось установить", fill=ERROR, font=self.font_title,
                                    tags=("content",))
            self.canvas.create_text(left + 30, top + 92, anchor="w",
                                    text=self.fit(self.message, self.font_small, 680),
                                    fill=TEXT, font=self.font_small, tags=("content",))
            self.canvas.create_text(left + 30, top + 120, anchor="w",
                                    text="Проверьте соединение и попробуйте снова",
                                    fill=MUTED, font=self.font_small, tags=("content",))
            Button(self, WIDTH - 80 - 266, top + 300 - 68, 236, 50, "ПОВТОРИТЬ", True, self.start_install)
            Button(self, WIDTH - 80 - 266 - 172, top + 300 - 68, 156, 50, "ЗАКРЫТЬ", False, self.root.destroy)

    def update_progress(self, got, total):
        self.progress = (got, total)
        if self.state != "progress":
            return
        bar_x, bar_y, bar_w, bar_h = self.bar_rect
        if hasattr(self, "bar_fill") and self.bar_fill:
            self.canvas.delete(self.bar_fill)
            self.bar_fill = None
        if total > 0:
            ratio = max(0.0, min(1.0, got / total))
            width = max(18, int(bar_w * ratio))
            fill_img = ImageTk.PhotoImage(rounded(width, bar_h, 9, ACCENT,
                                                  (255, 170, 90, 255), 1))
            self.keep(fill_img)
            self.bar_fill = self.canvas.create_image(bar_x, bar_y, anchor="nw",
                                                     image=fill_img, tags=("content",))
            self.canvas.itemconfig(self.percent, text="%d%%" % int(ratio * 100))
        else:
            self.canvas.itemconfig(self.percent, text="…")
        self.canvas.tag_raise("content")

    def choose_dir(self):
        initial = self.target if os.path.isdir(self.target) else (os.path.dirname(self.target) or self.target)
        path = filedialog.askdirectory(parent=self.root, initialdir=initial,
                                       title="Выберите папку для установки")
        if path:
            self.target = os.path.normpath(path)
            self.draw_page()

    def start_install(self):
        if self.busy:
            return
        self.busy = True
        self.progress = (0, 0)
        self.status = "Проверка обновлений…"
        self.state = "progress"
        self.draw_page()
        threading.Thread(target=self.worker, daemon=True).start()

    def worker(self):
        try:
            version, target = core.install(self.target, None, self.progress_cb,
                                            shortcuts=self.shortcuts.get())
            self.queue.put(("done", (version, target)))
        except Exception as exc:
            self.queue.put(("error", str(exc)))

    def progress_cb(self, got, total):
        self.queue.put(("progress", (got, total)))

    def poll(self):
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "progress":
                    got, total = payload
                    self.status = "Скачивание…"
                    self.update_progress(got, total)
                elif kind == "done":
                    self.busy = False
                    self.done_version = payload[0]
                    self.state = "finish"
                    self.draw_page()
                    if self.run_after.get():
                        self.launch()
                elif kind == "error":
                    self.busy = False
                    self.message = payload
                    self.state = "error"
                    self.draw_page()
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def launch(self):
        if self.launched:
            return
        core.launch(self.target)
        self.launched = True

    def run(self):
        self.root.mainloop()


def silent(args):
    try:
        version, target = core.install(args.dir, args.manifest, None,
                                       shortcuts=not args.no_shortcuts)
        print("installed", version, target, flush=True)
        if args.launch:
            core.launch(target)
        return 0
    except Exception as exc:
        print("error:", exc, flush=True)
        return 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--dir", default=None)
    parser.add_argument("--no-shortcuts", action="store_true")
    parser.add_argument("--launch", action="store_true")
    args = parser.parse_args()
    if args.silent:
        return silent(args)
    Setup().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
