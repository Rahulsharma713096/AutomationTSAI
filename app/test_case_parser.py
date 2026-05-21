import pandas as pd
import os


def parse_test_cases(file_path: str):
    """
    Parses an Excel or CSV file for test cases.
    Expected columns: 'ID', 'Description', 'Task'
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == '.csv':
        df = pd.read_csv(file_path)
    elif ext in ['.xlsx', '.xls']:
        df = pd.read_excel(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")

    # Check if 'Task' column exists
    if 'Task' not in df.columns:
        if 'Description' in df.columns:
            df['Task'] = df['Description']
        else:
            df['Task'] = df.iloc[:, 0]

    return df.to_dict('records')
