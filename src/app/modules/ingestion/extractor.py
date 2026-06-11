# src/app/modules/ingestion/extractor.py
import json
import re  # <--- ADD THIS IMPORT
from typing import Optional, Dict, Tuple

from google import genai
from google.genai import types

from app.config import settings
from app.utils.token_tracker import token_tracker

# Configure the Gemini client
client = None
try:
    # Use the unified key from settings
    client = genai.Client(api_key=settings.gemini_api_key)
    print("Ingestion GenAI client configured successfully")
except Exception as e:
    print(f"Ingestion GenAI client configuration failed, check API key. Error: {e}")

# --- CLASSIFIER PROMPT WITH JSON FORMATTING ---
PROMPT_CLASSIFIER = """Analyze the document to determine its primary type.

**CRITICAL JSON FORMATTING REQUIREMENTS:**
- Your response MUST be ONLY a valid JSON object.
- ALL property names and string values MUST be wrapped in double quotes.
- NO trailing commas.
- NO additional text, explanations, or markdown.

**Required Format:**
{"document_type": "VALUE"}

**Decision Logic (PRIORITY ORDER - Check in this sequence):**

1.  **Invoice**: HIGHEST PRIORITY if the document's main purpose is to request payment. Look for "Invoice", "Tax Invoice", "Bill To", "Amount Due", "Payment Terms", and banking details. Even if it contains technical data, if it's for billing, it's an Invoice.

2.  **Contract**: Multi-page legal agreements. Look for "Agreement", "Contract", "Annexure", legal clauses, and signatures. Do NOT classify as Invoice even if it contains a price schedule.

3.  **QualityControlReport**: VERY RESTRICTIVE. Must be explicitly labeled "Quality Control Report", "Analysis Report", or "Test Results". It should contain ONLY scientific/technical data (e.g., GCV, Ash %, Moisture %) and NO billing information (no amounts due, no invoice numbers).

4.  **PurchaseOrder**: Documents to formalize an order. Look for "Purchase Order", "PO Number", "Order Date".

5.  **GoodsReceiptNote**: Documents confirming receipt of goods. Look for "Goods Receipt Note", "GRN", "Material Document".

6.  **Other**: If none of the above strongly match.

**Valid Values:** "Invoice", "PurchaseOrder", "GoodsReceiptNote", "Contract", "QualityControlReport", "Other"

**Example Response:**
{"document_type": "Invoice"}
"""


def classify_pdf(pdf_content: bytes, job_id: int = None, filename: str = "unknown") -> Optional[str]:
    """
    Sends PDF content to Gemini with a lightweight prompt to classify its type.
    Returns the document type as a string or None if it fails.
    """
    if not client:
        print("Extractor: GenAI client not available. Cannot classify PDF.")
        return None

    try:
        contents = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(text=PROMPT_CLASSIFIER),
                    types.Part.from_bytes(
                        data=pdf_content, mime_type="application/pdf"
                    ),
                ],
            )
        ]

        generate_content_config = types.GenerateContentConfig(
            # Use a smaller candidate count for faster response
            candidate_count=1,
            response_mime_type="application/json",
            # Stricter temperature for classification
            temperature=0.1,
        )

        response = client.models.generate_content(
            model=settings.gemini_model_name,
            contents=contents,
            config=generate_content_config,
        )

        # Extract token usage if job_id is provided
        if job_id is not None:
            token_usage = token_tracker.extract_token_usage_from_response(response)
            token_tracker.record_token_usage(
                job_id=job_id,
                filename=filename,
                operation_type="classification",
                token_usage=token_usage,
                operation_details={
                    "model": settings.gemini_model_name,
                    "temperature": 0.1,
                    "response_mime_type": "application/json"
                }
            )

        response_text = response.text.strip()
        if not response_text:
            print("Error: PDF classification returned empty response.")
            return None

        data = json.loads(response_text)
        doc_type = data.get("document_type")
        print(f"  -> PDF classified as: {doc_type}")
        return doc_type

    except Exception as e:
        print(f"Error during PDF classification: {e}")
        return None


# --- ENHANCED JSON Cleaning Function ---
def _clean_json_string(s: str) -> str:
    """
    Enhanced JSON cleaning function that properly handles special characters,
    apostrophes, and common JSON syntax errors.
    """
    # Remove leading/trailing whitespace
    s = s.strip()
    
    # Remove markdown code block markers
    s = re.sub(r'^```json\s*', '', s, flags=re.IGNORECASE)
    s = re.sub(r'\s*```$', '', s)
    
    # Replace control characters that break JSON
    s = s.replace('\x00', '')
    s = s.replace('\r', ' ')
    s = s.replace('\n', ' ')
    s = s.replace('\t', ' ')
    
    # Remove extra spaces
    s = re.sub(r'\s+', ' ', s)
    
    # Fix common JSON syntax errors
    # 1. Remove trailing commas before closing braces/brackets
    s = re.sub(r',\s*}', '}', s)
    s = re.sub(r',\s*]', ']', s)
    
    # 2. Handle apostrophes and quotes inside string values
    # This is the most complex part - we need to properly escape quotes within JSON strings
    s = _fix_quotes_in_json_strings(s)
    
    # 3. Ensure proper quote consistency (double quotes only)
    # Only replace single quotes that are NOT apostrophes inside words
    s = _standardize_json_quotes(s)
    
    # 4. Fix missing quotes around property names
    s = re.sub(r'(\w+)\s*:', r'"\1":', s)
    
    # 5. Remove any remaining invalid characters
    s = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', s)
    
    return s


def _fix_quotes_in_json_strings(s: str) -> str:
    """
    Fix quotes and apostrophes inside JSON string values.
    This handles cases like: "name": "John's Company" or "text": "He said "hello""
    Enhanced to handle complex cases like: "text": "Primary "mode": Rail"
    """
    # More comprehensive pattern to match JSON string values
    # This matches: "key": "value with possible quotes/apostrophes"
    # Enhanced to handle longer keys and more complex structures
    pattern = r'("[\w_]+"\s*:\s*")(.*?)("(?=\s*[,}\]]))'
    
    def fix_string_value(match):
        key_part = match.group(1)  # "key": "
        value_part = match.group(2)  # the actual string value
        end_part = match.group(3)   # closing "
        
        # Enhanced quote escaping for complex cases
        # First, temporarily replace already escaped quotes
        temp_marker = "___ESCAPED_QUOTE___"
        value_part = value_part.replace('\\"', temp_marker)
        
        # Handle specific problematic patterns like "mode": within strings
        # This pattern matches key-value like structures within string values
        value_part = re.sub(r'(["\'])\s*([a-zA-Z_]\w*)\s*(["\'])\s*:\s*([^"\']+)', 
                          r'\1\2\3: \4', value_part)
        
        # Now escape any remaining unescaped quotes
        value_part = value_part.replace('"', '\\"')
        
        # Restore the originally escaped quotes
        value_part = value_part.replace(temp_marker, '\\"')
        
        # Handle apostrophes - they don't need escaping in JSON strings
        # (apostrophes are fine inside JSON strings)
        
        return key_part + value_part + end_part
    
    # Apply the fix multiple times to handle nested cases
    prev_s = ""
    iterations = 0
    while prev_s != s and iterations < 3:  # Limit iterations to prevent infinite loops
        prev_s = s
        s = re.sub(pattern, fix_string_value, s)
        iterations += 1
    
    return s


def _standardize_json_quotes(s: str) -> str:
    """
    Standardize quotes to double quotes, but preserve apostrophes inside string values.
    """
    # First, protect string values from quote conversion
    # We'll temporarily replace string contents to preserve apostrophes
    string_contents = []
    placeholder_pattern = "___STRING_CONTENT_{}____"
    
    # Find all string values and replace them with placeholders
    def store_string_content(match):
        content = match.group(1)
        index = len(string_contents)
        string_contents.append(content)
        return '"' + placeholder_pattern.format(index) + '"'
    
    # Pattern to match complete string values (content between quotes)
    s = re.sub(r'"([^"]*)"', store_string_content, s)
    
    # Now we can safely replace single quotes with double quotes for JSON structure
    s = s.replace("'", '"')
    
    # Restore the original string contents
    for i, content in enumerate(string_contents):
        s = s.replace(placeholder_pattern.format(i), content)
    
    return s


def _extract_key_value_pairs(json_str: str) -> Optional[Dict]:
    """
    Last resort: extract key-value pairs using regex when JSON parsing fails.
    Enhanced to handle more edge cases and data types.
    """
    try:
        result = {}
        
        # Multiple patterns to try, in order of preference
        patterns = [
            # Pattern 1: Standard JSON-like key-value pairs with quotes
            r'["\']([a-zA-Z_][a-zA-Z0-9_]*)["\']?\s*:\s*["\']([^"\']*)["\']',
            # Pattern 2: Key-value pairs without quotes around values
            r'["\']([a-zA-Z_][a-zA-Z0-9_]*)["\']?\s*:\s*([^,}\]]+?)(?=\s*[,}])',
            # Pattern 3: Keys without quotes
            r'([a-zA-Z_][a-zA-Z0-9_]*)\s*:\s*["\']([^"\']*)["\']',
            # Pattern 4: Most relaxed pattern
            r'([a-zA-Z_][a-zA-Z0-9_]*)\s*:\s*([^,}\]]+?)(?=\s*[,}])'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, json_str, re.IGNORECASE)
            if matches:
                for key, value in matches:
                    # Clean the key
                    key = key.strip().strip('"\'')
                    
                    # Clean the value
                    value = value.strip().strip('"\'')
                    
                    # Skip empty values
                    if not value or value.lower() in ['null', 'none', '']:
                        result[key] = None
                        continue
                    
                    # Try to convert to appropriate type
                    if value.lower() == 'true':
                        result[key] = True
                    elif value.lower() == 'false':
                        result[key] = False
                    elif value.lower() in ['null', 'none']:
                        result[key] = None
                    elif value.isdigit():
                        result[key] = int(value)
                    elif re.match(r'^\d+\.\d+$', value):
                        result[key] = float(value)
                    else:
                        # Handle string values - unescape common escape sequences
                        value = value.replace('\\"', '"')
                        value = value.replace('\\n', '\n')
                        value = value.replace('\\t', '\t')
                        result[key] = value
                
                # If we found some results, return them
                if result:
                    print(f"  -> Extracted {len(result)} key-value pairs using fallback method")
                    return result
        
        # If no pattern worked, try to extract at least the document type
        doc_type_match = re.search(r'document_type["\']?\s*:\s*["\']?([^"\'}\],]+)', json_str, re.IGNORECASE)
        if doc_type_match:
            doc_type = doc_type_match.group(1).strip().strip('"\'')
            result['document_type'] = doc_type
            print(f"  -> At least extracted document_type: {doc_type}")
            return result
        
        return None
    
    except Exception as e:
        print(f"  -> Key-value extraction failed: {e}")
        return None


# --- ENHANCED JSON Parser with Multiple Fallback Strategies and Retry Logic ---
def _parse_json_from_response(response_text: str) -> Optional[Dict]:
    """
    Enhanced JSON parser with multiple fallback strategies and retry logic for common parsing errors.
    """
    # Strategy 1: Try to find JSON object with regex
    json_pattern = re.compile(r'\{.*\}', re.DOTALL)
    match = json_pattern.search(response_text)
    
    if match:
        json_str = match.group(0)
        
        # Define multiple cleaning strategies to try in sequence
        cleaning_strategies = [
            ("basic_clean", _clean_json_string),
            ("aggressive_clean", _aggressive_json_cleanup),
            ("ultra_aggressive_clean", _ultra_aggressive_json_cleanup),
        ]
        
        # Try each cleaning strategy with retry logic
        for strategy_name, cleaning_func in cleaning_strategies:
            print(f"  -> Trying {strategy_name} strategy...")
            
            try:
                cleaned_json_str = cleaning_func(json_str)
                return json.loads(cleaned_json_str)
            except json.JSONDecodeError as e:
                print(f"  -> {strategy_name} failed - JSON Decode Error: {e}")
                print(f"  -> Error position: line {e.lineno}, column {e.colno}")
                print(f"  -> Problematic text: {cleaned_json_str[max(0, e.pos-50):e.pos+50]}")
                
                # Try specific error fixes for this strategy
                fixed_json = _fix_specific_json_errors(cleaned_json_str, e)
                if fixed_json:
                    try:
                        result = json.loads(fixed_json)
                        print(f"  -> {strategy_name} succeeded with specific fix!")
                        return result
                    except json.JSONDecodeError:
                        print(f"  -> {strategy_name} specific fix failed")
                
                # Try positional fix for this strategy
                positional_fix = _try_positional_fix(cleaned_json_str, e)
                if positional_fix:
                    try:
                        result = json.loads(positional_fix)
                        print(f"  -> {strategy_name} succeeded with positional fix!")
                        return result
                    except json.JSONDecodeError:
                        print(f"  -> {strategy_name} positional fix failed")
                
                # Continue to next strategy
                continue
        
        # If all cleaning strategies failed, try parsing the original string
        print(f"  -> All cleaning strategies failed, trying original string...")
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            print(f"  -> Original string parsing failed")
            
            # Debug logging for persistent failures
            try:
                import os
                from datetime import datetime
                os.makedirs("logs", exist_ok=True)
                with open("logs/bad_json_responses.log", "a", encoding='utf-8') as f:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    f.write(f"\n\n--- Malformed JSON at {timestamp} ---\n")
                    f.write(f"Original: {json_str[:500]}\n")
                    f.write(f"All strategies failed\n")
                    f.write(f"Last error: {e}\n")
            except:
                pass  # Don't let logging errors break the main flow
            
            # Last resort - try to build a valid JSON from key-value pairs
            print(f"  -> Trying key-value extraction as last resort...")
            return _extract_key_value_pairs(json_str)
    
    # Strategy: If no JSON object found, try parsing the entire response
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        print("  -> Could not find any JSON-like object in the response.")
        return None


def _fix_specific_json_errors(json_str: str, error: json.JSONDecodeError) -> Optional[str]:
    """
    Apply specific fixes based on common JSON parsing errors.
    """
    try:
        # Check if it's a comma delimiter error
        if "Expecting ',' delimiter" in str(error):
            # This often happens with unescaped quotes in string values
            error_pos = error.pos
            
            # Method 1: Try to escape the problematic quote at the error position
            if error_pos < len(json_str) and json_str[error_pos] == '"':
                # Find the start of the current string value
                start_pos = error_pos
                while start_pos > 0 and json_str[start_pos-1] != '"':
                    start_pos -= 1
                
                # Find the end of the current string value
                end_pos = error_pos + 1
                while end_pos < len(json_str) and json_str[end_pos] != '"':
                    end_pos += 1
                
                if start_pos > 0 and end_pos < len(json_str):
                    # Extract the string value content
                    string_content = json_str[start_pos:end_pos]
                    
                    # Escape all quotes within the string content
                    escaped_content = string_content.replace('"', '\\"')
                    
                    # Replace the original string content with escaped version
                    fixed_json = json_str[:start_pos] + escaped_content + json_str[end_pos:]
                    return fixed_json
            
            # Method 2: Look for patterns like "key": "value with "unescaped" quotes"
            context_start = max(0, error_pos - 200)
            context_end = min(len(json_str), error_pos + 200)
            context = json_str[context_start:context_end]
            
            # Find JSON key-value pairs with embedded quotes
            pattern = r'("[\w_]+"\s*:\s*")(.*?)("(?=\s*[,}\]]))'
            matches = list(re.finditer(pattern, context))
            
            for match in matches:
                match_start = context_start + match.start()
                match_end = context_start + match.end()
                
                # Check if this match contains the error position
                if match_start <= error_pos <= match_end:
                    key_part = match.group(1)
                    value_part = match.group(2)
                    end_part = match.group(3)
                    
                    # Escape quotes in the value part
                    escaped_value = value_part.replace('"', '\\"')
                    fixed_match = key_part + escaped_value + end_part
                    
                    fixed_json = json_str[:match_start] + fixed_match + json_str[match_end:]
                    return fixed_json
            
            # Method 3: More aggressive approach - find and escape quotes in large string values
            # Look for patterns like: "key": "very long string with embedded "quotes""
            pattern = r'("[\w_]+"\s*:\s*")(.*?)("(?=\s*[,}\]]))'
            
            def escape_quotes_in_value(match):
                key_part = match.group(1)
                value_part = match.group(2)
                end_part = match.group(3)
                
                # Only escape if this match spans the error position
                match_start = match.start()
                match_end = match.end()
                if match_start <= error_pos - context_start <= match_end:
                    escaped_value = value_part.replace('"', '\\"')
                    return key_part + escaped_value + end_part
                return match.group(0)
            
            fixed_json = re.sub(pattern, escape_quotes_in_value, json_str)
            if fixed_json != json_str:
                return fixed_json
        
        # Check for other specific error patterns
        if "Expecting property name" in str(error):
            # Try to fix missing quotes around property names
            return re.sub(r'(\w+)\s*:', r'"\1":', json_str)
            
        if "Expecting value" in str(error):
            # Try to fix missing quotes around values
            return re.sub(r':\s*([^",}\]]+?)', r': "\1"', json_str)
            
    except Exception as e:
        print(f"  -> Error in specific fix: {e}")
        
    return None


def _aggressive_json_cleanup(json_str: str) -> str:
    """
    Apply aggressive cleanup for badly malformed JSON.
    """
    # Remove all non-printable characters
    json_str = ''.join(char for char in json_str if char.isprintable() or char in [' ', '\t', '\n', '\r'])
    
    # Fix common structural issues
    json_str = re.sub(r'\s+', ' ', json_str)  # Collapse whitespace
    json_str = re.sub(r',\s*([}\]])', r'\1', json_str)  # Remove trailing commas
    json_str = re.sub(r'([{\[,])\s*,', r'\1', json_str)  # Remove leading commas
    
    # Advanced fix: Handle embedded key-value patterns within string values
    # Pattern like: "text": "some text with "embedded": value here"
    # This needs to escape the embedded quotes
    def fix_embedded_patterns(match):
        key_part = match.group(1)  # "key": "
        value_part = match.group(2)  # the content
        end_part = match.group(3)   # closing "
        
        # Escape quotes in the value part, but preserve structure
        # Look for patterns like "word": and escape the quotes
        escaped_value = re.sub(r'"([^"]*)":', r'\\"\\1\\":', value_part)
        # Also escape standalone quotes
        escaped_value = re.sub(r'(?<!\\)"(?![:\s]*[,}])', r'\\"', escaped_value)
        
        return key_part + escaped_value + end_part
    
    # Apply the embedded pattern fix
    json_str = re.sub(r'("[\w_]+"\s*:\s*")(.*?)("(?=\s*[,}\]]))', fix_embedded_patterns, json_str)
    
    # Try to fix quote issues more aggressively
    # Replace any sequence of quotes with single quotes, then fix them
    json_str = re.sub(r'"{2,}', '"', json_str)
    json_str = re.sub(r"'{2,}", "'", json_str)
    
    # Ensure all property names are quoted
    json_str = re.sub(r'([{\[,]\s*)([a-zA-Z_]\w*)\s*:', r'\1"\2":', json_str)
    
    # Try to fix mixed quotes
    json_str = json_str.replace("'", '"')
    
    # Final pass: ensure no unescaped quotes remain in string values
    # This is a more aggressive approach for persistent issues
    def final_quote_fix(match):
        full_match = match.group(0)
        # If this is a simple key-value pair, escape internal quotes
        if full_match.count('"') > 4:  # More than just key and value quotes
            # Split on the first colon to separate key and value
            if ':' in full_match:
                key_part, value_part = full_match.split(':', 1)
                key_part = key_part.strip()
                value_part = value_part.strip()
                
                # Ensure value is properly quoted and escaped
                if value_part.startswith('"') and value_part.endswith('"'):
                    inner_value = value_part[1:-1]
                    # Escape any unescaped quotes in the inner value
                    escaped_inner = inner_value.replace('"', '\\"')
                    return key_part + ': "' + escaped_inner + '"'
        return full_match
    
    json_str = re.sub(r'"[\w_]+"\s*:\s*"[^"]*"', final_quote_fix, json_str)
    
    return json_str


def _ultra_aggressive_json_cleanup(json_str: str) -> str:
    """
    Ultra-aggressive JSON cleanup for the most problematic cases.
    This handles complex embedded quote patterns like "unit": "PMT (Basic "Price": 672.60 PMT"
    """
    # Remove all non-printable characters
    json_str = ''.join(char for char in json_str if char.isprintable() or char in [' ', '\t', '\n', '\r'])
    
    # Collapse all whitespace
    json_str = re.sub(r'\s+', ' ', json_str)
    
    # Fix structural issues
    json_str = re.sub(r',\s*([}\]])', r'\1', json_str)  # Remove trailing commas
    json_str = re.sub(r'([{\[,])\s*,', r'\1', json_str)  # Remove leading commas
    
    # Ultra-aggressive quote fixing for complex patterns
    # Pattern 1: Handle "key": "value with embedded "quotes" and more text"
    def fix_complex_quotes(match):
        full_match = match.group(0)
        key_part = match.group(1)  # "key": "
        value_part = match.group(2)  # the problematic content
        
        # Count quotes to determine if we have embedded quotes
        quote_count = value_part.count('"')
        if quote_count > 0:
            # Strategy 1: Try to find and escape embedded quotes
            # Look for patterns like: Basic "Price": 672.60 PMT
            value_part = re.sub(r'([A-Za-z]+)\s*"([^"]*)":\s*([0-9.]+)', r'\1 \\"\2\\": \3', value_part)
            
            # Strategy 2: Look for patterns like: "Point": colliery
            value_part = re.sub(r'"([^"]*)":\s*([^",}]*)', r'\\"\1\\": \2', value_part)
            
            # Strategy 3: Escape any remaining standalone quotes
            # But preserve quotes that are clearly part of the structure
            value_part = re.sub(r'(?<!\\)"(?![:\s]*[,}])', r'\\"', value_part)
            
            return key_part + value_part + '"'
        
        return full_match
    
    # Apply ultra-aggressive quote fixing
    json_str = re.sub(r'("[\w_]+"\s*:\s*")(.*?)("(?=\s*[,}\]]))', fix_complex_quotes, json_str)
    
    # Additional cleanup for edge cases
    # Fix double-escaped quotes that might have been created
    json_str = re.sub(r'\\\\(["\\])', r'\\\1', json_str)
    
    # Fix any remaining quote sequences
    json_str = re.sub(r'"{2,}', '"', json_str)
    json_str = re.sub(r"'{2,}", "'", json_str)
    
    # Ensure property names are quoted
    json_str = re.sub(r'([{\[,]\s*)([a-zA-Z_]\w*)\s*:', r'\1"\2":', json_str)
    
    # Final quote normalization
    json_str = json_str.replace("'", '"')
    
    # Try to fix any remaining structural issues
    # Remove any isolated quotes that might break parsing
    json_str = re.sub(r'"\s*"', '""', json_str)
    
    return json_str


def _try_positional_fix(json_str: str, error: json.JSONDecodeError) -> Optional[str]:
    """
    Try to fix JSON errors by examining the specific error position and applying targeted fixes.
    """
    try:
        error_pos = error.pos
        if error_pos >= len(json_str):
            return None
        
        error_char = json_str[error_pos]
        
        # Method 1: Quote-related fixes
        if error_char == '"' or (error_pos > 0 and json_str[error_pos-1] == '"'):
            # Try escaping the problematic quote
            fixed_json = json_str[:error_pos] + '\\' + json_str[error_pos:]
            return fixed_json
        
        # Method 2: Comma-related fixes
        if error_char == ',' and error_pos < len(json_str) - 1:
            next_significant = json_str[error_pos+1:].strip()
            if next_significant.startswith('}') or next_significant.startswith(']'):
                # Remove trailing comma
                fixed_json = json_str[:error_pos] + json_str[error_pos+1:]
                return fixed_json
        
        # Method 3: Context-aware fixing
        # Look at the surrounding context to understand the error
        context_start = max(0, error_pos - 100)
        context_end = min(len(json_str), error_pos + 100)
        context = json_str[context_start:context_end]
        
        # Check if we're inside a string value that has unescaped quotes
        # Find the nearest string boundaries
        before_context = json_str[:error_pos]
        after_context = json_str[error_pos:]
        
        # Count quotes before the error position
        quote_count_before = before_context.count('"') - before_context.count('\\"')
        
        # If we have an odd number of quotes, we're inside a string
        if quote_count_before % 2 == 1:
            # We're inside a string, so we need to escape the quote
            if error_char == '"':
                fixed_json = json_str[:error_pos] + '\\"' + json_str[error_pos+1:]
                return fixed_json
        
        # Method 4: Try to fix the specific patterns we've seen
        # Pattern: "unit": "PMT (Basic "Price": 672.60 PMT"
        pattern_match = re.search(r'("[\w_]+"\s*:\s*"[^"]*)"([^"]*)"([^"]*)', context)
        if pattern_match:
            # This looks like an embedded quote pattern
            start_pos = context_start + pattern_match.start()
            end_pos = context_start + pattern_match.end()
            
            if start_pos <= error_pos <= end_pos:
                # Fix by escaping the embedded quotes
                fixed_part = pattern_match.group(0)
                fixed_part = re.sub(r'([^\\])"([^"]*)"', r'\1\\"\2\\"', fixed_part)
                fixed_json = json_str[:start_pos] + fixed_part + json_str[end_pos:]
                return fixed_json
        
        return None
        
    except Exception as e:
        print(f"  -> Error in positional fix: {e}")
        return None


# The EXTRACTION_PROMPT is now removed from this file.
# It will be dynamically generated by the ingestion service.


def extract_data_from_pdf(pdf_content: bytes, extraction_prompt: str, job_id: int = None, filename: str = "unknown") -> Optional[Dict]:
    """
    Sends PDF content to Gemini and gets structured JSON data back with retry logic.
    The prompt is now passed in as an argument.
    """
    if not client:
        print("Extractor: GenAI client not available. Cannot process PDF.")
        return None

    # Define retry strategies
    retry_strategies = [
        {
            "name": "standard_extraction",
            "temperature": 0.1,
            "candidate_count": 1,
            "response_mime_type": "application/json",
        },
        {
            "name": "text_mode_extraction",
            "temperature": 0.0,
            "candidate_count": 1,
            "response_mime_type": "text/plain",
        },
        {
            "name": "higher_temp_extraction",
            "temperature": 0.3,
            "candidate_count": 1,
            "response_mime_type": "application/json",
        },
    ]

    for attempt, strategy in enumerate(retry_strategies, 1):
        try:
            print(f"  -> Extraction attempt {attempt}: {strategy['name']}")
            
            # Create content for the request
            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=extraction_prompt if strategy["response_mime_type"] == "application/json" 
                            else extraction_prompt + "\n\nIMPORTANT: Return ONLY valid JSON, no other text."
                        ),
                        types.Part.from_bytes(
                            data=pdf_content, mime_type="application/pdf"
                        ),
                    ],
                )
            ]

            try:
                # Configure for extraction with current strategy
                generate_content_config = types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(thinking_budget=-1),
                    safety_settings=[
                        types.SafetySetting(
                            category="HARM_CATEGORY_HARASSMENT", threshold="BLOCK_NONE"
                        ),
                        types.SafetySetting(
                            category="HARM_CATEGORY_HATE_SPEECH", threshold="BLOCK_NONE"
                        ),
                        types.SafetySetting(
                            category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
                            threshold="BLOCK_NONE",
                        ),
                        types.SafetySetting(
                            category="HARM_CATEGORY_DANGEROUS_CONTENT",
                            threshold="BLOCK_NONE",
                        ),
                    ],
                    response_mime_type=strategy["response_mime_type"],
                    temperature=strategy["temperature"],
                    candidate_count=strategy["candidate_count"],
                )

                # Generate content with streaming and collect chunks for token tracking
                response_text = ""
                response_chunks = []
                for chunk in client.models.generate_content_stream(
                    model=settings.gemini_model_name,
                    contents=contents,
                    config=generate_content_config,
                ):
                    response_chunks.append(chunk)
                    if chunk.text:
                        response_text += chunk.text

                # Extract and record token usage if job_id is provided
                if job_id is not None:
                    token_usage = token_tracker.extract_token_usage(response_chunks)
                    token_tracker.record_token_usage(
                        job_id=job_id,
                        filename=filename,
                        operation_type="extraction",
                        token_usage=token_usage,
                        operation_details={
                            "model": settings.gemini_model_name,
                            "strategy": strategy["name"],
                            "attempt": attempt,
                            "temperature": strategy["temperature"],
                            "response_mime_type": strategy["response_mime_type"]
                        }
                    )

            except Exception as e:
                print(f"  -> Error in GEMINI Operation for {strategy['name']}: {e}")
                continue

            if not response_text.strip():
                print(f"  -> {strategy['name']} returned empty response")
                continue

            # Try to parse the response
            data = _parse_json_from_response(response_text)
            if data is not None:
                doc_type = data.get("document_type", "Unknown")
                doc_id = (
                    data.get("invoice_id") or data.get("grn_number") or data.get("po_number") or data.get("contract_id") or data.get("report_id")
                )
                print(f"  -> {strategy['name']} succeeded! Extracted data for {doc_type}: {doc_id}")
                return data
            else:
                print(f"  -> {strategy['name']} failed to parse JSON")
                
                # Log the failure for debugging
                try:
                    import os
                    from datetime import datetime
                    os.makedirs("logs", exist_ok=True)
                    with open("logs/extraction_failures.log", "a", encoding='utf-8') as f:
                        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        f.write(f"\n\n--- Extraction Failure at {timestamp} ---\n")
                        f.write(f"Strategy: {strategy['name']}\n")
                        f.write(f"Response: {response_text[:1000]}\n")
                except:
                    pass

        except json.JSONDecodeError as e:
            print(f"  -> {strategy['name']} JSON parsing failed: {e}")
            continue
        except Exception as e:
            print(f"  -> {strategy['name']} failed with error: {e}")
            continue

    # If all strategies failed, try one last desperate attempt
    print("  -> All extraction strategies failed, trying desperate fallback...")
    try:
        # Try to extract at least the document type and basic info
        simplified_prompt = """
        Extract basic information from this document and return as JSON:
        {"document_type": "type_here", "id": "id_here", "error": "parsing_failed"}
        """
        
        contents = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(text=simplified_prompt),
                    types.Part.from_bytes(data=pdf_content, mime_type="application/pdf"),
                ],
            )
        ]

        generate_content_config = types.GenerateContentConfig(
            temperature=0.0,
            candidate_count=1,
            response_mime_type="text/plain",
        )

        response_text = ""
        for chunk in client.models.generate_content_stream(
            model=settings.gemini_model_name,
            contents=contents,
            config=generate_content_config,
        ):
            if chunk.text:
                response_text += chunk.text

        if response_text.strip():
            data = _parse_json_from_response(response_text)
            if data:
                print("  -> Desperate fallback succeeded with basic info")
                return data

    except Exception as e:
        print(f"  -> Desperate fallback also failed: {e}")

    print("  -> All extraction attempts failed")
    return None
