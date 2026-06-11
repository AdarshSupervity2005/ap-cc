# src/app/utils/data_parsing.py
import re
from typing import Optional

def parse_days_from_string(text: str) -> Optional[int]:
    """
    Uses a regular expression to find and return the first integer from a string.
    This is useful for extracting '60' from 'Sixty (60) days'.
    """
    if not isinstance(text, str):
        return None
        
    match = re.search(r'\d+', text)
    if match:
        return int(match.group(0))
    return None

def parse_rate(rate_str: any) -> Optional[float]:
    """
    Safely converts a value to a float, handling strings with commas.
    """
    if rate_str is None:
        return None
    if isinstance(rate_str, (int, float)):
        return float(rate_str)
    if isinstance(rate_str, str):
        try:
            # Remove commas and try to convert
            return float(rate_str.replace(',', ''))
        except (ValueError, TypeError):
            return None
    return None 