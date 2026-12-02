# Legacy launcher retained for users with older shortcuts.
import tkinter as tk
from qmyco_manager import Manager
if __name__=='__main__':
    ui=tk.Tk();Manager(ui);ui.mainloop()
