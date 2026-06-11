# Supervity AI AP Command Center

Welcome to the Supervity AI Accounts Payable Command Center, a full-featured, intelligent platform designed to automate and streamline the entire invoice processing lifecycle. This application transforms traditional AP workflows into a proactive, multi-user command center with role-based access, automated policy enforcement, and AI-powered assistance.

 <!-- It's highly recommended to add a screenshot of the dashboard here -->

## ✨ Core Features

-   **Intelligent Document Processing:** AI-powered data extraction from Invoices, Purchase Orders, and GRNs.
-   **Automated 3-Way Matching:** Robust engine to validate invoices against POs and GRNs, flagging discrepancies automatically.
-   **Role-Based Access Control (RBAC):** Secure multi-user environment with distinct **Admin** and **AP Processor** roles.
-   **Advanced Permission Policies:** Admins can create granular, multi-condition rules to control which invoices each processor can see and act upon.
-   **Service Level Agreements (SLAs):** Define time-based rules for invoice processing and receive automated alerts on potential breaches.
-   **AI-Powered Copilot:** An integrated chat assistant to answer questions, perform actions, and provide insights on demand.
-   **Dynamic Workflow Management:** Put invoices on a temporary "Hold" while waiting for documents, preventing premature rejections.
-   **Comprehensive Dashboards & Analytics:** Get a 360-degree view of your AP health with KPIs, aging reports, exception analysis, and more.
-   **Professional Data Export:** Export filtered data to CSV or XLSX for reporting and analysis.

For a complete list of features, see [FEATURES.md](./FEATURES.md).

## 🚀 Getting Started

Follow these steps to get the application running locally using Docker.

### Prerequisites

-   Docker & Docker Compose
-   A Google Gemini API Key

### Installation & Setup

1.  **Clone the Repository:**
    ```bash
    git clone <your-repository-url>
    cd Supervity_AP_Agent
    ```

2.  **Set Up Environment Variables:**
    Create a `.env` file in the root directory by copying the example:
    ```bash
    cp .env.example .env
    ```
    Open the `.env` file and fill in the required values, most importantly your `GEMINI_API_KEY`. The default `DATABASE_URL` is set to use SQLite and requires no changes for a quick start.

    ```dotenv
    # .env
    DATABASE_URL=sqlite:///./ap_data.db
    GEMINI_API_KEY=your_gemini_api_key_here
    ...
    ```

3.  **Run the Application:**
    Use the provided startup script. This will build the Docker images and start the backend and frontend containers.

    ```bash
    # Make the script executable
    chmod +x start.sh

    # Run the script
    ./start.sh
    ```
    *Note: The `start.sh` script automatically passes the `GEMINI_API_KEY` from your `.env` file to the container.*

4.  **Access the Application:**
    -   **Frontend / Main App:** [http://localhost:3000](http://localhost:3000)
    -   **Backend API Docs (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)

5.  **Initial Login:**
    The system is seeded with a default administrator account:
    -   **Email:** `admin@supervity.app`
    -   **Password:** `SupervityAdmin123!`

    Use these credentials to log in for the first time.

### Populating with Sample Data

Once you are logged in as an admin:
1.  Navigate to the **Data Center**.
2.  Click **"Sync Sample Data"** to ingest the sample invoice PDFs.
3.  Click **"Manual Document Upload"** and upload the `pos.json` and `grns.csv` files from the `sample_data/` directory to provide the matching PO and GRN data.

## 🛠️ Project Structure

The project is a monorepo containing two main parts:

-   `Supervity_AP_Agent/`: The Python FastAPI backend.
    -   `src/app/api/`: API endpoint definitions.
    -   `src/app/modules/`: Core business logic for matching, ingestion, AI, etc.
    -   `src/app/services/`: Reusable service layer logic.
    -   `src/app/db/`: SQLAlchemy models and schemas.
-   `supervity-ap-frontend/`: The Next.js (React) frontend.
    -   `src/app/`: Page routes and layouts (App Router).
    -   `src/components/`: Reusable React components.
    -   `src/lib/`: API client and context providers.

## 🛑 Stopping the Application

To stop all running containers, use the provided script:

```bash
./stop.sh
```
=======
# Supervity AP Command Center: An AI-Powered Accounts Payable Platform

This project is an advanced, AI-powered Accounts Payable (AP) automation platform. It goes beyond simple data extraction by providing a sophisticated **AP Copilot**, built with Google's Gemini, that allows users to analyze data, manage workflows, and take action using natural language.

The system ingests invoices, purchase orders (POs), and goods receipt notes (GRNs), performs automated 3-way matching, and flags exceptions for review in the **Resolution Workbench**. The AP Copilot then acts as an intelligent assistant for the AP team to resolve these issues, optimize payments, and gain strategic insights.

## 🚀 Key Features

*   **Intelligent Document Processing (IDP):** Ingests PDF documents (Invoices, POs, GRNs) and uses Gemini AI to extract structured data with high accuracy.
*   **Automated 3-Way Matching:** A robust matching engine validates invoices against POs and GRNs, checking for mismatches in price, quantity, items, and more.
*   **Comprehensive Exception Handling:** Automatically flags invoices with issues like price/quantity discrepancies, missing documents, duplicates, and policy violations.
*   **Conversational AI Copilot:** A stateful, tool-augmented agent that understands user intent and can resolve issues, take actions, and analyze data.
*   **Adaptive Learning:** The system learns from user actions to create heuristics, which can be promoted into permanent automation rules.
*   **Modern Web Interface:** A responsive Next.js frontend with a dashboard, resolution workbench, and configuration settings.
*   **RESTful API:** A clean, well-documented FastAPI backend for seamless integration.

## 🐳 Running with Docker (Recommended)

This is the easiest way to get the entire application running with a single command.

### 1. Prerequisites
*   Docker and Docker Compose installed.
*   A Google Gemini API Key.

### 2. Setup
   - **Create a `.env` file** in the project root (`Supervity_AP_Agent/`) by copying `.env.example`:
     ```bash
     cp .env.example .env
     ```
   - **Edit the `.env` file** and add your actual Gemini API key:
     ```
     GEMINI_API_KEY="your_actual_api_key_here"
     ```

### 3. Build and Run
   - From the root directory (`Supervity_AP_Agent/`), run:
     ```bash
     docker-compose up --build
     ```
   - This will build both the backend and frontend images and start the services.
   - The frontend will be available at `http://localhost:3000`.
   - The backend API docs will be at `http://localhost:8000/docs`.

### 4. Stopping the Application
   - Press `Ctrl+C` in the terminal where `docker-compose` is running.
   - To remove the containers, run:
     ```bash
     docker-compose down
     ```

## 📋 Local Setup (Without Docker)

### 1. Prerequisites
*   Python 3.10+
*   Node.js and npm (or yarn/pnpm)
*   A Google Gemini API Key

### 2. Backend Setup
   - **Get your API key:** Get your key from [Google AI Studio](https://makersuite.google.com/app/apikey).
   - **Create a `.env` file** in the project root (`Supervity_AP_Agent/`) and add your API key:
     ```
     GEMINI_API_KEY="your_actual_api_key_here"
     ```
   - **Create and activate a virtual environment:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate  # On macOS/Linux
     # venv\Scripts\activate     # On Windows
     ```
   - **Install Python dependencies:**
     ```bash
     pip install -r requirements.txt
     ```

### 3. Frontend Setup
   - **Navigate to the frontend directory:**
     ```bash
     cd supervity-ap-frontend
     ```
   - **Install Node.js dependencies:**
     ```bash
     npm install
     ```
   - **Return to the root directory:**
     ```bash
     cd ..
     ```

### 4. Running the Application

#### Option A: Fresh Start (Recommended)
   - Use the fresh start script to clean the database, initialize config, and run the server:
     ```bash
     # From the root directory (Supervity_AP_Agent/)
     python run_fresh.py
     ```
   - **In a separate terminal**, start the frontend:
     ```bash
     cd supervity-ap-frontend
     npm run dev
     ```

#### Option B: Standard Start
   - **Start the backend:**
     ```bash
     # From the root directory
     python run.py
     ```
   - **In a separate terminal**, start the frontend:
     ```bash
     cd supervity-ap-frontend
     npm run dev
     ```

   - The frontend will be available at `http://localhost:3000`.
   - The backend API docs will be at `http://127.0.0.1:8000/docs`.


## 🧪 Testing the System (Quickstart)

1.  **Start the application** using either Docker or the local setup instructions.
2.  **Generate sample data:**
    ```bash
    # From the root directory, in your activated venv or a new terminal
    python scripts/data_generator.py
    ```
    This will create PDF documents in the `sample_data/arcelormittal_documents/` directory.
3.  **Upload documents:**
    -   Navigate to the **Data Center** page at `http://localhost:3000/data-center`.
    -   Click "Sync Sample Data". This ingests all the PDFs you just generated.
4.  **Review and Resolve:**
    -   Once the job is complete, go to the **Resolution Workbench** at `http://localhost:3000/resolution-workbench`.
    -   Select invoices from the queue to view exceptions, compare line items, and approve/reject them.
5.  **Interact with the Copilot:**
    -   Click the "Ask Copilot" button in the header.
    -   Try prompts like: *"Show me a KPI summary"*, *"What's the problem with invoice INV-AM-98002?"*, *"Draft an email for the quantity mismatch on INV-AM-98003."*

## 🏗️ Project Structure

```
Supervity_AP_Agent/
├── Dockerfile                      # Backend Dockerfile
├── docker-compose.yml              # Docker Compose orchestration file
├── run_fresh.py                    # Recommended startup script
├── run.py                          # Standard startup script
├── requirements.txt
├── README.md
├── ap_data.db                      # SQLite database file
├── sample_data/                    # Sample PDFs and PDF generation templates
├── generated_documents/            # Output for regenerated PDFs
├── scripts/                        # Helper scripts (data generation, db cleanup)
├── src/app/                        # FastAPI backend source code
│   ├── main.py                     # FastAPI app initialization
│   ├── config.py
│   ├── api/                        # API endpoints
│   ├── db/                         # Database models and session
│   ├── modules/                    # Core business logic (Ingestion, Matching, Copilot)
│   └── ...
└── supervity-ap-frontend/          # Next.js frontend application
    ├── Dockerfile                  # Frontend Dockerfile
    ├── public/
    ├── src/
    │   ├── app/                    # Next.js App Router (Pages)
    │   ├── components/             # Reusable React components
    │   └── lib/                    # API client, context, utils
    └── ...
```