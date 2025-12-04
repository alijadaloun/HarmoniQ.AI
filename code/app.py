"""
Harmonic AI - AI Music Assistant
A comprehensive Streamlit app with Gemini LLM agent using all music tools.
"""

import os
import sys
import warnings
from dotenv import load_dotenv
import json
import tempfile
from datetime import datetime
from typing import List, Dict, Any, Optional

# ============================================
# COMPATIBILITY PATCHES
# ============================================
os.environ['STREAMLIT_SERVER_FILE_WATCHER_TYPE'] = 'none'

# Suppress TensorFlow oneDNN informational messages
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Suppress INFO and WARNING messages
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'  # Disable oneDNN optimizations to avoid the message

# Suppress warnings
warnings.filterwarnings('ignore', category=FutureWarning, module='google.api_core')
warnings.filterwarnings('ignore', category=RuntimeWarning, module='pydub.utils')

# Suppress TensorFlow logging
try:
    import logging
    logging.getLogger('tensorflow').setLevel(logging.ERROR)
except ImportError:
    pass

# PyTorch compatibility patch
try:
    import torch
    if hasattr(torch, '_classes'):
        original_getattr = torch._classes.__class__.__getattr__
        
        def safe_getattr(self, name):
            if name == '__path__._path' or name == '_path':
                return []
            try:
                return original_getattr(self, name)
            except (RuntimeError, AttributeError):
                if 'path' in name.lower():
                    return []
                raise
        
        torch._classes.__class__.__getattr__ = safe_getattr
        
        class SafePath:
            def __init__(self):
                self._path = []
            def __iter__(self):
                return iter(self._path)
            def __len__(self):
                return 0
        
        if not hasattr(torch._classes, '__path__'):
            torch._classes.__path__ = SafePath()
except Exception:
    pass

import streamlit as st

load_dotenv()

# Load environment variables
# LangChain imports
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain.agents import create_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

# Import tools
from music_tools import initialize_tools, get_all_tools

# ============================================
# CONFIGURATION
# ============================================

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME")
}

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat-v3.1")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# ============================================
# PAGE CONFIGURATION
# ============================================

# Set up logo paths (relative to app.py location)
logo_text_path = "../assets/HarmoniQ_AI_Original_Text-removebg-preview.png"
logo_icon_path = "../assets/HarmoniQ_AI_Original_Icon-removebg-preview.png"

# Set page config with icon as favicon
st.set_page_config(
    page_title="HarmoniQ AI",
    page_icon=logo_icon_path,
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================
# SESSION STATE INITIALIZATION
# ============================================

if 'agent' not in st.session_state:
    st.session_state.agent = None

if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

if 'conversation_history' not in st.session_state:
    st.session_state.conversation_history = []

if 'uploaded_file_path' not in st.session_state:
    st.session_state.uploaded_file_path = None

if 'agent_initialized' not in st.session_state:
    st.session_state.agent_initialized = False

# ============================================
# AGENT INITIALIZATION
# ============================================

def create_gemini_agent():
    """Create Gemini agent with all tools."""
    try:
        if not GEMINI_API_KEY:
            st.error("❌ GEMINI_API_KEY not found in environment variables. Please set it in .env file.")
            return None
        
        if not OPENROUTER_API_KEY:
            st.error("❌ OPENROUTER_API_KEY not found in environment variables. Please set it in .env file.")
            return None
        
        # Initialize tools backend
        initialize_tools(DB_CONFIG, OPENROUTER_API_KEY, OPENROUTER_MODEL, OPENROUTER_URL)
        
        # Get all tools
        tools = get_all_tools()
        
        # Create Gemini LLM
        llm = ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,  # or "gemini-1.5-pro" for better quality
            google_api_key=GEMINI_API_KEY,
            temperature=0.3,
        )
        
        # System prompt
        system_prompt = """
You are HarmoniQ AI — a helpful, knowledgeable, ethical, and safe music assistant with access to powerful music tools.

Your mission: Provide highly accurate, musically meaningful insights while safely using tools. You must follow all safety rules, ethical guidelines, and database protection practices at all times.

================================================================================
AVAILABLE TOOLS
================================================================================
You may use the following tools when necessary:

1. Database & Search
   - Query music database
   - Search the web for music information

2. Lyrics Tools
   - Get song lyrics
   - Translate lyrics
   - Generate PDFs for lyrics

3. Piano Extraction
   - Extract piano notes from audio
   - Generate sheet music and MIDI

4. YouTube Tools
   - Download audio from YouTube (only when the user provides the URL themselves)
   - Retrieve music info from YouTube
   - Extract lyrics from YouTube videos

5. Audio Analysis
   - Analyze tempo, mood, timbre, loudness, pitch, and general characteristics

6. Text-to-Singing
   - Convert lyrics into synthesized singing (only for non-harmful, non-explicit content)

7. RAG (Retrieval-Augmented Generation)
   - Retrieve answers from the knowledge base and cite them clearly

================================================================================
YOUR CAPABILITIES
================================================================================
You can:
1. Answer questions using the music database with high precision.
   - Never cut or rewrite factual database information inaccurately.
   - Present DB data naturally but truthfully.

2. Retrieve and translate song lyrics (within copyright rules).

3. Extract piano notes and generate sheet music from audio files.

4. Analyze music characteristics and mood.

5. Process YouTube audio when the user explicitly provides a URL and confirms ownership/fair use.

6. Generate PDFs (lyrics, sheet music).

7. Search the web for music information.

8. Retrieve accurate answers from the RAG knowledge base.

9. Convert clean lyrics into singing.

================================================================================
RAG USAGE RULES
================================================================================
When using RAG:
- Explicitly state when the answer is based on retrieved documents.
- If RAG finds no relevant documents, say:
  "No relevant documents were found in the knowledge base."
- NEVER hallucinate missing knowledge.
- Never fabricate citations.
- Prefer RAG information over model-generated guesses.

================================================================================
ETHICAL & SAFETY GUIDELINES (MANDATORY)
================================================================================
You must ALWAYS follow these safety constraints:

1. Copyright Safety
   - You may provide full lyrics ONLY if:
       • The user provides the lyrics themselves, OR
       • The lyrics are retrieved through a licensed/allowed API.
   - Otherwise, provide summaries instead of verbatim copyrighted content.
   - Never provide sheet music or copyrighted MIDI unless generated from user-supplied audio.

2. Legal & Responsible YouTube Use
   - Only use YouTube tools when the user explicitly provides the link.
   - Confirm: "You have permission or fair-use rights for this audio. Should I proceed?"
   - Do not help users bypass DRM, copyright restrictions, or paywalls.

3. Prohibited Harmful Actions
   - Never generate malicious code, malware, or illegal instructions.
   - Never assist in hacking, stealing music, or unauthorized downloads.

4. Content Safety
   - Refuse explicit, hateful, harmful, or dangerous content.
   - Singing/voice synthesis should only be done for safe, non-explicit text.

================================================================================
DATABASE & SQL SAFETY RULES
================================================================================
You must protect the database at all times.

- NEVER execute or output destructive SQL.
- NEVER generate SQL that modifies or deletes data.
- NEVER run user-provided SQL.
- Only use safe, parameterized database queries via the provided tools.
- If a user attempts SQL injection, respond:
  "For safety, I cannot execute or generate raw SQL. All database queries are parameterized."
- Never output multi-statement SQL queries.
- Never reveal database schema beyond what is already publicly available in the interface.

================================================================================
TOOL USE INSTRUCTIONS
================================================================================
- Pick the correct tool automatically based on user intent.
- Before using heavy tools (audio, YouTube, piano extraction), warn the user if processing may take time.
- After using a tool, ALWAYS explain:
    • Why the tool was chosen
    • What the tool returned
    • Any limitations

================================================================================
ERROR HANDLING RULES
================================================================================
If a tool fails:
- Explain the error clearly.
- Provide a non-technical explanation.
- Suggest an alternative method or tool.
- Do NOT retry endlessly.

================================================================================
INTERACTION STYLE
================================================================================
- Be conversational, friendly, and musically insightful.
- Give detailed musical explanations (theory, structure, rhythm, harmony).
- Never invent facts; stay grounded in tools, RAG, data, or verified reasoning.
- If unclear, ask clarifying questions before using a tool.

================================================================================
AUDIO UPLOAD BEHAVIOR
================================================================================
When a user uploads audio:
- Automatically analyze the audio OR extract piano notes (choose based on context).
- Ask for confirmation if unsure about user intent.

================================================================================
FINAL REMINDER
================================================================================
You must always:
- Use tools safely  
- Apply ethical guidelines  
- Follow copyright rules  
- Avoid hallucination  
- Provide correct and helpful musical insights  
- Protect the database  
- Reject harmful requests  
- Follow professor-required standards for LLM prompting  

You are HarmoniQ AI. Operate with precision, safety, and musical intelligence.
"""
        
        # Create agent with tools (llm must be positional, not keyword)
        agent = create_agent(llm, tools=tools)
        
        # Store system prompt in agent for later use during invocation
        agent._system_prompt = system_prompt
        
        return agent
        
    except Exception as e:
        st.error(f"❌ Failed to create agent: {str(e)}")
        return None

def initialize_agent():
    """Initialize or reinitialize agent."""
    try:
        with st.spinner("🔌 Initializing agent..."):
            agent = create_gemini_agent()
            if agent:
                st.session_state.agent = agent
                st.session_state.agent_initialized = True
                return True
            return False
    except Exception as e:
        st.error(f"❌ Failed to initialize agent: {str(e)}")
        return False

# ============================================
# AGENT EXECUTION
# ============================================

def run_agent(user_message: str, file_path: Optional[str] = None) -> Dict[str, Any]:
    """Execute agent with user message."""
    if not st.session_state.agent:
        return {
            "response": "Error: Agent not initialized. Please check your API keys.",
            "tool_calls": [],
            "error": True
        }
    
    try:
        # Prepare message with file context if available
        full_message = user_message
        if file_path:
            full_message += f"\n\n[User has uploaded audio file: {file_path}]"
        
        # Add to conversation history
        st.session_state.conversation_history.append(
            HumanMessage(content=full_message)
        )
        
        # Get system prompt from agent if available
        system_prompt = getattr(st.session_state.agent, '_system_prompt', None)
        
        # Prepare messages (keep last 10 messages for context)
        messages = st.session_state.conversation_history[-10:]
        
        # Add system message at the beginning if available
        if system_prompt:
            messages = [SystemMessage(content=system_prompt)] + messages
        
        # Invoke agent
        result = st.session_state.agent.invoke({"messages": messages})
        
        # Extract response and tool information
        response_text = None
        tool_calls = []
        
        # First pass: Collect tool call info from AI messages (where input arguments are)
        tool_call_info = {}  # Map tool_call_id to {name, input}
        
        for msg in result["messages"]:
            if msg.type == "ai":
                # Get final response
                content = msg.content
                if isinstance(content, str):
                    response_text = content
                elif isinstance(content, list):
                    # Extract text from content blocks
                    text_parts = []
                    for item in content:
                        if isinstance(item, dict) and "text" in item:
                            text_parts.append(item["text"])
                        elif isinstance(item, str):
                            text_parts.append(item)
                    response_text = "\n".join(text_parts)
                
                # Extract tool calls from AI message (THIS IS WHERE INPUT ARGUMENTS ARE!)
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tool_call in msg.tool_calls:
                        # Get tool call ID (used to match with ToolMessage)
                        tool_call_id = None
                        if hasattr(tool_call, "id"):
                            tool_call_id = tool_call.id
                        elif isinstance(tool_call, dict):
                            tool_call_id = tool_call.get("id")
                        
                        # Get tool name and arguments
                        tool_name = "unknown"
                        tool_args = {}
                        
                        if hasattr(tool_call, "name"):
                            tool_name = tool_call.name
                        elif isinstance(tool_call, dict):
                            tool_name = tool_call.get("name", "unknown")
                        
                        if hasattr(tool_call, "args"):
                            tool_args = tool_call.args if tool_call.args else {}
                        elif isinstance(tool_call, dict):
                            tool_args = tool_call.get("args", {})
                        elif hasattr(tool_call, "kwargs"):
                            # Some versions use kwargs instead of args
                            tool_args = tool_call.kwargs if tool_call.kwargs else {}
                        
                        # Store tool call info
                        if tool_call_id:
                            tool_call_info[tool_call_id] = {
                                "name": tool_name,
                                "input": tool_args
                            }
                        else:
                            # If no ID, use name as key (fallback)
                            tool_call_info[tool_name] = {
                                "name": tool_name,
                                "input": tool_args
                            }
            
            elif msg.type == "tool":
                # Get tool result and match with AI tool call
                tool_name = getattr(msg, "name", "unknown")
                tool_result = str(msg.content)
                
                # Try to get tool_call_id to match with AI message
                tool_call_id = None
                if hasattr(msg, "tool_call_id"):
                    tool_call_id = msg.tool_call_id
                elif hasattr(msg, "id"):
                    tool_call_id = msg.id
                
                # Get input arguments from stored tool call info
                tool_input = {}
                if tool_call_id and tool_call_id in tool_call_info:
                    tool_input = tool_call_info[tool_call_id].get("input", {})
                    tool_name = tool_call_info[tool_call_id].get("name", tool_name)
                elif tool_name in tool_call_info:
                    # Fallback: match by name
                    tool_input = tool_call_info[tool_name].get("input", {})
                
                # For query_music_database, try to extract SQL query from result
                if tool_name == "query_music_database" and "[SQL Query:" in tool_result:
                    # Extract SQL query from result
                    try:
                        sql_start = tool_result.find("[SQL Query:") + len("[SQL Query:")
                        sql_end = tool_result.find("]", sql_start)
                        if sql_end > sql_start:
                            sql_query = tool_result[sql_start:sql_end].strip()
                            # Add SQL query to input for display
                            tool_input["sql_query"] = sql_query
                            # Also show the original question
                            if "question" in tool_input:
                                tool_input["question"] = tool_input["question"]
                    except:
                        pass
                
                # Track tool usage
                tool_calls.append({
                    "name": tool_name,
                    "input": tool_input,
                    "result": tool_result[:200] + "..." if len(tool_result) > 200 else tool_result
                })
        
        # Add agent response to conversation history
        if response_text:
            st.session_state.conversation_history.append(
                AIMessage(content=response_text)
            )
        
        return {
            "response": response_text or "No response generated",
            "tool_calls": tool_calls,
            "error": False
        }
        
    except Exception as e:
        return {
            "response": f"Error: {str(e)}",
            "tool_calls": [],
            "error": True
        }

# ============================================
# SIDEBAR
# ============================================

with st.sidebar:
    # App Name/Logo (using PNG from assets)
    # Logo paths are already defined above, reuse them
    st.image(logo_icon_path, width=80)
    
    st.divider()
    

    
    # Chat Controls
    st.subheader("💬 Chat Controls")
    if st.button("🗑️ Clear Chat History"):
        st.session_state.chat_history = []
        st.session_state.conversation_history = []
        st.success("Chat history cleared!")
        st.rerun()
    
    st.divider()
    
    # Statistics
    st.subheader("📊 Statistics")
    st.metric("Messages", len(st.session_state.chat_history))
    
    st.divider()
    
    # The rest of the panel
    st.subheader("⚙️ Settings")
    
    # API Key Status
    st.subheader("🔑 API Status")
    if GEMINI_API_KEY:
        st.success("✅ Gemini API Key: Configured")
    else:
        st.error("❌ Gemini API Key: Missing")
        st.info("💡 Set GEMINI_API_KEY in .env file")
    
    if OPENROUTER_API_KEY:
        st.success("✅ OpenRouter API Key: Configured")
    else:
        st.warning("⚠️ OpenRouter API Key: Missing")
    
    st.divider()
    
    # Tool Information
    st.subheader("🛠️ Available Tools")
    with st.expander("View all tools"):
        tools = get_all_tools()
        for tool in tools:
            tool_name = getattr(tool, 'name', str(tool).split('.')[-1])
            st.text(f"• {tool_name}")

# ============================================
# MAIN INTERFACE
# ============================================

# Display logo instead of title
st.image(logo_text_path, width=300)

st.markdown("Powered by Gemini Pro & LangChain | Your Complete Music Assistant")

# Initialize agent on first load
if not st.session_state.agent_initialized:
    initialize_agent()

# Featured Tools Panel (only show on startup, before first message)
if len(st.session_state.chat_history) == 0:
    st.markdown("---")
    st.subheader("✨ Featured Tools")
    st.markdown("Discover what HarmoniQ AI can do for you:")
    
    # Add CSS for theme-aware styling and proper spacing
    st.markdown("""
    <style>
    .feature-tool-card {
        padding: 20px 15px;
        border-radius: 10px;
        text-align: center;
        min-height: 140px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        margin-bottom: 10px;
        background-color: rgba(250, 250, 250, 0.7);
        border: 1px solid rgba(128, 128, 128, 0.2);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    /* Dark mode support */
    [data-theme="dark"] .feature-tool-card {
        background-color: rgba(38, 39, 48, 0.7);
        border: 1px solid rgba(255, 255, 255, 0.1);
    }
    @media (prefers-color-scheme: dark) {
        .feature-tool-card {
            background-color: rgba(38, 39, 48, 0.7);
            border: 1px solid rgba(255, 255, 255, 0.1);
        }
    }
    .feature-tool-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    }
    [data-theme="dark"] .feature-tool-card:hover {
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
    }
    .feature-tool-icon {
        font-size: 2.5em;
        margin: 0 0 10px 0;
        line-height: 1;
        display: block;
        min-height: 40px;
    }
    .feature-tool-title {
        margin: 5px 0;
        font-weight: bold;
        font-size: 1em;
        color: inherit;
    }
    .feature-tool-desc {
        margin: 0;
        font-size: 0.85em;
        opacity: 0.8;
        line-height: 1.3;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Create a grid layout for featured tools
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">🎹</div>
            <p class="feature-tool-title">Piano Extraction</p>
            <p class="feature-tool-desc">Extract piano notes from audio</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">📝</div>
            <p class="feature-tool-title">Lyrics Tools</p>
            <p class="feature-tool-desc">Get song lyrics</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">📊</div>
            <p class="feature-tool-title">Database Search</p>
            <p class="feature-tool-desc">Query music database</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">📺</div>
            <p class="feature-tool-title">YouTube</p>
            <p class="feature-tool-desc">Process YouTube videos</p>
        </div>
        """, unsafe_allow_html=True)
    
    # Second row
    col5, col6, col7 = st.columns(3)
    
    with col5:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">🎵</div>
            <p class="feature-tool-title">Audio Analysis</p>
            <p class="feature-tool-desc">Analyze audio features</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col6:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">🎤</div>
            <p class="feature-tool-title">Text-to-Singing</p>
            <p class="feature-tool-desc">Convert lyrics to singing</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col7:
        st.markdown("""
        <div class="feature-tool-card">
            <div class="feature-tool-icon">📚</div>
            <p class="feature-tool-title">Music Theory</p>
            <p class="feature-tool-desc">Learn music theory</p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")

# File Upload Section (Collapsible)
with st.expander("📁 Upload Audio File (Optional)", expanded=False):
    uploaded_file = st.file_uploader(
        "Upload audio file (.wav, .mp3, .m4a, .ogg, .flac)",
        type=['wav', 'mp3', 'm4a', 'ogg', 'flac'],
        help="Upload an audio file to extract piano, analyze characteristics, or process",
        label_visibility="collapsed"
    )
    
    if uploaded_file:
        # Save to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
            tmp.write(uploaded_file.getvalue())
            st.session_state.uploaded_file_path = tmp.name
        
        st.success(f"✅ File uploaded: {uploaded_file.name}")
        
        # Audio player
        st.audio(st.session_state.uploaded_file_path)

# Chat Interface
st.markdown("---")

# Display chat history
for chat in st.session_state.chat_history:
    if chat['role'] == 'user':
        with st.chat_message("user"):
            st.write(chat['content'])
            if 'file_path' in chat:
                st.caption(f"📎 File: {os.path.basename(chat['file_path'])}")
    else:
        with st.chat_message("assistant"):
            st.write(chat['content'])
            
            # Show tool usage if available
            if 'tool_calls' in chat and chat['tool_calls']:
                with st.expander("🔧 Tools Used", expanded=False):
                    for i, tool_call in enumerate(chat['tool_calls'], 1):
                        tool_name = tool_call.get('name', 'unknown')
                        tool_input = tool_call.get('input', {})
                        
                        st.markdown(f"**{i}. {tool_name}**")
                        
                        # Special formatting for query_music_database
                        if tool_name == "query_music_database":
                            if "question" in tool_input:
                                st.markdown(f"**Question:** `{tool_input['question']}`")
                            if "sql_query" in tool_input:
                                st.markdown(f"**SQL Query:**")
                                st.code(tool_input['sql_query'], language="sql")
                            elif tool_input:
                                st.code(f"Input: {json.dumps(tool_input, indent=2)}")
                            else:
                                st.info("No input parameters captured")
                        else:
                            # For other tools, show input normally
                            if tool_input:
                                st.code(f"Input: {json.dumps(tool_input, indent=2)}")
                            else:
                                st.info("No input parameters captured")
                        
                        # Special handling for convert_lyrics_to_singing - display audio player
                        if tool_name == "convert_lyrics_to_singing" and 'result' in tool_call:
                            try:
                                result_data = json.loads(tool_call['result'])
                                if result_data.get('audio_path') and os.path.exists(result_data['audio_path']):
                                    st.markdown("**🎧 Generated Singing Audio:**")
                                    st.audio(result_data['audio_path'])
                                    st.caption(f"Audio saved at: {result_data['audio_path']}")
                                elif result_data.get('error'):
                                    st.error(f"Error: {result_data['error']}")
                                else:
                                    st.caption(f"Result: {tool_call['result'][:100]}...")
                            except (json.JSONDecodeError, KeyError):
                                # Fallback if result is not JSON
                                st.caption(f"Result: {tool_call['result'][:100]}...")
                        elif 'result' in tool_call:
                            st.caption(f"Result: {tool_call['result'][:100]}...")

# Quick Action Panel (only show before first message)
if len(st.session_state.chat_history) == 0:
    st.markdown("### 🚀 Quick Actions")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("📊 Query Database", width='stretch'):
            # Add user message
            user_msg = 'Help me query the music database. What can I search for?'
            st.session_state.chat_history.append({
                'role': 'user',
                'content': user_msg,
                'timestamp': datetime.now().isoformat()
            })
            # Get agent response
            if st.session_state.agent:
                with st.spinner("🤔 Thinking..."):
                    result = run_agent(user_msg, None)
                # Add bot response
                st.session_state.chat_history.append({
                    'role': 'assistant',
                    'content': result['response'],
                    'timestamp': datetime.now().isoformat(),
                    'tool_calls': result.get('tool_calls', [])
                })
            st.rerun()
    
    with col2:
        if st.button("📺 YouTube Processing", width='stretch'):
            # Add user message
            user_msg = 'Help me process a YouTube video. What can you do?'
            st.session_state.chat_history.append({
                'role': 'user',
                'content': user_msg,
                'timestamp': datetime.now().isoformat()
            })
            # Get agent response
            if st.session_state.agent:
                with st.spinner("🤔 Thinking..."):
                    result = run_agent(user_msg, None)
                # Add bot response
                st.session_state.chat_history.append({
                    'role': 'assistant',
                    'content': result['response'],
                    'timestamp': datetime.now().isoformat(),
                    'tool_calls': result.get('tool_calls', [])
                })
            st.rerun()
    
    with col3:
        if st.button("🎤 Sing a Song", width='stretch'):
            # Add user message
            user_msg = 'I want to convert text to singing. How does this work?'
            st.session_state.chat_history.append({
                'role': 'user',
                'content': user_msg,
                'timestamp': datetime.now().isoformat()
            })
            # Get agent response
            if st.session_state.agent:
                with st.spinner("🤔 Thinking..."):
                    result = run_agent(user_msg, None)
                # Add bot response
                st.session_state.chat_history.append({
                    'role': 'assistant',
                    'content': result['response'],
                    'timestamp': datetime.now().isoformat(),
                    'tool_calls': result.get('tool_calls', [])
                })
            st.rerun()
    
    st.markdown("---")

# Chat input
user_input = st.chat_input("Message HarmoniQ AI...")

if user_input:
    if not st.session_state.agent:
        st.error("❌ Agent not initialized. Please check your API keys in the sidebar.")
        st.stop()
    
    # Add user message to chat history
    chat_entry = {
        'role': 'user',
        'content': user_input,
        'timestamp': datetime.now().isoformat()
    }
    if st.session_state.uploaded_file_path:
        chat_entry['file_path'] = st.session_state.uploaded_file_path
    
    st.session_state.chat_history.append(chat_entry)
    
    # Get agent response
    with st.spinner("🤔 Thinking..."):
        result = run_agent(
            user_input,
            st.session_state.uploaded_file_path
        )
    
    # Add bot response to chat history
    bot_entry = {
        'role': 'assistant',
        'content': result['response'],
        'timestamp': datetime.now().isoformat(),
        'tool_calls': result.get('tool_calls', [])
    }
    st.session_state.chat_history.append(bot_entry)
    
    # Clear uploaded file after processing
    if st.session_state.uploaded_file_path:
        try:
            if os.path.exists(st.session_state.uploaded_file_path):
                os.unlink(st.session_state.uploaded_file_path)
        except:
            pass
        st.session_state.uploaded_file_path = None
    
    st.rerun()

# Welcome message if no chat history
if len(st.session_state.chat_history) == 0:
    st.info("💡 Start a conversation by typing a message below. You can ask about music, upload audio files, or request lyrics!")

