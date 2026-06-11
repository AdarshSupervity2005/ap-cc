# Supervity AP Agent: Ingestion & Matching Architecture

## 1. Introduction

This document provides a detailed technical overview of two core processes in the Supervity AP Agent: **Document Ingestion** and **3-Way Matching**. Understanding this architecture is crucial for maintaining and extending the system's data processing capabilities. Our philosophy is to combine flexible AI-driven data extraction with a deterministic, rule-based matching engine to achieve both high accuracy and auditable results.

---

## 2. Document Ingestion: From Raw File to Structured Data

The ingestion pipeline is responsible for taking raw files (PDFs, JSON, CSV) and converting them into structured, validated data within our database. The process is designed to be highly parallelized for performance and dynamically configurable for flexibility.

### 2.1. Process Flow

The ingestion process is triggered in two ways:
1.  **Manual Upload:** A user uploads files via the "Data Center" UI.
2.  **Sample Data Sync:** A user clicks "Sync Sample Data" to process all PDFs in the pre-configured directory.

Regardless of the trigger, the following steps occur:

1.  **Job Creation:** An API call is made to the backend, which creates a `Job` record in the database. This job acts as a tracker for the entire batch of files.
2.  **Parallel AI Extraction (for PDFs):**
    *   The backend spawns multiple worker threads (up to 9 by default) to process all PDF files concurrently.
    *   Each thread sends the raw PDF content to the **Google Gemini Pro** model.
    *   Crucially, it also sends a **dynamically generated prompt**. This prompt instructs the AI on exactly what fields to look for and the precise JSON format to return. This is the heart of our "configurable extraction."
3.  **Sequential Database Write:**
    *   Once all AI extractions are complete, the system processes the results sequentially to ensure database integrity.
    *   **Structured Files First:** `pos.json` and `grns.csv` are parsed and saved to the database. This ensures Purchase Order and Goods Receipt Note data is available *before* their corresponding invoices are matched.
    *   **Extracted PDF Data:** The JSON data returned by the AI for each PDF is then processed. The system identifies the document type (`Invoice`, `PurchaseOrder`, `GoodsReceiptNote`) and saves it to the appropriate table.
4.  **Automated Vendor Creation:** If an invoice is ingested for a vendor that does not yet exist in the `vendor_settings` table, a new entry is automatically created with default tolerance policies. This ensures the system can handle new vendors without manual configuration.
5.  **Trigger Matching Engine:** After all documents in the job are successfully saved to the database, the system identifies all newly created or affected invoices and triggers the **3-Way Matching Engine** for each one.

### 2.2. The Dynamic Extraction Prompt: Our "Input Contract" with the AI

We do not use a hardcoded prompt. Instead, we build it in real-time to ensure the AI's output perfectly matches our system's current needs. This is our **"Input Contract"**.

**How it Works:**

1.  The system queries the `extraction_field_configurations` table in the database. This table contains a list of all fields an admin has enabled for extraction for each document type.
2.  It constructs a detailed prompt that includes:
    *   **Core Role:** "You are an elite Accounts Payable data extraction engine."
    *   **Critical Rules:** Strict instructions on identifying the document type, following the schema, using correct data types (especially `YYYY-MM-DD` for dates), and always returning arrays for fields like `related_po_numbers`.
    *   **Few-Shot Examples:** Concrete examples of the exact JSON output expected for an Invoice, PO, and GRN. This dramatically improves the AI's consistency.
    *   **Dynamic Schema:** The prompt explicitly lists the fields to extract *based on the configurations fetched from the database*. If an admin disables a field in the UI, it is omitted from the prompt, and the AI will not attempt to extract it.

This dynamic approach means that the AI's output is always aligned with the application's database schema and current configuration, making the system highly adaptable.

### 2.3. Code Reference: Where to Find the Logic

| Feature | Primary File(s) | Description |
| :--- | :--- | :--- |
| **API Trigger** | `src/app/api/endpoints/documents.py` | Contains the `/upload` and `/sync-sample-data` endpoints that kick off the process. |
| **Orchestration**| `src/app/core/background_tasks.py` | The `process_uploaded_documents` function orchestrates the entire flow: creating the job, running parallel extraction, and managing sequential DB writes. |
| **Dynamic Prompt**| `src/app/modules/ingestion/service.py` | The `build_extraction_prompt` function queries the DB and constructs the detailed instructions for the AI. |
| **AI Extraction**| `src/app/modules/ingestion/extractor.py`| The `extract_data_from_pdf` function handles the direct communication with the Google Gemini API. |
| **DB Saving** | `src/app/modules/ingestion/service.py` | Contains `_save_invoice_from_dict`, `_save_po_from_dict`, etc., which handle data validation, vendor auto-creation, and saving to the database. |
| **DB Models** | `src/app/db/models.py` | Defines the `Job`, `Invoice`, `PurchaseOrder`, and `ExtractionFieldConfiguration` tables. |
| **Frontend UI** | `src/app/data-center/page.tsx` | The React component for the Data Center page where users upload files. |

---

## 3. 3-Way Matching: Verifying and Validating Invoices

The matching engine is a deterministic, rule-based process that acts as the **"Output Verification"** stage. It does not use AI. Its purpose is to take the structured data from the ingestion phase and rigorously check it against business rules to determine if an invoice can be paid automatically.

### 3.1. Process Flow

The matching engine is triggered for a single invoice in two scenarios:
1.  Immediately after the invoice is ingested.
2.  When an invoice is taken off "Hold" or manually re-queued for matching.

When triggered, the engine performs the following checks in a specific order. The entire process is recorded in the `match_trace` field of the invoice for complete auditability.

1.  **Document Discovery:**
    *   It reads the `related_po_numbers` from the invoice.
    *   It finds all corresponding `PurchaseOrder` records in the database.
    *   It then finds all `GoodsReceiptNote` records linked to those POs.
    *   **Result:** If a PO or a required GRN is missing, it fails the match immediately with a `Missing Document` error.

2.  **Configuration Loading:** It fetches the `vendor_settings` for the invoice's vendor to get the specific price and quantity tolerances to be used in later checks.

3.  **Policy Checks:**
    *   **Duplicate Check:** It searches for any other invoice with the same `invoice_id` and `vendor_name` that has already been approved or paid.
    *   **Timing Check (Future):** This is a placeholder for checks like "Is the invoice dated before the PO?".

4.  **Line-Item Level Matching (The "3-Way" Part):**
    *   The engine iterates through each line item on the **Invoice**.
    *   For each invoice line, it uses a fuzzy-string matching algorithm (`thefuzz`) to find the most likely corresponding line item on the aggregated POs.
    *   **Quantity Match:** It compares the `normalized_qty` (e.g., converting '1 ton' and '1000 kg' to the same value) of the invoice line against the total `normalized_qty` received across all related GRNs for that item. It fails if the difference exceeds the tolerance.
    *   **Price Match:** It compares the `normalized_unit_price` of the invoice line against the `normalized_unit_price` on the PO line. It fails if the difference exceeds the vendor's price tolerance percentage.

5.  **Finalization:**
    *   If any step above results in a `FAIL`, the invoice's final status is set to `needs_review`, and the `review_category` is set based on the first failure (e.g., `data_mismatch`, `missing_document`).
    *   If all checks `PASS`, the invoice's status is set to `matched`, making it ready for payment processing.
    *   The complete, step-by-step `match_trace` is saved to the invoice record in the database.

### 3.2. The Match Trace: Our "Output Contract"

The `match_trace` is our **"Output Contract"**. It is a JSON array that provides an immutable, detailed log of every decision the automated engine made.

**Example `match_trace` entry:**

```json
{
  "step": "Item 'Cutting Disc' - Price Match",
  "status": "FAIL",
          "message": "Normalized invoice price (~₹11.00) is outside tolerance of PO price (~₹10.00).",
  "details": {
    "inv_price": 11.00,
    "po_price": 10.00,
    "tolerance_percent": 5.0,
    "item_description": "Cutting Disc"
  }
}
```

This level of detail is crucial for:
*   **Auditing:** Anyone can see exactly why a decision was made.
*   **Resolution:** AP processors in the "Resolution Workbench" can immediately identify the specific price or quantity discrepancy without having to manually compare documents.
*   **AI Learning:** The learning engine analyzes these traces to identify patterns in how humans resolve failures, which leads to future automation suggestions.

### 3.3. Code Reference: Where to Find the Logic

| Feature | Primary File(s) | Description |
| :--- | :--- | :--- |
| **Engine Core** | `src/app/modules/matching/engine.py` | The `run_match_for_invoice` function contains the entire step-by-step logic for the matching process. |
| **Data Preparation**|`src/app/modules/matching/comparison.py`| The `prepare_comparison_data` function gathers all invoice, PO, and GRN data for the frontend workbench view. |
| **Unit Conversion**| `src/app/utils/unit_converter.py` | Contains the `normalize_item` function, which is critical for accurate quantity and price comparisons. |
| **DB Models** | `src/app/db/models.py` | The `Invoice` model stores the final `status`, `review_category`, and `match_trace`. |
| **Frontend UI** | `src/app/resolution-workbench/page.tsx` | The main page for reviewing failed matches. |
| **Trace Display** | `src/components/workbench/MatchVisualizerTab.tsx` | The component that renders the `match_trace` in a user-friendly format. |
| **Comparison Table**| `src/components/workbench/LineItemComparisonTable.tsx` | The table that shows a side-by-side comparison of invoice, PO, and GRN line items. |