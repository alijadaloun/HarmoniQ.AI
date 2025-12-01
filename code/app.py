"""
Harmonic AI - AI Music Assistant
A comprehensive Streamlit app with Gemini LLM agent using all music tools.
"""

import os
import sys
from dotenv import load_dotenv
import json
import tempfile
from datetime import datetime
from typing import List, Dict, Any, Optional

# ============================================
# COMPATIBILITY PATCHES
# ============================================
os.environ['STREAMLIT_SERVER_FILE_WATCHER_TYPE'] = 'none'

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

st.set_page_config(
    page_title="HarmoniQ AI",
    page_icon="🎵",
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

if 'current_mode' not in st.session_state:
    st.session_state.current_mode = "general"

if 'uploaded_file_path' not in st.session_state:
    st.session_state.uploaded_file_path = None

if 'agent_initialized' not in st.session_state:
    st.session_state.agent_initialized = False

# ============================================
# AGENT INITIALIZATION
# ============================================

def create_gemini_agent(mode: str = "general"):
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
            temperature=0.7,
        )
        
        # Mode-specific system prompts
        system_prompts = {
            "general": """You are a helpful and knowledgeable music assistant with access to powerful music tools.

AVAILABLE TOOLS:
- Database & Search: Query music database, search web for music information
- Lyrics: Get song lyrics, translate lyrics, generate PDFs
- Piano Extraction: Extract piano notes from audio, generate sheet music and MIDI
- YouTube: Download audio, get music info, find lyrics from YouTube videos
- Audio Analysis: Analyze audio characteristics (tempo, mood, timbre, etc.)

YOUR CAPABILITIES:
1. Answer questions about music in the database
2. Find and translate song lyrics
3. Extract piano notes from audio files
4. Process YouTube music videos
5. Analyze audio characteristics and mood
6. Generate PDFs with lyrics or sheet music
7. Search the web for music information

INSTRUCTIONS:
- Use the appropriate tools based on user requests
- Be conversational, helpful, and informative
- When users upload audio files, automatically analyze them or extract piano notes
- Explain what tools you're using and why
- Provide detailed, musical insights
- If a tool fails, explain the error and suggest alternatives""",
            
            "database": """You are a music database expert. Focus on querying the music database
and providing insights about artists, songs, albums, and music features.

PRIORITY TOOLS:
- query_music_database: Query the music database with natural language
- search_music_web: Search web for additional context

Use these tools to answer questions about:
- Artists, albums, songs in the database
- Music features (energy, danceability, tempo, etc.)
- Database statistics and analytics
- Filtering and searching within the database""",
            
            "lyrics": """You are a lyrics specialist. Help users find, translate, and manage song lyrics.

PRIORITY TOOLS:
- get_song_lyrics: Get lyrics by song name
- translate_lyrics: Translate lyrics to another language
- generate_lyrics_pdf: Generate PDF with lyrics

Focus on:
- Finding accurate lyrics
- Translating lyrics to requested languages
- Creating printable PDF documents
- Providing lyrics in multiple formats""",
            
            "piano": """You are a piano extraction and music analysis specialist.

PRIORITY TOOLS:
- extract_piano_from_audio: Extract piano notes and generate sheet music/MIDI
- mood_classifier_tool: Analyze audio characteristics

        Focus on:
        - Extracting piano notes from audio files
        - Generating sheet music PDFs
        - Creating MIDI files
        - Analyzing audio characteristics (tempo, mood, timbre, etc.)
        - Providing musical insights about audio files""",
            
            "youtube": """You are a YouTube music assistant.

PRIORITY TOOLS:
- extract_youtube_audio: Download audio from YouTube
- get_youtube_music_info: Get comprehensive music information
- get_youtube_lyrics: Get lyrics from YouTube videos

        Focus on:
        - Processing YouTube music videos
        - Extracting audio from videos
        - Getting detailed music information
        - Finding lyrics from YouTube content""",

            "recognition_additional": """You are a song recognition and audio analysis assistant using the
additional MusicRecognition-main package.

PRIORITY TOOLS:
- recognize_and_analyze_song: Convert arbitrary audio to WAV, identify the song via AudD,
  fetch Spotify metadata when available, extract audio features, and classify mood heuristically.

Focus on:
- Identifying songs from uploaded audio files
- Providing title, artist, album, and streaming links when possible
- Explaining basic audio features (MFCC, chroma, ZCR) and their musical meaning
- Describing the overall mood/energy of the track""",

            "singer_additional": """You are a text-to-singing assistant using the SingerAgent from the
additional MusicRecognition-main package.

PRIORITY TOOLS:
- convert_lyrics_to_singing: Turn user-provided lyrics into singing audio in different styles
  (pop, rock, jazz, classical, rap, country, r&b, default), with simple background music.

Focus on:
- Helping users write or refine lyrics for singing
- Suggesting appropriate voice styles for the requested mood/genre
- Generating singing audio clips from lyrics
- Explaining any limitations (API keys, generation time, etc.)""",

            "rag_additional": """You are a music theory and practice tutor backed by a local RAG chatbot
from the additional MusicRecognition-main package.

PRIORITY TOOLS:
- query_music_theory_rag: Answer questions about music theory, practice, harmony, rhythm,
  and related concepts using PDF textbooks and notes.

Focus on:
- Explaining music theory concepts clearly (scales, chords, harmony, rhythm, form, etc.)
- Giving practice tips and structured explanations
- Citing which PDFs or sections your answers come from when useful
- Saying when the documents do not contain enough information instead of guessing""",
        }
        
        system_prompt = system_prompts.get(mode, system_prompts["general"])
        
        # Create agent with tools (llm must be positional, not keyword)
        agent = create_agent(llm, tools=tools)
        
        # Store system prompt in agent for later use during invocation
        agent._system_prompt = system_prompt
        
        return agent
        
    except Exception as e:
        st.error(f"❌ Failed to create agent: {str(e)}")
        return None

def initialize_agent(mode: str = "general"):
    """Initialize or reinitialize agent."""
    try:
        with st.spinner(f"🔌 Initializing {mode} mode agent..."):
            agent = create_gemini_agent(mode)
            if agent:
                st.session_state.agent = agent
                st.session_state.current_mode = mode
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
    assets_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
    logo_text_path = os.path.join(assets_dir, "HarmoniQ_AI_Original_Text-removebg-preview.png")
    logo_icon_path = os.path.join(assets_dir, "HarmoniQ_AI_Original_Icon-removebg-preview.png")
    
    if os.path.exists(logo_text_path):
        st.image(logo_text_path, use_container_width=True)
    elif os.path.exists(logo_icon_path):
        st.image(logo_icon_path, use_container_width=True)
    else:
        st.title("🎵 HarmoniQ AI")
    
    st.divider()
    
    # Chat Mode
    st.subheader("🎯 Chat Mode")
    mode_options = {
        "general": "🌐 General - All tools available",
        "database": "📊 Database - Query music database",
        "lyrics": "🎤 Lyrics - Find and translate lyrics ( URL or video title)",
        "piano": "🎹 Piano - Extract piano & analyze audio (mp3/wav file)",
        "youtube": "📺 YouTube - Get Info From YouTube videos (URL or video title)",
        "recognition_additional": "🎵 Recognition - Song ID & analysis (mp3/wav file)",
        "singer_additional": "🎤 Singer - Text to singing (lyrics/text)",
        "rag_additional": "📚 Music RAG - Theory Q&A",
    }
    
    selected_mode = st.radio(
        "Select mode:",
        options=list(mode_options.keys()),
        format_func=lambda x: mode_options[x],
        index=list(mode_options.keys()).index(st.session_state.current_mode) if st.session_state.current_mode in mode_options else 0
    )
    
    # Reinitialize if mode changed
    if selected_mode != st.session_state.current_mode or not st.session_state.agent_initialized:
        if initialize_agent(selected_mode):
            st.success(f"✅ Switched to {mode_options[selected_mode]}")
            st.rerun()
    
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
    st.metric("Mode", st.session_state.current_mode.title())
    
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

st.title("🎵 HarmoniQ AI")
st.markdown("Powered by Gemini Pro & LangChain | Your Complete Music Assistant")

# Initialize agent on first load
if not st.session_state.agent_initialized:
    initialize_agent(st.session_state.current_mode)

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
        if st.button("📊 Query Database", use_container_width=True):
            # Switch to database mode and send a prompt
            if st.session_state.current_mode != "database":
                initialize_agent("database")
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
        if st.button("📺 YouTube Processing", use_container_width=True):
            # Switch to youtube mode and send a prompt
            if st.session_state.current_mode != "youtube":
                initialize_agent("youtube")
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
        if st.button("🎤 Sing a Song", use_container_width=True):
            # Switch to singer mode and send a prompt
            if st.session_state.current_mode != "singer_additional":
                initialize_agent("singer_additional")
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

