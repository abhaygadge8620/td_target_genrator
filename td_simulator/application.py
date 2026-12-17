import logging
import sys
from pathlib import Path
from PyQt6.QtWidgets import QApplication,QMessageBox
from .configuration import load,Config
from .gui.main_window import MainWindow
from .utils.logging_setup import configure_logging

def main():
    app=QApplication(sys.argv); base=Path(__file__).resolve().parent.parent; path=base/'config.ini'
    try: config=load(path)
    except ValueError as exc:
        QMessageBox.warning(None,'Configuration error',f'{exc}\nUsing in-memory defaults. The damaged file was not replaced.')
        config=Config().validate()
    configure_logging(config,base); logging.getLogger(__name__).info('Application startup')
    window=MainWindow(config,path); window.show(); code=app.exec(); logging.getLogger(__name__).info('Application shutdown'); return code
