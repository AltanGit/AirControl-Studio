"""AirControl Studio • Coder by Altan Duran"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QStandardPaths
from PySide6.QtWidgets import QApplication, QMessageBox

from ui.main_window import MainWindow
from ui.styles import QSS


def main() -> int:
    try:
        log = RotatingFileHandler(Path(__file__).with_name("aircontrol.log"), maxBytes=524288,
                                  backupCount=1, encoding="utf-8", delay=True)
        logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s",
                            handlers=[log])
    except OSError:
        logging.basicConfig(level=logging.WARNING)
    app = QApplication(sys.argv)
    app.setApplicationName("AirControl Studio")
    app.setOrganizationName("Altan Duran")
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    app.setQuitOnLastWindowClosed(False)
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.TempLocation))
    lock = QLockFile(str(folder / "aircontrol-studio-altan-duran.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, "AirControl Studio",
                                "Uygulama zaten açık olabilir. Sistem tepsisini kontrol edin.")
        return 1
    try:
        window = MainWindow()
        app.aboutToQuit.connect(window.final_cleanup)
        def report_exception(kind: type[BaseException], error: BaseException, trace: object) -> None:
            logging.error("Uygulama hatası", exc_info=(kind, error, trace))
            window.shutdown()
            QMessageBox.critical(None, "AirControl Studio",
                                 "Beklenmeyen bir hata oluştu. Ayrıntılar için aircontrol.log dosyasına bakın.")

        sys.excepthook = report_exception
        window.show()
        return app.exec()
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
