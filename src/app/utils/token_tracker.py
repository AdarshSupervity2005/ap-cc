# src/app/utils/token_tracker.py
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

class TokenUsageTracker:
    """
    Tracks token usage from Gemini API responses and stores them per job and per file.
    """
    
    def __init__(self, token_usage_dir: str = "token_usage"):
        self.token_usage_dir = Path(token_usage_dir)
        self.token_usage_dir.mkdir(exist_ok=True)
    
    def extract_token_usage(self, response_chunks: list) -> Dict[str, int]:
        """
        Extract token usage from Gemini API response chunks.
        
        Args:
            response_chunks: List of response chunks from Gemini API
            
        Returns:
            Dictionary containing token usage information
        """
        token_usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0
        }
        
        # Look for usage metadata in the response chunks
        for chunk in response_chunks:
            if hasattr(chunk, 'usage_metadata') and chunk.usage_metadata:
                usage_metadata = chunk.usage_metadata
                token_usage["input_tokens"] = getattr(usage_metadata, 'prompt_token_count', 0)
                token_usage["output_tokens"] = getattr(usage_metadata, 'candidates_token_count', 0) 
                token_usage["total_tokens"] = getattr(usage_metadata, 'total_token_count', 0)
                break
        
        return token_usage
    
    def extract_token_usage_from_response(self, response) -> Dict[str, int]:
        """
        Extract token usage from a single Gemini API response object.
        
        Args:
            response: Single response object from Gemini API
            
        Returns:
            Dictionary containing token usage information
        """
        token_usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0
        }
        
        # Check if response has usage metadata
        if hasattr(response, 'usage_metadata') and response.usage_metadata:
            usage_metadata = response.usage_metadata
            token_usage["input_tokens"] = getattr(usage_metadata, 'prompt_token_count', 0)
            token_usage["output_tokens"] = getattr(usage_metadata, 'candidates_token_count', 0)
            token_usage["total_tokens"] = getattr(usage_metadata, 'total_token_count', 0)
        
        return token_usage
    
    def record_token_usage(self, 
                          job_id: int, 
                          filename: str, 
                          operation_type: str, 
                          token_usage: Dict[str, int],
                          operation_details: Optional[Dict[str, Any]] = None):
        """
        Record token usage for a specific file operation in a job.
        
        Args:
            job_id: The job ID
            filename: The filename being processed
            operation_type: Type of operation (e.g., 'classification', 'extraction', 'copilot_chat')
            token_usage: Token usage dictionary
            operation_details: Additional details about the operation
        """
        timestamp = datetime.utcnow().isoformat()
        
        # Create record for this operation
        record = {
            "job_id": job_id,
            "filename": filename,
            "operation_type": operation_type,
            "timestamp": timestamp,
            "token_usage": token_usage,
            "operation_details": operation_details or {}
        }
        
        # Save to individual job file
        self._save_to_job_file(job_id, record)
        
        # Update job summary
        self._update_job_summary(job_id, record)
    
    def _save_to_job_file(self, job_id: int, record: Dict[str, Any]):
        """Save token usage record to individual job file."""
        job_file = self.token_usage_dir / f"job_{job_id}.json"
        
        # Load existing data or create new
        if job_file.exists():
            with open(job_file, 'r') as f:
                job_data = json.load(f)
        else:
            job_data = {
                "job_id": job_id,
                "created_at": datetime.utcnow().isoformat(),
                "operations": [],
                "summary": {
                    "total_input_tokens": 0,
                    "total_output_tokens": 0,
                    "total_tokens": 0,
                    "operations_count": 0,
                    "files_processed": set()
                }
            }
        
        # Add new record
        job_data["operations"].append(record)
        
        # Update summary
        summary = job_data["summary"]
        summary["total_input_tokens"] += record["token_usage"]["input_tokens"]
        summary["total_output_tokens"] += record["token_usage"]["output_tokens"]
        summary["total_tokens"] += record["token_usage"]["total_tokens"]
        summary["operations_count"] += 1
        
        # Convert set to list for JSON serialization
        if isinstance(summary["files_processed"], set):
            summary["files_processed"] = list(summary["files_processed"])
        
        if record["filename"] not in summary["files_processed"]:
            summary["files_processed"].append(record["filename"])
        
        job_data["updated_at"] = datetime.utcnow().isoformat()
        
        # Save updated data
        with open(job_file, 'w') as f:
            json.dump(job_data, f, indent=2)
    
    def _update_job_summary(self, job_id: int, record: Dict[str, Any]):
        """Update the overall job summary file."""
        summary_file = self.token_usage_dir / "jobs_summary.json"
        
        # Load existing summary or create new
        if summary_file.exists():
            with open(summary_file, 'r') as f:
                summary_data = json.load(f)
        else:
            summary_data = {
                "total_jobs": 0,
                "total_tokens_used": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "jobs": {}
            }
        
        # Update job-specific summary
        job_key = str(job_id)
        if job_key not in summary_data["jobs"]:
            summary_data["jobs"][job_key] = {
                "job_id": job_id,
                "first_operation": record["timestamp"],
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_tokens": 0,
                "operations_count": 0
            }
            summary_data["total_jobs"] += 1
        
        job_summary = summary_data["jobs"][job_key]
        job_summary["total_input_tokens"] += record["token_usage"]["input_tokens"]
        job_summary["total_output_tokens"] += record["token_usage"]["output_tokens"]
        job_summary["total_tokens"] += record["token_usage"]["total_tokens"]
        job_summary["operations_count"] += 1
        job_summary["last_operation"] = record["timestamp"]
        
        # Update overall summary
        summary_data["total_input_tokens"] += record["token_usage"]["input_tokens"]
        summary_data["total_output_tokens"] += record["token_usage"]["output_tokens"]
        summary_data["total_tokens_used"] += record["token_usage"]["total_tokens"]
        summary_data["updated_at"] = datetime.utcnow().isoformat()
        
        # Save updated summary
        with open(summary_file, 'w') as f:
            json.dump(summary_data, f, indent=2)
    
    def get_job_token_usage(self, job_id: int) -> Optional[Dict[str, Any]]:
        """Get token usage data for a specific job."""
        job_file = self.token_usage_dir / f"job_{job_id}.json"
        
        if not job_file.exists():
            return None
        
        with open(job_file, 'r') as f:
            return json.load(f)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get overall token usage summary."""
        summary_file = self.token_usage_dir / "jobs_summary.json"
        
        if not summary_file.exists():
            return {
                "total_jobs": 0,
                "total_tokens_used": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "jobs": {}
            }
        
        with open(summary_file, 'r') as f:
            return json.load(f)


# Global instance for the application
token_tracker = TokenUsageTracker() 