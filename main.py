from PyQt6.QtWidgets import QApplication
from logic import *

def main() -> None:
    '''opens the AgNC analysis suite.'''
    application = QApplication([])
    window = Logic()
    window.show()
    application.exec()

if __name__ == '__main__':
    main()