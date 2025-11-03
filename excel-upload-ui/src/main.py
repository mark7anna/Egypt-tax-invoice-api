from PyQt5 import QtWidgets
import sys
from logic.invoice_processor import InvoiceProcessor
from logic.receipt_processor import ReceiptProcessor

class UploaderWindow(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Excel Upload UI")
        self.setGeometry(100, 100, 400, 200)

        self.layout = QtWidgets.QVBoxLayout()

        self.file_input = QtWidgets.QLineEdit(self)
        self.layout.addWidget(self.file_input)

        self.browse_button = QtWidgets.QPushButton("Browse", self)
        self.browse_button.clicked.connect(self.browse_file)
        self.layout.addWidget(self.browse_button)

        self.invoice_radio = QtWidgets.QRadioButton("Invoice", self)
        self.receipt_radio = QtWidgets.QRadioButton("Receipt", self)
        self.layout.addWidget(self.invoice_radio)
        self.layout.addWidget(self.receipt_radio)

        self.upload_button = QtWidgets.QPushButton("Upload", self)
        self.upload_button.clicked.connect(self.upload_file)
        self.layout.addWidget(self.upload_button)

        self.setLayout(self.layout)

    def browse_file(self):
        options = QtWidgets.QFileDialog.Options()
        file_name, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Select Excel File", "", "Excel Files (*.xlsx);;All Files (*)", options=options)
        if file_name:
            self.file_input.setText(file_name)

    def upload_file(self):
        file_path = self.file_input.text()
        if self.invoice_radio.isChecked():
            processor = InvoiceProcessor()
            processor.upload(file_path)
        elif self.receipt_radio.isChecked():
            processor = ReceiptProcessor()
            processor.upload(file_path)
        else:
            QtWidgets.QMessageBox.warning(self, "Error", "Ple   ase select either Invoice or Receipt.")

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = UploaderWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()