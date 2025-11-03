def is_excel_file(file_path):
    return file_path.endswith(('.xlsx', '.xls'))

def read_excel_file(file_path):
    import pandas as pd
    return pd.read_excel(file_path)

def get_file_name(file_path):
    import os
    return os.path.basename(file_path)

def get_file_extension(file_path):
    import os
    return os.path.splitext(file_path)[1]