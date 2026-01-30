import tkinter as tk
from tkinter import simpledialog, messagebox, ttk
import json
import os
from datetime import datetime
import threading
import time as time_module
import sys  # ← Путь к данным
import subprocess
import winreg
import os

def get_app_path():
    """Возвращает папку с исполняемым файлом"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))

# Создаём папку на всякий случай (защита от ошибок)
app_path = get_app_path()
os.makedirs(app_path, exist_ok=True)

DATA_FILE = "stupid_questions.json"

class StupidQuestionCounter:
    def __init__(self, root):
        self.root = root
        self.root.title("Счётчик тупых вопросов")
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)
        self.root.attributes('-alpha', 0.75)
        self.root.geometry("320x450+50+100")  # Фиксированная базовая высота
        
        # Загрузка данных
        self.load_data()
        
        # UI
        self.create_widgets()
        
        # Планировщик анимации
        self.start_scheduler()
        
        # Перетаскивание окна
        self.root.bind('<Button-1>', self.start_move)
        self.root.bind('<B1-Motion>', self.do_move)

    def add_to_startup(self):
        """Добавить в автозагрузку"""
        try:
            # Определяем путь к текущему исполняемому файлу (.exe или .py)
            if getattr(sys, 'frozen', False):
                exe_path = sys.executable  # Путь к .exe
            else:
                exe_path = sys.executable + 'w "' + os.path.abspath(__file__) + '"'  # pythonw + скрипт
            
            # Открываем ключ реестра текущего пользователя
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )
            
            # Добавляем запись
            winreg.SetValueEx(key, "StupidQuestionCounter", 0, winreg.REG_SZ, exe_path)
            winreg.CloseKey(key)
            
            messagebox.showinfo("✅ Готово!", "Приложение добавлено в автозагрузку!\nЗапустится после перезагрузки ПК.")
        
        except Exception as e:
            messagebox.showerror("❌ Ошибка", f"Не удалось добавить в автозагрузку:\n{str(e)}")

    def remove_from_startup(self):
        """Удалить из автозагрузки"""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.DeleteValue(key, "StupidQuestionCounter")
            winreg.CloseKey(key)
            messagebox.showinfo("✅ Удалено", "Приложение удалено из автозагрузки.")
        except FileNotFoundError:
            messagebox.showinfo("ℹ️ Информация", "Приложение не было добавлено в автозагрузку.")
        except Exception as e:
            messagebox.showerror("❌ Ошибка", f"Не удалось удалить:\n{str(e)}")
    
    def load_data(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                self.people = json.load(f)
        else:
            self.people = {}
    
    def save_data(self):
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.people, f, ensure_ascii=False, indent=2)
    
    def create_widgets(self):
        # Заголовок с кнопкой закрытия
        header = tk.Frame(self.root, bg="#e53935", height=30)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        tk.Label(header, text="🏆 ТУПЫЕ ВОПРОСЫ 🏆", 
                font=("Arial", 12, "bold"), fg="white", bg="#e53935").pack(side=tk.LEFT, padx=10)
        
        close_btn = tk.Button(header, text="✕", width=3, height=1,
                            command=self.root.quit, bg="#e53935", fg="white",
                            bd=0, activebackground="#c62828", activeforeground="white")
        close_btn.pack(side=tk.RIGHT, padx=5)

        startup_frame = tk.Frame(self.root)

        # Контейнер для прокрутки
        canvas_frame = tk.Frame(self.root)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Canvas + Scrollbar
        self.canvas = tk.Canvas(canvas_frame, bg="#fafafa", highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#fafafa")
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Связываем колесо мыши с прокруткой
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)  # Windows
        
        self.refresh_list()
        
        # Кнопки управления (фиксированная позиция внизу)
        btn_frame = tk.Frame(self.root, bg="#f5f5f5", height=50)
        btn_frame.pack(fill=tk.X, side=tk.BOTTOM)
        btn_frame.pack_propagate(False)
        
        tk.Button(btn_frame, text="➕ Добавить", 
                 command=self.add_person, width=10, bg="#4caf50", fg="white",
                 activebackground="#43a047").pack(side=tk.LEFT, padx=3, pady=5, expand=True)
        tk.Button(btn_frame, text="🗑 Удалить", 
                 command=self.remove_person, width=10, bg="#f44336", fg="white",
                 activebackground="#e53935").pack(side=tk.LEFT, padx=3, pady=5, expand=True)
        tk.Button(btn_frame, text="🔄 Сбросить", 
                 command=self.reset_week, width=10, bg="#ff9800", fg="white",
                 activebackground="#fb8c00").pack(side=tk.LEFT, padx=3, pady=5, expand=True)
        
        startup_frame.pack(pady=5)

        tk.Button(startup_frame, text="🚀 Автозапуск ВКЛ", 
                command=self.add_to_startup, bg="#c8e6c9", width=14).pack(side=tk.LEFT, padx=2)
        tk.Button(startup_frame, text="🛑 Автозапуск ВЫКЛ", 
                command=self.remove_from_startup, bg="#ffcdd2", width=14).pack(side=tk.LEFT, padx=2)
        
    
    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    
    def refresh_list(self):
        # Очистка старого списка
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        
        if not self.people:
            tk.Label(self.scrollable_frame, text="Список пуст 😴", 
                    font=("Arial", 12), fg="gray", bg="#fafafa", pady=20).pack()
            return
        
        # Сортировка по убыванию
        sorted_people = sorted(self.people.items(), key=lambda x: x[1], reverse=True)
        
        for idx, (name, count) in enumerate(sorted_people):
            # Чередуем цвета для лучшей читаемости
            bg_color = "#ffffff" if idx % 2 == 0 else "#f9f9f9"
            
            item = tk.Frame(self.scrollable_frame, bg=bg_color, relief=tk.RAISED, borderwidth=1)
            item.pack(fill=tk.X, pady=2, padx=3)
            
            # Имя
            tk.Label(item, text=name, font=("Arial", 11, "bold"), 
                    width=16, anchor="w", bg=bg_color, padx=8).pack(side=tk.LEFT, pady=5)
            
            # Счётчик
            count_label = tk.Label(item, text=str(count), font=("Arial", 14, "bold"), 
                                 width=4, bg="#ffcdd2", fg="#b71c1c")
            count_label.pack(side=tk.LEFT, padx=5, pady=5)
            
            # Кнопка +
            tk.Button(item, text="+", width=3, height=1,
                     command=lambda n=name: self.increment(n), 
                     bg="#ff8a80", fg="white", bd=0,
                     activebackground="#ff5252").pack(side=tk.RIGHT, padx=8, pady=5)
    
    def add_person(self):
        name = simpledialog.askstring("Добавить человека", "Имя:", parent=self.root)
        if name and name.strip():
            name = name.strip()
            if name not in self.people:
                self.people[name] = 0
                self.save_data()
                self.refresh_list()
            else:
                messagebox.showinfo("Уже есть", f"«{name}» уже в списке!", parent=self.root)
    
    def remove_person(self):
        if not self.people:
            messagebox.showinfo("Пусто", "Список и так пуст!", parent=self.root)
            return
        
        name = simpledialog.askstring("Удалить человека", "Имя:", parent=self.root)
        if name and name.strip() in self.people:
            if messagebox.askyesno("Подтвердить", f"Удалить «{name}»?", parent=self.root):
                del self.people[name.strip()]
                self.save_data()
                self.refresh_list()
    
    def increment(self, name):
        self.people[name] += 1
        self.save_data()
        self.refresh_list()
    
    def reset_week(self):
        if not self.people:
            messagebox.showinfo("Пусто", "Некого сбрасывать!", parent=self.root)
            return
            
        if messagebox.askyesno("Сброс недели", "Сбросить все счётчики на 0?", parent=self.root):
            for name in self.people:
                self.people[name] = 0
            self.save_data()
            self.refresh_list()
            messagebox.showinfo("Готово", "Счётчики сброшены! Новая неделя начинается 🔄", parent=self.root)
    
    # Перетаскивание окна
    def start_move(self, event):
        # Игнорируем перетаскивание при клике на кнопки и поля ввода
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        if widget and ("button" in str(widget).lower() or "entry" in str(widget).lower()):
            return
        self.x = event.x
        self.y = event.y
    
    def do_move(self, event):
        # Игнорируем перетаскивание при клике на кнопки и поля ввода
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        if widget and ("button" in str(widget).lower() or "entry" in str(widget).lower()):
            return
        x = self.root.winfo_x() + (event.x - self.x)
        y = self.root.winfo_y() + (event.y - self.y)
        self.root.geometry(f"+{x}+{y}")
    
    # Планировщик анимации
    def start_scheduler(self):
        def check_time():
            while True:
                now = datetime.now()
                is_friday = now.weekday() == 4  # 4 = пятница
                current_time = now.time()
                
                # Проверяем каждую минуту в диапазоне 16:30-16:31
                if is_friday and current_time.hour == 16 and current_time.minute == 30:
                    self.root.after(0, self.show_winner_animation)
                    time_module.sleep(70)  # Ждём >60 сек, чтобы не сработало повторно
                
                time_module.sleep(30)
        
        thread = threading.Thread(target=check_time, daemon=True)
        thread.start()
    
    def show_winner_animation(self):
        if not self.people:
            return
        
        # Находим победителя (максимум вопросов)
        winner = max(self.people.items(), key=lambda x: x[1])
        if winner[1] == 0:
            return  # Никто не набрал очков
        
        # Создаём отдельное окно для анимации
        anim = tk.Toplevel(self.root)
        anim.title("Победитель недели!")
        # Центрируем окно на экране
        screen_width = anim.winfo_screenwidth()
        screen_height = anim.winfo_screenheight()
        anim.geometry(f"450x350+{screen_width//2-225}+{screen_height//2-175}")
        anim.configure(bg="#ffebee")
        anim.attributes('-topmost', True)
        anim.attributes('-alpha', 0.0)
        anim.overrideredirect(True)
        
        # Фон для анимации
        canvas = tk.Canvas(anim, width=450, height=350, bg="#ffebee", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        
        # Текст победителя
        title = canvas.create_text(225, 80, text="🎉 ПОБЕДИТЕЛЬ НЕДЕЛИ 🎉",
                                 font=("Arial", 22, "bold"), fill="#b71c1c", width=400)
        winner_text = canvas.create_text(225, 160, text=winner[0].upper(),
                                       font=("Arial", 36, "bold"), fill="#d32f2f", width=400)
        count_text = canvas.create_text(225, 220, text=f"{winner[1]} тупых вопросов!",
                                      font=("Arial", 18), fill="#5d4037", width=400)
        crown = canvas.create_text(225, 270, text="👑👑👑", font=("Arial", 48), fill="#ffd600")
        
        # Анимация: плавное появление + подпрыгивание короны
        def fade_in(alpha=0.0):
            if alpha <= 1.0:
                anim.attributes('-alpha', alpha)
                anim.after(20, fade_in, alpha + 0.03)
            else:
                # Анимация короны
                def bounce_crown(step=0):
                    if step < 8:
                        offset = -15 if step % 2 == 0 else 0
                        canvas.move(crown, 0, offset)
                        anim.after(150, bounce_crown, step + 1)
                bounce_crown()
                anim.after(6000, anim.destroy)
        
        fade_in()
        
        # Сбрасываем счётчики после анимации
        def reset_later():
            time_module.sleep(7)
            self.root.after(0, self.reset_week)
        
        threading.Thread(target=reset_later, daemon=True).start()


if __name__ == "__main__":
    root = tk.Tk()
    # Стилизация ttk для скроллбара
    style = ttk.Style()
    style.theme_use('clam')
    style.configure("Vertical.TScrollbar", gripcount=0,
                    background="#e0e0e0", darkcolor="#e0e0e0", lightcolor="#e0e0e0",
                    troughcolor="#f5f5f5", bordercolor="#f5f5f5", arrowcolor="#757575")
    
    app = StupidQuestionCounter(root)
    root.mainloop()