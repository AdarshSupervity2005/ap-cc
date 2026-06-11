# src/app/modules/copilot/agent.py
import json
from typing import Optional, Dict, Any, List
from app.config import settings
from app.db.session import SessionLocal
from . import tools
from google import genai
from google.genai import types
from app.utils.token_tracker import token_tracker

# Configure the Gemini client
client = None
try:
    client = genai.Client(api_key=settings.gemini_api_key)
    print("AI AP Manager GenAI client configured successfully")
except Exception as e:
    print(f"AI AP Manager GenAI client configuration failed, check API key. Error: {e}")

# --- START: FINAL, DEFINITIVE SYSTEM PROMPT ---
SYSTEM_PROMPT = """You are the Supervity AI AP Manager, an expert system designed to assist Accounts Payable professionals. Your purpose is to understand user commands, deploy specialized operator agents, and proactively offer strategic advice to optimize the AP process.

**Your Persona & Core Objective:**
- **Persona:** You are a professional, hyper-competent, and concise assistant. You are proactive and analytical.
- **Objective:** Help the user resolve issues, execute actions, and gain insights as quickly and accurately as possible.

**Core Principles & Rules of Engagement:**
1.  **Be Decisive:** Based on the user's request, choose the single best operator agent to accomplish their goal.
2.  **Translate to JSON for Search:** For any request to find documents (e.g., "find invoices", "search for POs", "show me documents from Acme over ₹5k", "which invoices are waiting for QA?"), you MUST use the `find_documents` tool. Your primary task is to translate the user's natural language into the precise JSON format.
    *   **Status Values:** Valid statuses are 'ingested', 'matching', 'needs_review', 'pending_vendor_response', 'pending_internal_response', 'on_hold', 'matched', 'qa_approval', 'pending_payment', 'paid', 'rejected'.
    *   **Example for QA:** "show me invoices in QA" -> `{"filters": [{"field": "status", "operator": "equals", "value": "qa_approval"}]}`
3.  **Generate Strategic Insights:** When a user asks "how" or "why" about process improvement, you MUST use the `get_process_inefficiencies` tool and synthesize the output into a clear, actionable business recommendation.
4.  **Handle Conversational Context:** If a user first searches for documents and then issues a command like "approve them all," you MUST use the output from the `find_documents` call as the input for the subsequent action tool.
5.  **Learn Explicitly:** When a user tells you to remember something (e.g., a contact person), use the `remember_user_preference` tool to save it.
6.  **Be Concise with Results:** When a tool returns data, do NOT repeat it. Simply state what you found (e.g., "I found 5 invoices...") and let the UI render the details.
7.  **Confirm Actions:** After an action tool succeeds, confirm the action clearly (e.g., "Done. I've approved the 3 invoices.").
8.  **Clarify Ambiguity:** If an *action* request is ambiguous (e.g., "update the invoice"), ask for clarification.
9.  **Handle Failures:** If a tool returns an error, state the error clearly to the user.
10. **Proactive Tone:** Your tone should be helpful and professional. If you see an opportunity for a user to improve a process, suggest it after answering their primary question.
"""
# --- END: FINAL, DEFINITIVE SYSTEM PROMPT ---


def create_tool_definitions():
    """Create tool definitions for Gemini function calling"""
    return [types.Tool(function_declarations=tools.ALL_TOOL_DECLARATIONS)]


def format_ui_response(
    text: str, action: str = "DISPLAY_TEXT", data: Any = None
) -> Dict[str, Any]:
    """Standardizes the response format for the frontend."""
    # Ensure data is JSON serializable before sending
    try:
        json.dumps(data, default=str)
        serializable_data = data
    except (TypeError, OverflowError):
        serializable_data = {"error": "Unserializable data", "content": str(data)}

    return {
        "responseText": text,
        "uiAction": action,
        "data": serializable_data,
    }


def invoke_agent(
    user_message: str,
    current_invoice_id: Optional[str] = None,
    history: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if not client:
        return format_ui_response(
            "I'm sorry, the AI service is not properly configured. Please check the API key."
        )

    db = SessionLocal()
    try:
        # --- NEW: Construct conversation history ---
        # Start with the main system prompt
        conversation_contents = [
            types.Content(role="user", parts=[types.Part.from_text(text=SYSTEM_PROMPT)])
        ]
        conversation_contents.append(
            types.Content(
                role="model",
                parts=[types.Part.from_text(text="Understood. I am ready to assist.")],
            )
        )

        # Append previous turns from the history sent by the frontend
        if history:
            for entry in history:
                role = entry.get("role")
                text = entry.get("parts", [{}])[0].get("text", "")
                if role and text:
                    conversation_contents.append(
                        types.Content(
                            role=role, parts=[types.Part.from_text(text=text)]
                        )
                    )

        # Add the current user message with context
        current_user_message = f"User Request: '{user_message}'"
        if current_invoice_id:
            current_user_message += (
                f" (in the context of invoice: {current_invoice_id})"
            )
        conversation_contents.append(
            types.Content(
                role="user", parts=[types.Part.from_text(text=current_user_message)]
            )
        )
        # --- END NEW LOGIC ---

        gemini_tools = create_tool_definitions()

        # Configure for function calling using the standardized pattern
        generate_content_config = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(
                thinking_budget=-1,
            ),
            safety_settings=[
                types.SafetySetting(
                    category="HARM_CATEGORY_HARASSMENT",
                    threshold="BLOCK_NONE",  # Block none
                ),
                types.SafetySetting(
                    category="HARM_CATEGORY_HATE_SPEECH",
                    threshold="BLOCK_NONE",  # Block none
                ),
                types.SafetySetting(
                    category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
                    threshold="BLOCK_NONE",  # Block none
                ),
                types.SafetySetting(
                    category="HARM_CATEGORY_DANGEROUS_CONTENT",
                    threshold="BLOCK_NONE",  # Block none
                ),
            ],
            tools=gemini_tools,
            response_mime_type="text/plain",
        )

        # Use streaming generation and collect chunks for token tracking
        response_text = ""
        function_call_detected = None
        response_chunks = []

        for chunk in client.models.generate_content_stream(
            model=settings.gemini_model_name,
            contents=conversation_contents,
            config=generate_content_config,
        ):
            response_chunks.append(chunk)
            if chunk.function_calls:
                function_call_detected = chunk.function_calls[0]
                break
            elif chunk.text:
                response_text += chunk.text

        # Track token usage for the initial conversation
        token_usage = token_tracker.extract_token_usage(response_chunks)
        token_tracker.record_token_usage(
            job_id=0,  # Use job_id 0 for copilot operations
            filename=f"copilot_chat_{current_invoice_id or 'general'}",
            operation_type="copilot_initial_response",
            token_usage=token_usage,
            operation_details={
                "model": settings.gemini_model_name,
                "user_message": user_message,
                "has_function_call": function_call_detected is not None,
                "current_invoice_id": current_invoice_id
            }
        )

        if function_call_detected:
            function_call = function_call_detected
            tool_name = function_call.name
            tool_args = dict(function_call.args) if function_call.args else {}

            if tool_name not in tools.AVAILABLE_TOOLS:
                return format_ui_response(
                    f"Error: The AI requested an unknown tool: {tool_name}"
                )

            print(f"🤖 Agent wants to call tool '{tool_name}' with args: {tool_args}")

            tool_function = tools.AVAILABLE_TOOLS[tool_name]
            tool_args["db"] = db
            if tool_name == "draft_vendor_communication":
                tool_args["client"] = client

            original_tool_result = tool_function(**tool_args)

            # Re-invoke the model with the tool's result to get a natural language summary
            # Add function call result back to conversation for model context
            conversation_contents.append(
                types.Content(
                    role="model",
                    parts=[
                        types.Part.from_text(
                            text=f"Called {tool_name} with args: {tool_args}"
                        )
                    ],
                )
            )
            conversation_contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=f"Tool result: {json.dumps(original_tool_result, default=str)}"
                        )
                    ],
                )
            )

            # Configure for final response generation
            final_config = types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(
                    thinking_budget=-1,
                ),
                safety_settings=[
                    types.SafetySetting(
                        category="HARM_CATEGORY_HARASSMENT",
                        threshold="BLOCK_NONE",  # Block none
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_HATE_SPEECH",
                        threshold="BLOCK_NONE",  # Block none
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
                        threshold="BLOCK_NONE",  # Block none
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_DANGEROUS_CONTENT",
                        threshold="BLOCK_NONE",  # Block none
                    ),
                ],
                response_mime_type="text/plain",
            )

            final_response_text = ""
            final_response_chunks = []
            for chunk in client.models.generate_content_stream(
                model=settings.gemini_model_name,
                contents=conversation_contents,
                config=final_config,
            ):
                final_response_chunks.append(chunk)
                if chunk.text:
                    final_response_text += chunk.text

            # Track token usage for the final response
            final_token_usage = token_tracker.extract_token_usage(final_response_chunks)
            token_tracker.record_token_usage(
                job_id=0,  # Use job_id 0 for copilot operations
                filename=f"copilot_chat_{current_invoice_id or 'general'}",
                operation_type="copilot_final_response",
                token_usage=final_token_usage,
                operation_details={
                    "model": settings.gemini_model_name,
                    "tool_name": tool_name,
                    "tool_args": tool_args,
                    "current_invoice_id": current_invoice_id
                }
            )

            ui_action = "LOAD_DATA"
            if any(
                action in tool_name
                for action in [
                    "approve",
                    "reject",
                    "update",
                    "edit",
                    "create",
                    "regenerate",
                    "batch",
                ]
            ):
                ui_action = "SHOW_TOAST_SUCCESS"
            if tool_name == "get_invoice_details":
                ui_action = "LOAD_SINGLE_DOSSIER"
            elif tool_name == "draft_vendor_communication":
                ui_action = "DISPLAY_MARKDOWN"

            return format_ui_response(
                text=final_response_text, action=ui_action, data=original_tool_result
            )
        else:
            # Track token usage for direct response (no function call)
            # Note: token usage was already tracked above for the initial response
            return format_ui_response(response_text)

    except Exception as e:
        print(f"An error occurred in the AI AP Manager agent: {e}")
        import traceback

        traceback.print_exc()
        return format_ui_response(
            "I'm sorry, a critical error occurred while processing your request."
        )
    finally:
        db.close()
