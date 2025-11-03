from PyQt5 import QtWidgets, QtGui
import sys
import os
from logic.invoice_processor import InvoiceProcessor
from logic.receipt_processor import ReceiptProcessor

class UploaderWindow(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Excel File Uploader")
        self.setGeometry(100, 100, 400, 200)
        self.init_ui()

    def init_ui(self):
        layout = QtWidgets.QVBoxLayout()

        self.file_path_input = QtWidgets.QLineEdit(self)
        self.file_path_input.setPlaceholderText("Select Excel file...")
        layout.addWidget(self.file_path_input)

        self.browse_button = QtWidgets.QPushButton("Browse", self)
        self.browse_button.clicked.connect(self.browse_file)
        layout.addWidget(self.browse_button)

        self.invoice_radio = QtWidgets.QRadioButton("Invoice", self)
        self.receipt_radio = QtWidgets.QRadioButton("Receipt", self)
        layout.addWidget(self.invoice_radio)
        layout.addWidget(self.receipt_radio)

        self.upload_button = QtWidgets.QPushButton("Upload", self)
        self.upload_button.clicked.connect(self.upload_file)
        layout.addWidget(self.upload_button)

        self.setLayout(layout)

    def browse_file(self):
        options = QtWidgets.QFileDialog.Options()
        file_name, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Select Excel File", "", "Excel Files (*.xlsx);;All Files (*)", options=options)
        if file_name:
            self.file_path_input.setText(file_name)

    def upload_file(self):
        file_path = self.file_path_input.text()
        if not os.path.isfile(file_path):
            QtWidgets.QMessageBox.warning(self, "Error", "Please select a valid file.")
            return

        if self.invoice_radio.isChecked():
            processor = InvoiceProcessor()
            processor.upload(file_path)
        elif self.receipt_radio.isChecked():
            processor = ReceiptProcessor()
            processor.upload(file_path)
        else:
            QtWidgets.QMessageBox.warning(self, "Error", "Please select either Invoice or Receipt.")

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = UploaderWindow()
    window.show()
    sys.exit(app.exec_())