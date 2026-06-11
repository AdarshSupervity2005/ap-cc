# To Convert Folder

This folder is used for automatic file conversion from JSON and Excel formats to CSV.

## How to Use

### 1. Add Files to Convert
Simply drop your JSON (.json) or Excel (.xlsx, .xls) files into this folder.

### 2. Convert Files
Run one of these commands from the scripts directory:

**Process all files once:**
```bash
python file_converter.py --process-folder
```

**Watch folder continuously:**
```bash
python file_converter.py --watch-folder
```

**Watch with custom interval:**
```bash
python file_converter.py --watch-folder --watch-interval 10
```

## What Happens

1. **Original Files**: After conversion, original files are moved to `to_convert/processed/` folder
2. **Converted Files**: CSV files are created in the `scripts/converted/` folder
3. **File Organization**: 
   - Input: `scripts/to_convert/your_file.json`
   - Output: `scripts/converted/your_file.csv`
   - Processed: `scripts/to_convert/processed/your_file.json`

## Supported Formats

- **JSON files** (.json)
- **Excel files** (.xlsx, .xls)

## Examples

### Single Conversion
```bash
# Add files to to_convert folder
cp data.json to_convert/
cp spreadsheet.xlsx to_convert/

# Process them
python file_converter.py --process-folder
```

### Continuous Monitoring
```bash
# Start watching (runs until Ctrl+C)
python file_converter.py --watch-folder
```

## Notes

- The script handles various JSON structures (arrays, objects, nested data)
- For Excel files with multiple sheets, it converts the first sheet
- Original files are safely moved to `processed/` folder after conversion
- CSV files are created with the same name as the original file 