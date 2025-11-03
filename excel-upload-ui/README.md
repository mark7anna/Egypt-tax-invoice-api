# Excel Upload UI

This project provides a user-friendly interface for uploading Excel files, allowing users to choose whether the file is an invoice or a receipt. The application is designed to streamline the process of managing financial documents by providing a simple and intuitive graphical user interface.

## Project Structure

```
excel-upload-ui
├── src
│   ├── main.py                # Entry point of the application
│   ├── ui
│   │   └── uploader_window.py  # GUI for uploading Excel files
│   ├── logic
│   │   ├── invoice_processor.py # Logic for processing invoice files
│   │   └── receipt_processor.py  # Logic for processing receipt files
│   └── utils
│       └── file_utils.py       # Utility functions for file handling
├── requirements.txt            # Project dependencies
└── README.md                   # Project documentation
```

## Setup Instructions

1. **Clone the repository**:
   ```
   git clone <repository-url>
   cd excel-upload-ui
   ```

2. **Install dependencies**:
   It is recommended to use a virtual environment. You can create one using:
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```
   Then install the required packages:
   ```
   pip install -r requirements.txt
   ```

## Usage Guidelines

1. **Run the application**:
   Execute the following command to start the application:
   ```
   python src/main.py
   ```

2. **Upload Excel Files**:
   - Use the graphical interface to select an Excel file.
   - Choose whether the file is an invoice or a receipt.
   - Click the upload button to process the file.

## Features

- User-friendly interface for selecting and uploading Excel files.
- Option to specify the type of document (invoice or receipt).
- Validation and processing of uploaded files.
- Error handling and user feedback for successful or failed uploads.

## Contributing

Contributions are welcome! Please feel free to submit a pull request or open an issue for any suggestions or improvements.