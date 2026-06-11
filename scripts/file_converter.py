#!/usr/bin/env python3
"""
File Converter Script
Converts JSON and Excel files to CSV format.

Usage:
    # Convert single files
    python file_converter.py <input_file> [output_file]
    
    # Convert files from to_convert folder
    python file_converter.py --process-folder
    
    # Watch to_convert folder continuously
    python file_converter.py --watch-folder

Supported formats:
    - JSON files (.json)
    - Excel files (.xlsx, .xls)

Output:
    - CSV files (.csv)

Auto-conversion:
    - Place files in scripts/to_convert/ folder
    - Run with --process-folder or --watch-folder
    - Converted files go to scripts/converted/
    - Original files moved to scripts/to_convert/processed/
"""

import argparse
import json
import os
import sys
import time
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional

import pandas as pd


class FileConverter:
    """Handles conversion of JSON and Excel files to CSV format."""

    def __init__(self):
        self.supported_input_formats = {".json", ".xlsx", ".xls"}
        self.output_format = ".csv"

    def is_supported_format(self, file_path: str) -> bool:
        """Check if the file format is supported."""
        return Path(file_path).suffix.lower() in self.supported_input_formats

    def convert_json_to_csv(self, input_file: str, output_file: str) -> bool:
        """Convert JSON file to CSV."""
        try:
            with open(input_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Handle different JSON structures
            if isinstance(data, list):
                # List of dictionaries
                if data and isinstance(data[0], dict):
                    df = pd.DataFrame(data)
                else:
                    # List of primitives
                    df = pd.DataFrame(data, columns=["value"])
            elif isinstance(data, dict):
                # Single dictionary or nested structure
                if all(isinstance(v, (list, dict)) for v in data.values()):
                    # Nested structure - try to flatten
                    df = pd.json_normalize(data)
                else:
                    # Simple key-value pairs
                    df = pd.DataFrame([data])
            else:
                # Single value
                df = pd.DataFrame([{"value": data}])

            # Write to CSV
            df.to_csv(output_file, index=False)
            return True

        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON format in {input_file}: {e}")
            return False
        except Exception as e:
            print(f"Error converting JSON file {input_file}: {e}")
            return False

    def convert_excel_to_csv(self, input_file: str, output_file: str) -> bool:
        """Convert Excel file to CSV."""
        try:
            # Read the Excel file
            # If multiple sheets exist, read the first one by default
            excel_file = pd.ExcelFile(input_file)
            sheet_names = excel_file.sheet_names

            if len(sheet_names) > 1:
                print(f"Multiple sheets found in {input_file}: {sheet_names}")
                print(f"Converting the first sheet: '{sheet_names[0]}'")

            # Read the first sheet
            df = pd.read_excel(input_file, sheet_name=sheet_names[0])

            # Write to CSV
            df.to_csv(output_file, index=False)
            return True

        except Exception as e:
            print(f"Error converting Excel file {input_file}: {e}")
            return False

    def convert_file(self, input_file: str, output_file: Optional[str] = None) -> bool:
        """Convert a file to CSV format."""
        if not os.path.exists(input_file):
            print(f"Error: Input file {input_file} does not exist")
            return False

        if not self.is_supported_format(input_file):
            print(
                f"Error: Unsupported file format. Supported formats: {', '.join(self.supported_input_formats)}"
            )
            return False

        # Generate output filename if not provided
        if output_file is None:
            input_path = Path(input_file)
            output_file = str(input_path.with_suffix(".csv"))

        # Ensure output directory exists
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert based on file type
        input_ext = Path(input_file).suffix.lower()

        if input_ext == ".json":
            success = self.convert_json_to_csv(input_file, output_file)
        elif input_ext in [".xlsx", ".xls"]:
            success = self.convert_excel_to_csv(input_file, output_file)
        else:
            print(f"Error: Unsupported file format: {input_ext}")
            return False

        if success:
            print(f"Successfully converted {input_file} to {output_file}")

        return success

    def convert_multiple_files(
        self, input_pattern: str, output_dir: Optional[str] = None
    ) -> int:
        """Convert multiple files matching a pattern."""
        from glob import glob

        files = glob(input_pattern)
        if not files:
            print(f"No files found matching pattern: {input_pattern}")
            return 0

        success_count = 0

        for file_path in files:
            if self.is_supported_format(file_path):
                if output_dir:
                    output_file = os.path.join(
                        output_dir, Path(file_path).stem + ".csv"
                    )
                else:
                    output_file = None

                if self.convert_file(file_path, output_file):
                    success_count += 1

        return success_count

    def process_to_convert_folder(self, scripts_dir: str = None) -> int:
        """Process all files in the to_convert folder."""
        if scripts_dir is None:
            scripts_dir = os.path.dirname(os.path.abspath(__file__))

        to_convert_dir = os.path.join(scripts_dir, "to_convert")
        converted_dir = os.path.join(scripts_dir, "converted")

        # Create directories if they don't exist
        os.makedirs(to_convert_dir, exist_ok=True)
        os.makedirs(converted_dir, exist_ok=True)

        if not os.path.exists(to_convert_dir):
            print(f"Error: to_convert directory not found at {to_convert_dir}")
            return 0

        files_to_process = []
        for file_name in os.listdir(to_convert_dir):
            file_path = os.path.join(to_convert_dir, file_name)
            if os.path.isfile(file_path) and self.is_supported_format(file_path):
                files_to_process.append(file_path)

        if not files_to_process:
            print(f"No supported files found in {to_convert_dir}")
            return 0

        success_count = 0

        for file_path in files_to_process:
            file_name = os.path.basename(file_path)
            output_file = os.path.join(converted_dir, Path(file_name).stem + ".csv")

            if self.convert_file(file_path, output_file):
                success_count += 1
                # Move the original file to a processed subfolder
                processed_dir = os.path.join(to_convert_dir, "processed")
                os.makedirs(processed_dir, exist_ok=True)
                try:
                    shutil.move(file_path, os.path.join(processed_dir, file_name))
                    print(f"Moved {file_name} to processed folder")
                except Exception as e:
                    print(
                        f"Warning: Could not move {file_name} to processed folder: {e}"
                    )

        return success_count

    def watch_to_convert_folder(
        self, scripts_dir: str = None, interval: int = 5
    ) -> None:
        """Continuously watch the to_convert folder for new files."""
        if scripts_dir is None:
            scripts_dir = os.path.dirname(os.path.abspath(__file__))

        to_convert_dir = os.path.join(scripts_dir, "to_convert")

        print(f"Watching {to_convert_dir} for new files...")
        print(f"Checking every {interval} seconds. Press Ctrl+C to stop.")

        try:
            while True:
                converted_count = self.process_to_convert_folder(scripts_dir)
                if converted_count > 0:
                    print(f"Processed {converted_count} files")
                time.sleep(interval)
        except KeyboardInterrupt:
            print("\nStopping file watcher...")


def main():
    """Main function to handle command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Convert JSON and Excel files to CSV format",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Convert single files
    python file_converter.py data.json
    python file_converter.py data.xlsx output.csv
    
    # Convert multiple files
    python file_converter.py "*.json" --output-dir csv_files/
    python file_converter.py data.xlsx --output-dir ./converted/
    
    # Process files in to_convert folder
    python file_converter.py --process-folder
    
    # Watch to_convert folder continuously
    python file_converter.py --watch-folder
    python file_converter.py --watch-folder --watch-interval 10
        """,
    )

    parser.add_argument(
        "input_file",
        nargs="?",
        help="Input file path or pattern (supports wildcards for multiple files)",
    )

    parser.add_argument(
        "output_file",
        nargs="?",
        help="Output CSV file path (optional, defaults to input filename with .csv extension)",
    )

    parser.add_argument(
        "--output-dir",
        help="Output directory for converted files (used with wildcard patterns)",
    )

    parser.add_argument(
        "--list-formats", action="store_true", help="List supported input formats"
    )

    parser.add_argument(
        "--process-folder",
        action="store_true",
        help="Process all files in the to_convert folder once",
    )

    parser.add_argument(
        "--watch-folder",
        action="store_true",
        help="Continuously watch the to_convert folder for new files",
    )

    parser.add_argument(
        "--watch-interval",
        type=int,
        default=5,
        help="Interval in seconds for watching the folder (default: 5)",
    )

    args = parser.parse_args()

    converter = FileConverter()

    if args.list_formats:
        print("Supported input formats:")
        for fmt in sorted(converter.supported_input_formats):
            print(f"  {fmt}")
        return

    if args.process_folder:
        scripts_dir = os.path.dirname(os.path.abspath(__file__))
        success_count = converter.process_to_convert_folder(scripts_dir)
        print(f"Successfully processed {success_count} files from to_convert folder")
        return

    if args.watch_folder:
        scripts_dir = os.path.dirname(os.path.abspath(__file__))
        converter.watch_to_convert_folder(scripts_dir, args.watch_interval)
        return

    if not args.input_file:
        parser.error(
            "input_file is required when not using --list-formats, --process-folder, or --watch-folder"
        )

    # Check if input contains wildcards
    if "*" in args.input_file or "?" in args.input_file:
        # Multiple files
        if args.output_file:
            print("Warning: output_file argument ignored when using wildcards")

        success_count = converter.convert_multiple_files(
            args.input_file, args.output_dir
        )
        print(f"Successfully converted {success_count} files")
    else:
        # Single file
        if args.output_dir and not args.output_file:
            output_file = os.path.join(
                args.output_dir, Path(args.input_file).stem + ".csv"
            )
        else:
            output_file = args.output_file

        success = converter.convert_file(args.input_file, output_file)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
