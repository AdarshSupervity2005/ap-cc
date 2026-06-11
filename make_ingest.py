# make_ingest.py

import sys
import subprocess


def generate_digest_cli(source, output_file="digest.txt", exclude_exts=None):
    cmd = ["gitingest", source, "-o", output_file]

    # Comprehensive exclusions for common non-essential files and directories
    exclusions = [
        # Project-specific directories
        "ai_ap_manager",
        "ai_ap_manager/*",
        "invoices",
        "processed_documents",
        "sample_data",
        "sample_data/*",
        "sample_data/**",
        "sample_data/invoices",
        "sample_data/invoices/*",
        "sample_data/invoices/**",
        "sample_data/demo_inoices",
        "sample_data/demo_inoices/*",
        "sample_data/demo_inoices/**",
        "sample_data/GRNs",
        "sample_data/GRNs/*",
        "sample_data/GRNs/**",
        "sample_data/POs",
        "sample_data/POs/*",
        "sample_data/POs/**",
        "sample_data/pdf_templates.py",
        "README.md",
        # Generated documents and output files
        "generated_documents",
        "generated_documents/*",
        "generated_documents/**",
        "*.pdf",
        "REGEN_*.pdf",
        # Database export files
        "database_export",
        "database_export/*",
        "database_export/**",
        "database_export/csv",
        "database_export/csv/*",
        "database_export/json",
        "database_export/json/*",
        "ap_database_master.csv",
        "ap_database_master.json",
        "database_summary.txt",
        "export_summary.json",
        # Token usage and monitoring files
        "token_usage",
        "token_usage/*",
        "token_usage/**",
        "job_*.json",
        "jobs_summary.json",
        # Script conversion and processing files
        "scripts/converted",
        "scripts/converted/*",
        "scripts/converted/**",
        "scripts/to_convert",
        "scripts/to_convert/*",
        "scripts/to_convert/**",
        "scripts/to_convert/processed",
        "scripts/to_convert/processed/*",
        "scripts/to_convert/processed/**",
        # Utility and setup scripts (non-core business logic)
        "scripts/data_generator.py",
        "scripts/file_converter.py",
        "scripts/verify_test_data.py",
        "export_database.py",
        "make_ingest.py",
        "run_fresh.py",
        "run.py",
        "start_gunicorn.sh",
        # Database files
        "*.sqlite3",
        "*.sqlite",
        "*.db",
        "ap_data.db",
        "chroma.sqlite3",
        # Python-related
        "__pycache__",
        "__pycache__/*",
        "*/__pycache__",
        "*/__pycache__/*",
        "**/__pycache__/**",
        "*.pyc",
        "*.pyo",
        "*.egg-info",
        ".pytest_cache",
        "venv",
        "venv/*",
        ".venv",
        "env",
        ".env",
        # Poetry and dependency management
        "poetry.lock",
        "*/poetry.lock",
        "ai_ap_manager/*/poetry.lock",
        # Database and vector store files (ai_ap_manager specific)
        "chroma_db",
        "chroma_db/*",
        "*/chroma_db",
        "*/chroma_db/*",
        "**/chroma_db/**",
        "ai_ap_manager/*/chroma_db",
        "ai_ap_manager/*/chroma_db/*",
        # Binary data files (vector store related)
        "*.bin",
        "data_level0.bin",
        "ai_ap_manager/",
        "ai_ap_manager/*",
        "header.bin",
        "length.bin",
        "link_lists.bin",
        # Version control
        ".git",
        ".gitignore",
        # System files
        ".DS_Store",
        "Thumbs.db",
        "desktop.ini",
        # Build and distribution
        "build",
        "dist",
        "*.egg",
        # Logs and temporary files
        "*.log",
        "*.tmp",
        "*.temp",
        "logs",
        # Documentation and media files
        "*.doc",
        "*.docx",
        "*.xls",
        "*.xlsx",
        "*.ppt",
        "*.pptx",
        "*.png",
        "*.jpg",
        "*.jpeg",
        "*.gif",
        "DOCKER_GUIDE.md",
        "FEATURES.md",
        "*.svg",
        "*.ico",
        "favicon.png",
        "favicon.ico",
        # IDE and editor files
        ".vscode",
        ".idea",
        "*.swp",
        "*.swo",
        # Node.js and React/Next.js related - more comprehensive exclusions
        "node_modules",
        "node_modules/*",
        "*/node_modules",
        "*/node_modules/*",
        "**/node_modules/**",
        "supervity-ap-frontend/node_modules",
        "supervity-ap-frontend/node_modules/*",
        "supervity-ap-frontend/package-lock.json",
        "supervity-ap-frontend/yarn.lock",
        "supervity-ap-frontend/pnpm-lock.yaml",
        "supervity-ap-frontend/.next",
        "supervity-ap-frontend/.next/*",
        "supervity-ap-frontend/.next/**",
        "supervity-ap-frontend/public",
        "supervity-ap-frontend/public/*",
        "supervity-ap-frontend/public/**",
        "supervity-ap-frontend/.nuxt",
        "supervity-ap-frontend/.nuxt/*",
        "supervity-ap-frontend/out",
        "supervity-ap-frontend/out/*",
        "supervity-ap-frontend/build",
        "supervity-ap-frontend/dist",
        "supervity-ap-frontend/.cache",
        "supervity-ap-frontend/.parcel-cache",
        "supervity-ap-frontend/.vercel",
        "supervity-ap-frontend/.netlify",
        "supervity-ap-frontend/coverage",
        "supervity-ap-frontend/.nyc_output",
        "supervity-ap-frontend/.storybook-build",
        "supervity-ap-frontend/storybook-static",
        "supervity-ap-frontend/.turbo",
        "supervity-ap-frontend/.swc",
        "supervity-ap-frontend/.tsbuildinfo",
        "supervity-ap-frontend/*.tsbuildinfo",
        "supervity-ap-frontend/copy-pdf-worker.js",
        "supervity-ap-frontend/next-env.d.ts",
        "npm-debug.log",
        "yarn-error.log",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        ".next",
        ".next/*",
        ".next/**",
        ".nuxt",
        ".nuxt/*",
        "out",
        "out/*",
        "build",
        "dist",
        ".cache",
        ".parcel-cache",
        ".vercel",
        ".netlify",
        "coverage",
        ".nyc_output",
        ".storybook-build",
        "storybook-static",
        ".turbo",
        ".swc",
        ".tsbuildinfo",
        "*.tsbuildinfo",
        # Frontend build artifacts and static files
        "build-manifest.json",
        "app-build-manifest.json",
        "fallback-build-manifest.json",
        "next-minimal-server.js.nft.json",
        "next-server.js.nft.json",
        "export-marker.json",
        "images-manifest.json",
        "prerender-manifest.json",
        "routes-manifest.json",
        "required-server-files.json",
        "app-path-routes-manifest.json",
        "react-loadable-manifest.json",
        "BUILD_ID",
        "trace",
        "transform.js",
        "transform.js.map",
        "pdf.worker.mjs",
        "pdf.worker.min.mjs",
        "logo.svg",
        "logo-dark.svg",
        # Archives
        "*.zip",
        "*.tar",
        "*.tar.gz",
        "*.rar",
        "*.7z",
        # CSV and data files (non-core)
        "*.csv",
        "grns.csv",
        "pos.json",
        "GRN_Header.csv",
        "GRN_LineItem.csv",
        "PO_Header.csv",
        "PO_LineItem.csv",
        "QC_RangIndia.csv",
        "QC_mahawat.pdf",
        "contract_*.pdf",
        "invoice_*.pdf",
        "Sindri*.pdf",
    ]

    if exclude_exts:
        # Format extensions as "*.ext" and add to exclusions
        exclusions.extend(f"*{ext}" for ext in exclude_exts)

    if exclusions:
        patterns = ",".join(exclusions)
        cmd += ["-e", patterns]

    print("Running:", " ".join(cmd))

    try:
        subprocess.run(cmd, check=True)
        print(f"✅ Digest written to {output_file}")
    except subprocess.CalledProcessError as e:
        print("❌ Error during gitingest execution:", e)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Usage: python make_ingest.py <path_or_url> [output_file] [excluded_exts...]"
        )
        sys.exit(1)

    source = sys.argv[1]

    # Determine if second argument is an output file or an extension
    output_file = "digest.txt"
    exclude_exts = []

    if len(sys.argv) >= 3 and sys.argv[2].startswith(".") is False:
        output_file = sys.argv[2]
        exclude_exts = sys.argv[3:]
    else:
        exclude_exts = sys.argv[2:]

    generate_digest_cli(source, output_file, exclude_exts)