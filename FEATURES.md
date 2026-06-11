# Supervity AI AP Command Center: Feature Deep Dive

This document provides a detailed overview of the powerful features integrated into the Supervity AI Accounts Payable Command Center.

## 👤 User & Access Management (RBAC)

The platform is built from the ground up for teams, with a robust Role-Based Access Control system.

-   **Admin Role:** Has full system access. Admins can manage users, configure system-wide policies (SLAs, Automation Rules), view all financial data, and ingest new documents.
-   **AP Processor Role:** Has a restricted view tailored for day-to-day processing.
-   **Secure User Onboarding:** New users can sign up, but their accounts must be explicitly approved by an Admin before they can log in.
-   **Granular Permission Policies:** Go beyond simple vendor assignments. Admins can create multiple, complex policies for each AP Processor using an intuitive rule builder. For example:
    -   *Policy 1:* Allow User A to see invoices from "Acme Inc" **AND** where the total is less than ₹5,000.
    -   *Policy 2:* Allow User A to see invoices from "Global Supplies" **OR** invoices that are due in the next 7 days.
-   **Contextual Cues:** Processors can see exactly *which* policy granted them access to a specific invoice, ensuring full transparency.

## 🤖 AI & Automation Engine

Automation is at the heart of the Command Center, designed to minimize manual work and maximize efficiency.

-   **AI-Powered Data Extraction:** State-of-the-art AI (powered by Google Gemini) reads PDF documents (Invoices, POs, GRNs) and extracts structured data with high accuracy.
-   **Automated 3-Way & 2-Way Matching:** The system automatically performs a line-by-line comparison between Invoices, Purchase Orders, and Goods Receipt Notes, validating quantities, prices, and items.
-   **Configurable Automation Rules:** Admins can define explicit `IF-THEN` rules to automate decisions. For example:
    -   **IF** `Invoice Total` is `< ₹250`, **THEN** `auto-approve`.
    -   **IF** `Vendor Name` is `High-Risk Vendor`, **THEN** `flag for audit`.
-   **AI Insights & Learning:** The system observes manual resolutions and identifies recurring patterns. It suggests new automation rules based on user behavior (e.g., "You often approve price mismatches up to 5% for Vendor X. Would you like to automate this?").

## ⏱️ Workflow & Productivity Tools

The application is designed to streamline the entire AP workflow from ingestion to payment.

-   **Resolution Workbench:** A dedicated interface for resolving flagged invoices. It provides a side-by-side view of the invoice document and all related data, highlighting specific discrepancies.
-   **"On Hold" Functionality:** Temporarily pause the workflow for an invoice (e.g., when waiting for a GRN to arrive). The system will automatically re-queue it for matching after the specified hold period (e.g., 7, 14, or 30 days).
-   **Service Level Agreements (SLAs):** Admins can define processing time targets (e.g., "invoices in review must be actioned within 48 hours").
-   **Proactive Email & In-App Alerts:** The system monitors for SLA breaches and automatically notifies managers via email and in-app alerts, ensuring nothing falls through the cracks.
-   **Full Audit Trail:** Every action, whether performed by a user or the system, is logged against the invoice. This provides a complete, transparent history for compliance and review.

## 📊 Dashboard & Analytics

The dashboard provides a real-time, 360-degree view of the entire AP operation.

-   **Key Performance Indicators (KPIs):** Track critical metrics like Touchless Rate, Average Handling Time, and Discounts Captured.
-   **Personalized Views:** Admins can toggle between a "Team Dashboard" (viewing aggregate data) and a personalized dashboard for any individual AP Processor.
-   **Live Exception Analysis:** An interactive chart shows the root causes of all exceptions, allowing managers to identify problematic vendors or processes.
-   **Invoice Aging Report:** A visual breakdown of all open invoices by their age, helping to prioritize work and identify bottlenecks.
-   **Vendor Performance Leaderboard:** Automatically ranks vendors by their exception rate, highlighting both top performers and those causing the most issues.

## 🧰 Data & Integration

-   **Flexible Data Ingestion:** Upload documents manually via drag-and-drop or use the "Data Center" to simulate a sync from an external source like an email inbox or FTP server.
-   **Professional Data Export:** Filter and search for any set of invoices and export all related data (Invoices, POs, GRNs) to a multi-sheet **XLSX** file or a zipped archive of **CSV** files for external reporting and analysis.
-   **RESTful API:** A well-documented backend API (available at `/docs`) allows for potential future integrations with other enterprise systems.