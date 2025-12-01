import os
import sys
from dotenv import load_dotenv
load_dotenv()

# Workaround for PyTorch/Streamlit compatibility issue with Python 3.13
# Set environment variable to disable file watching issues
os.environ['STREAMLIT_SERVER_FILE_WATCHER_TYPE'] = 'none'

# Aggressive workaround: Patch torch._classes before Streamlit imports it
try:
    import torch
    if hasattr(torch, '_classes'):
        # Patch the __getattr__ method to handle __path__._path gracefully
        original_getattr = torch._classes.__class__.__getattr__
        
        def safe_getattr(self, name):
            # Handle the problematic __path__._path access
            if name == '__path__._path' or name == '_path':
                return []
            try:
                return original_getattr(self, name)
            except (RuntimeError, AttributeError):
                # Return empty list for path-related attributes
                if 'path' in name.lower():
                    return []
                raise
        
        # Replace the __getattr__ method
        torch._classes.__class__.__getattr__ = safe_getattr
        
        # Also ensure __path__ exists as a safe object
        class SafePath:
            def __init__(self):
                self._path = []
            def __iter__(self):
                return iter(self._path)
            def __len__(self):
                return 0
        
        if not hasattr(torch._classes, '__path__'):
            torch._classes.__path__ = SafePath()
except Exception as e:
    # Silently fail - if torch isn't available or patching fails, continue anyway
    pass

import streamlit as st

# Patch Streamlit's watcher module to handle torch gracefully (after import)
def patch_streamlit_watcher():
    """Patch Streamlit's file watcher to avoid torch._classes errors."""
    try:
        # Import and patch the watcher module
        import streamlit.watcher.local_sources_watcher as watcher
        original_extract_paths = watcher.extract_paths
        
        def safe_extract_paths(module):
            """Safe version of extract_paths that handles torch gracefully."""
            try:
                return original_extract_paths(module)
            except (RuntimeError, AttributeError) as e:
                # If it's a torch-related error, return empty list
                if 'torch' in str(type(module)) or 'torch' in str(module) or 'torch' in str(e):
                    return []
                # Re-raise if it's a different error
                raise
        
        watcher.extract_paths = safe_extract_paths
    except Exception:
        # If patching fails, continue anyway
        pass

# Apply watcher patch after streamlit import
patch_streamlit_watcher()
from music_chatbot import MusicChatbot
from datetime import datetime
import tempfile
import shutil
from onsets_to_midi import audio_to_midi
from piano_extraction import PianoExtractor

# Add at the top (after imports, around line 45):
# Replace lines 81-86 with:
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "alijad123"),
    "database": os.getenv("DB_NAME", "my_music_db")
}

# Lines 89-90 are fine, but need load_dotenv() above
API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL = os.getenv("OPENROUTER_MODEL")

# Page configuration
st.set_page_config(
    page_title="🎵 Smart Music Chatbot",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .subtitle {
        text-align: center;
        color: #666;
        margin-bottom: 2rem;
    }
    .stButton>button {
        width: 100%;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 10px;
        padding: 0.5rem 1rem;
        font-weight: bold;
    }
    .chat-message {
        padding: 1rem;
        border-radius: 10px;
        margin-bottom: 1rem;
    }
    .user-message {
        background-color: #e3f2fd;
        margin-left: 20%;
    }
    .bot-message {
        background-color: #f3e5f5;
        margin-right: 20%;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    </style>
""", unsafe_allow_html=True)

# Initialize session state
if 'chatbot' not in st.session_state:
    st.session_state.chatbot = None
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'db_connected' not in st.session_state:
    st.session_state.db_connected = False
if 'current_lyrics' not in st.session_state:
    st.session_state.current_lyrics = None
if 'current_translation' not in st.session_state:
    st.session_state.current_translation = None
# Session state for lyrics (no audio files needed)
if 'current_lyrics' not in st.session_state:
    st.session_state.current_lyrics = None
if 'current_song_info' not in st.session_state:
    st.session_state.current_song_info = None
if 'extracted_notes' not in st.session_state:
    st.session_state.extracted_notes = None
if 'music_chatbot_youtube' not in st.session_state:
    st.session_state.music_chatbot_youtube = None
if 'youtube_video_info' not in st.session_state:
    st.session_state.youtube_video_info = None
if 'youtube_audio_path' not in st.session_state:
    st.session_state.youtube_audio_path = None
if 'youtube_music_chat_history' not in st.session_state:
    st.session_state.youtube_music_chat_history = []

# Auto-connect to database on startup
if st.session_state.chatbot is None:
    with st.spinner("🔌 Connecting to database..."):
        chatbot = MusicChatbot(DB_CONFIG, API_KEY, MODEL)
        if chatbot.connect_db():
            st.session_state.chatbot = chatbot
            st.session_state.db_connected = True
            
            # Sync lyrics state
            if st.session_state.current_lyrics:
                chatbot.current_lyrics = st.session_state.current_lyrics
            if st.session_state.current_translation:
                chatbot.current_translation = st.session_state.current_translation
        else:
            st.session_state.db_connected = False
            st.error("❌ Failed to connect to database. Please check your database connection.")

# Initialize YouTube Music Chatbot
if st.session_state.music_chatbot_youtube is None:
    from music_chatbot_youtube import MusicChatbotYouTube
    OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
    st.session_state.music_chatbot_youtube = MusicChatbotYouTube(API_KEY, OPENROUTER_URL, MODEL)

# Main header
st.markdown('<p class="main-header">🎵 Smart Music Chatbot</p>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Intelligent music database assistant with web-enhanced knowledge</p>', unsafe_allow_html=True)

# Create tabs for different features
# YouTube Music tab doesn't need database, so always create tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs(["💬 Chat", "🎤 Get Lyrics", "🌐 Translation & PDF", "🎼 Voice to Notes", "🎵 YouTube Music"])

# Main content area
# Chat Tab (requires database)
if st.session_state.db_connected:
    with tab1:
        # Clear chat button (small, top right)
        if len(st.session_state.chat_history) > 0:
            col1, col2 = st.columns([5, 1])
            with col2:
                if st.button("🗑️ Clear Chat", use_container_width=True):
                    st.session_state.chat_history = []
                    if st.session_state.chatbot:
                        st.session_state.chatbot.conversation_history = []
                    st.rerun()
        
        # Chat interface
        chat_container = st.container()
        
        # Display chat history
        with chat_container:
            if len(st.session_state.chat_history) == 0:
                st.info("👋 Hi! I'm your smart music assistant. Ask me anything about your music database or music in general!")
                
                # Show clickable question buttons
                st.markdown("### 💡 Quick Questions - Click to Ask")
                st.markdown("Choose a question below to get instant answers:")
                
                # Organize questions into categories
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**📊 Database Queries**")
                    quick_questions_db = [
                        "Show me all artists in the database",
                        "What are the top 10 most energetic songs?",
                        "Find songs released in 2023",
                        "What albums does artist ID 1 have?",
                        "Show me songs with high danceability",
                        "List all albums in the database"
                    ]
                    
                    for question in quick_questions_db:
                        if st.button(f"❓ {question}", key=f"quick_db_{hash(question)}", use_container_width=True):
                            if st.session_state.chatbot:
                                # Add user message to history
                                st.session_state.chat_history.append({
                                    'role': 'user',
                                    'content': question,
                                    'timestamp': datetime.now().isoformat()
                                })
                                
                                # Get response
                                with st.spinner("🤔 Thinking and searching..."):
                                    result = st.session_state.chatbot.ask(question)
                                
                                # Add bot response to history
                                bot_response = result.get('answer', 'Sorry, I could not process your request.')
                                
                                st.session_state.chat_history.append({
                                    'role': 'assistant',
                                    'content': bot_response,
                                    'timestamp': datetime.now().isoformat()
                                })
                                
                                # Rerun to update UI
                                st.rerun()
                
                with col2:
                    st.markdown("**🌐 General Music Questions**")
                    quick_questions_web = [
                        "Tell me about the latest music trends",
                        "What are popular music genres right now?",
                        "Explain music theory basics",
                        "What makes a song energetic?",
                        "How do music streaming services work?",
                        "What is the history of jazz music?"
                    ]
                    
                    for question in quick_questions_web:
                        if st.button(f"❓ {question}", key=f"quick_web_{hash(question)}", use_container_width=True):
                            if st.session_state.chatbot:
                                # Add user message to history
                                st.session_state.chat_history.append({
                                    'role': 'user',
                                    'content': question,
                                    'timestamp': datetime.now().isoformat()
                                })
                                
                                # Get response
                                with st.spinner("🤔 Thinking and searching..."):
                                    result = st.session_state.chatbot.ask(question)
                                
                                # Add bot response to history
                                bot_response = result.get('answer', 'Sorry, I could not process your request.')
                                
                                st.session_state.chat_history.append({
                                    'role': 'assistant',
                                    'content': bot_response,
                                    'timestamp': datetime.now().isoformat()
                                })
                                
                                # Rerun to update UI
                                st.rerun()
                
                st.divider()
                st.markdown("**Or type your own question below:**")
                st.info("🔒 **Security Note:** Only SELECT queries are allowed. Data modification operations (DELETE, UPDATE, INSERT, DROP, etc.) are automatically blocked for your protection.")
            
            # Display chat history
            for chat in st.session_state.chat_history:
                if chat['role'] == 'user':
                    with st.chat_message("user"):
                        st.write(chat['content'])
                else:
                    with st.chat_message("assistant"):
                        st.write(chat['content'])
            
            # Input area
            user_input = st.chat_input("Ask me anything about your music database...")
            
            if user_input and st.session_state.chatbot:
                # Add user message to history
                st.session_state.chat_history.append({
                    'role': 'user',
                    'content': user_input,
                    'timestamp': datetime.now().isoformat()
                })
                
                # Get response
                with st.spinner("🤔 Thinking and searching..."):
                    result = st.session_state.chatbot.ask(user_input)
                
                # Add bot response to history (without metadata - clean interface)
                bot_response = result.get('answer', 'Sorry, I could not process your request.')
                
                st.session_state.chat_history.append({
                    'role': 'assistant',
                    'content': bot_response,
                    'timestamp': datetime.now().isoformat()
                })
                
                # Rerun to update UI
                st.rerun()
else:
    # Database not connected - show message in Chat tab
    with tab1:
        st.error("❌ Unable to connect to database. Please check your database configuration and ensure MySQL is running.")
        st.info("💡 Make sure your database is accessible with the configured credentials.")
        st.info("💡 Other tabs (Get Lyrics, Translation, Voice to Notes, YouTube Music) work without database connection.")

# Lyrics Fetching Tab (no database needed)
with tab2:
    st.header("🎵 Get Song Lyrics")
    st.markdown("Enter the song name (and optionally artist) to get lyrics using OpenRouter DeepSeek model.")

    # --- Song Name Input ---
    col1, col2 = st.columns([2, 1])
    with col1:
        song_name = st.text_input(
            "Song Name:",
            value="",
            placeholder="e.g., Bohemian Rhapsody",
            key="song_name_input"
        )
    with col2:
        artist_name = st.text_input(
            "Artist (Optional):",
            value="",
            placeholder="e.g., Queen",
            key="artist_name_input"
        )
    
    # Get lyrics button
    get_lyrics_clicked = st.button("🎵 Get Lyrics", use_container_width=True, key="get_lyrics_btn")
    
    # Get lyrics state
    current_lyrics = st.session_state.get('current_lyrics', None)
    current_song_info = st.session_state.get('current_song_info', None)
    
    # Clear button if lyrics exist
    if current_lyrics:
        if st.button("🔄 Clear", use_container_width=True, key="clear_lyrics_btn"):
            st.session_state.current_lyrics = None
            st.session_state.current_song_info = None
            st.rerun()
    
    # Get lyrics from OpenRouter
    if get_lyrics_clicked and song_name:
        with st.spinner("🎵 Fetching lyrics using OpenRouter DeepSeek..."):
            if st.session_state.chatbot:
                lyrics = st.session_state.chatbot.get_lyrics_by_name(
                    song_name.strip(),
                    artist_name.strip() if artist_name else None
                )
                if lyrics:
                    st.session_state.current_lyrics = lyrics
                    st.session_state.current_song_info = {
                        'song': song_name.strip(),
                        'artist': artist_name.strip() if artist_name else None
                    }
                    st.success("✓ Lyrics fetched successfully!")
                    st.rerun()
                else:
                    st.error("❌ Failed to fetch lyrics. Please check the song name and try again.")
    
    # Show lyrics if available
    if current_lyrics:
        st.divider()
        st.subheader("📝 Lyrics")
        
        # Display song info
        if current_song_info:
            song_display = current_song_info['song']
            if current_song_info['artist']:
                song_display += f" by {current_song_info['artist']}"
            st.markdown(f"**{song_display}**")
        
        # Display lyrics
        st.text_area(
            "Lyrics:",
            value=current_lyrics,
            height=400,
            disabled=True,
            key="lyrics_display"
        )
        
        st.divider()
        st.subheader("📥 Download Options")
        
        # Download options
        download_col1, download_col2 = st.columns(2)
        
        with download_col1:
            lyrics_language = st.selectbox(
                "Select Language:",
                ["Original", "Spanish", "French", "German", "Italian", "Portuguese", "Japanese", "Korean", "Chinese", "Arabic", "Hindi", "Russian"],
                key="lyrics_language"
            )
        
        with download_col2:
            download_format = st.radio(
                "Format:",
                ["PDF", "Text File"],
                horizontal=True,
                key="lyrics_format"
            )
        
        # Download button
        if st.button("⬇️ Download Lyrics", use_container_width=True, key="download_lyrics_btn"):
            if st.session_state.chatbot:
                # Translate if needed
                final_lyrics = current_lyrics
                is_translation = False
                
                if lyrics_language != "Original":
                    with st.spinner(f"🌐 Translating to {lyrics_language}..."):
                        translated = st.session_state.chatbot.translate_lyrics(
                            lyrics=current_lyrics,
                            target_language=lyrics_language
                        )
                    if translated:
                        final_lyrics = translated
                        is_translation = True
                    else:
                        st.warning(f"⚠️ Translation failed. Using original lyrics.")
                
                # Generate filename
                song_safe = "".join(c for c in (current_song_info['song'] if current_song_info else "song") if c.isalnum() or c in (' ', '-', '_')).rstrip()
                if is_translation:
                    filename_suffix = f"_{lyrics_language.lower().replace(' ', '_')}"
                else:
                    filename_suffix = ""
                
                if download_format == "PDF":
                    pdf_filename = f"lyrics{filename_suffix}_{song_safe}.pdf"
                    
                    with st.spinner("📄 Generating PDF..."):
                        success = st.session_state.chatbot.generate_lyrics_pdf(
                            lyrics=final_lyrics,
                            output_path=pdf_filename,
                            title=f"Song Lyrics - {song_safe}",
                            is_translation=is_translation,
                            original_language="Original",
                            target_language=lyrics_language if is_translation else None
                        )
                        
                        if success and os.path.exists(pdf_filename):
                            with open(pdf_filename, "rb") as pdf_file:
                                st.download_button(
                                    label="⬇️ Download PDF",
                                    data=pdf_file.read(),
                                    file_name=pdf_filename,
                                    mime="application/pdf",
                                    use_container_width=True,
                                    key="download_pdf_final"
                                )
                            # Clean up
                            try:
                                os.remove(pdf_filename)
                            except:
                                pass
                        else:
                            st.error("❌ Failed to generate PDF")
                else:
                    # Text file
                    txt_filename = f"lyrics{filename_suffix}_{song_safe}.txt"
                    st.download_button(
                        label="⬇️ Download Text File",
                        data=final_lyrics,
                        file_name=txt_filename,
                        mime="text/plain",
                        use_container_width=True,
                        key="download_txt_final"
                    )

# Translation & PDF Tab
with tab3:
    st.header("🌐 Translation & PDF Download")
    
    if st.session_state.current_lyrics:
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📝 Original Lyrics")
            st.text_area("", st.session_state.current_lyrics, height=300, key="original_display", disabled=True)
        
        with col2:
            st.subheader("🌐 Translation")
            
            target_language = st.text_input("Target Language", value="Spanish", placeholder="e.g., Spanish, French, Japanese")
            
            if st.button("🔄 Translate", use_container_width=True):
                if st.session_state.chatbot:
                    with st.spinner(f"Translating to {target_language}..."):
                        translated = st.session_state.chatbot.translate_lyrics(target_language=target_language)
                    
                    if translated:
                        st.session_state.current_translation = translated
                        # Sync with chatbot
                        st.session_state.chatbot.current_translation = translated
                        st.success(f"✓ Translated to {target_language}!")
                    else:
                        st.error("❌ Translation failed. Please try again.")
            
            if st.session_state.current_translation:
                st.text_area("", st.session_state.current_translation, height=300, key="translation_display", disabled=True)
        
        st.divider()
        
        # PDF Download Section
        st.subheader("📄 Download PDF")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            pdf_filename = st.text_input("PDF Filename", value="song_lyrics.pdf", key="pdf_filename")
        
        with col2:
            download_option = st.radio(
                "Download Option",
                ["Original Only", "Translation Only", "Both"],
                horizontal=True
            )
        
        with col3:
            st.write("")  # Spacing
            if st.button("📥 Generate & Download PDF", use_container_width=True):
                if st.session_state.chatbot:
                    with st.spinner("Generating PDF..."):
                        if download_option == "Both" and st.session_state.current_translation:
                            success = st.session_state.chatbot.pdf_generator.generate_combined(
                                original_lyrics=st.session_state.current_lyrics,
                                translated_lyrics=st.session_state.current_translation,
                                output_path=pdf_filename,
                                title="Song Lyrics",
                                original_language="Original",
                                target_language="Translated"
                            )
                        elif download_option == "Translation Only" and st.session_state.current_translation:
                            success = st.session_state.chatbot.generate_lyrics_pdf(
                                lyrics=st.session_state.current_translation,
                                output_path=pdf_filename,
                                title="Song Lyrics - Translation",
                                is_translation=True,
                                original_language="Original",
                                target_language="Translated"
                            )
                        else:
                            success = st.session_state.chatbot.generate_lyrics_pdf(
                                lyrics=st.session_state.current_lyrics,
                                output_path=pdf_filename,
                                title="Song Lyrics",
                                is_translation=False,
                                original_language="Original"
                            )
                        
                        if success and os.path.exists(pdf_filename):
                            with open(pdf_filename, "rb") as pdf_file:
                                st.download_button(
                                    label="⬇️ Download PDF",
                                    data=pdf_file.read(),
                                    file_name=pdf_filename,
                                    mime="application/pdf",
                                    use_container_width=True
                                )
                            # Clean up
                            try:
                                os.unlink(pdf_filename)
                            except:
                                pass
                        else:
                            st.error("❌ PDF generation failed.")
    else:
        st.info("👆 Please get lyrics first in the 'Get Lyrics' tab.")
    
# Piano Extraction and Sheet Music Tab
with tab4:
    st.header("🎹 Piano Extraction & Sheet Music Generator")
    st.markdown(
        "Upload an MP3 music file with voice. We'll extract the piano notes, generate sheet music PDF, "
        "and create a synthesized piano audio file for playback verification."
    )
    
    # Initialize PianoExtractor in session state
    if 'piano_extractor' not in st.session_state:
        try:
            st.session_state.piano_extractor = PianoExtractor()
        except ImportError as e:
            st.error(f"❌ Missing required libraries: {e}")
            st.info("💡 Please install required packages: `pip install librosa soundfile`")
            st.stop()
    
    # Upload audio file
    uploaded_audio = st.file_uploader(
        "Upload Music File (MP3, WAV, M4A, OGG, FLAC)",
        type=['mp3', 'wav', 'm4a', 'ogg', 'flac'],
        help="Upload a music file with piano and vocals. The system will extract piano notes.",
        key="piano_extraction_uploader"
    )
    
    if uploaded_audio:
        # Display audio player
        st.audio(uploaded_audio, format='audio/mp3')
        
        # Processing options
        col1, col2, col3 = st.columns(3)
        with col1:
            tempo = st.slider("Tempo (BPM)", min_value=60, max_value=180, value=120, 
                            help="Adjust tempo for MIDI and sheet music generation")
        with col2:
            max_duration = st.selectbox(
                "Process Duration",
                [30, 60, 90, 120, None],
                index=1,
                format_func=lambda x: f"First {x}s" if x else "Full file",
                help="Limit processing to first N seconds for faster results (recommended: 60s)"
            )
        with col3:
            process_button = st.button("🎹 Extract Piano & Generate Sheet Music", 
                                      use_container_width=True, key="extract_piano_btn")
        
        if process_button:
            tmp_dir = tempfile.mkdtemp()
            try:
                # Save uploaded file
                raw_audio_path = os.path.join(tmp_dir, uploaded_audio.name)
                with open(raw_audio_path, "wb") as tmp_file:
                    tmp_file.write(uploaded_audio.getvalue())
                
                # Process audio with progress callback
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                def progress_callback(step, message):
                    """Update progress in Streamlit UI."""
                    progress_values = {1: 20, 2: 40, 3: 60, 4: 80, 5: 95}
                    progress_bar.progress(progress_values.get(step, 0))
                    status_text.text(f"Step {step}/5: {message}")
                
                results = st.session_state.piano_extractor.process_audio_to_piano_sheet(
                    audio_path=raw_audio_path,
                    output_dir=tmp_dir,
                    tempo=tempo,
                    max_duration=max_duration,
                    callback=progress_callback
                )
                
                progress_bar.progress(100)
                status_text.text("✓ Processing complete!")
                
                st.success(f"✓ Successfully extracted {results['notes_count']} piano notes!")
                
                # Display results in tabs
                result_tab1, result_tab2, result_tab3, result_tab4 = st.tabs([
                    "🎵 Extracted Piano Audio",
                    "📄 Sheet Music PDF",
                    "🎹 MIDI File",
                    "🔊 Synthesized Piano Audio"
                ])
                
                # Tab 1: Extracted Piano Audio
                with result_tab1:
                    st.subheader("🎵 Extracted Piano Audio")
                    st.markdown("This is the piano extracted from the original audio (vocals filtered out).")
                    
                    if os.path.exists(results['piano_audio']):
                        st.audio(results['piano_audio'], format='audio/wav')
                        
                        with open(results['piano_audio'], "rb") as audio_file:
                            st.download_button(
                                "⬇️ Download Extracted Piano Audio",
                                data=audio_file.read(),
                                file_name=f"{os.path.splitext(uploaded_audio.name)[0]}_piano.wav",
                                mime="audio/wav",
                                use_container_width=True,
                                key="download_piano_audio"
                            )
                    else:
                        st.error("❌ Extracted piano audio not found")
                
                # Tab 2: Sheet Music PDF
                with result_tab2:
                    st.subheader("📄 Piano Sheet Music PDF")
                    st.markdown("Download the sheet music PDF to view the piano notes.")
                    
                    if os.path.exists(results['pdf']):
                        with open(results['pdf'], "rb") as pdf_file:
                            pdf_bytes = pdf_file.read()
                            st.download_button(
                                "⬇️ Download Sheet Music PDF",
                                data=pdf_bytes,
                                file_name=f"{os.path.splitext(uploaded_audio.name)[0]}_sheet_music.pdf",
                                mime="application/pdf",
                                use_container_width=True,
                                key="download_sheet_music"
                            )
                        
                        st.info("💡 The PDF contains the extracted piano notes in sheet music format. "
                               "You can open it with any PDF viewer or music notation software.")
                    else:
                        st.error("❌ Sheet music PDF not found")
                
                # Tab 3: MIDI File
                with result_tab3:
                    st.subheader("🎹 MIDI File")
                    st.markdown("Download the MIDI file to use in music software or DAWs.")
                    
                    if os.path.exists(results['midi']):
                        with open(results['midi'], "rb") as midi_file:
                            midi_bytes = midi_file.read()
                            st.download_button(
                                "⬇️ Download MIDI File",
                                data=midi_bytes,
                                file_name=f"{os.path.splitext(uploaded_audio.name)[0]}_piano.mid",
                                mime="audio/midi",
                                use_container_width=True,
                                key="download_midi"
                            )
                        
                        st.info("💡 The MIDI file can be imported into music software like GarageBand, "
                               "Logic Pro, FL Studio, or any DAW for further editing.")
                    else:
                        st.error("❌ MIDI file not found")
                
                # Tab 4: Synthesized Piano Audio
                with result_tab4:
                    st.subheader("🔊 Synthesized Piano Audio")
                    st.markdown(
                        "This is the MIDI file synthesized back to audio. "
                        "**Compare this with the extracted piano audio to verify accuracy.**"
                    )
                    
                    if results.get('synthesized_audio') and os.path.exists(results['synthesized_audio']):
                        st.audio(results['synthesized_audio'], format='audio/wav')
                        
                        # Comparison section
                        st.divider()
                        st.subheader("🔍 Verification")
                        st.markdown(
                            "**Play both audio files above to verify:**\n"
                            "1. The extracted piano audio (Tab 1) - piano filtered from original\n"
                            "2. The synthesized audio (this tab) - MIDI converted back to audio\n\n"
                            "If they match closely, the extraction was successful! ✅"
                        )
                        
                        with open(results['synthesized_audio'], "rb") as synth_file:
                            st.download_button(
                                "⬇️ Download Synthesized Piano Audio",
                                data=synth_file.read(),
                                file_name=f"{os.path.splitext(uploaded_audio.name)[0]}_synthesized.wav",
                                mime="audio/wav",
                                use_container_width=True,
                                key="download_synthesized"
                            )
                    else:
                        st.info("💡 MIDI synthesis is optional and may require additional setup. "
                               "You can still use the MIDI file (Tab 3) in music software to generate audio.")
                        st.markdown("**Available outputs:**")
                        st.markdown("✅ Extracted Piano Audio (Tab 1)")
                        st.markdown("✅ Sheet Music PDF (Tab 2)")
                        st.markdown("✅ MIDI File (Tab 3)")
                
                # Store results in session state for cleanup later
                st.session_state.piano_extraction_results = results
                st.session_state.piano_extraction_tmp_dir = tmp_dir
                
            except Exception as e:
                st.error(f"❌ Processing failed: {e}")
                import traceback
                st.code(traceback.format_exc())
                if 'tmp_dir' in locals():
                    shutil.rmtree(tmp_dir, ignore_errors=True)
    else:
        st.info("👆 Upload a music file to begin piano extraction and sheet music generation.")
        
        # Instructions
        with st.expander("📖 How It Works"):
            st.markdown("""
            ### Workflow:
            1. **Upload MP3**: Upload a music file containing piano and vocals
            2. **Piano Extraction**: The system uses audio processing to isolate piano frequencies
            3. **Note Detection**: Extracts individual piano notes using pitch detection
            4. **MIDI Generation**: Converts notes to MIDI format
            5. **Sheet Music PDF**: Generates printable sheet music
            6. **Audio Synthesis**: Converts MIDI back to audio for verification
            
            ### Tips for Best Results:
            - **Clear audio**: Less background noise = better extraction
            - **Piano prominent**: Works best when piano is clearly audible
            - **Single tempo**: Music with consistent tempo works better
            - **File length**: Shorter files (under 3 minutes) process faster
            
            ### Output Files:
            - **Extracted Piano Audio**: Piano isolated from the original track
            - **Sheet Music PDF**: Printable piano notes
            - **MIDI File**: For use in music software
            - **Synthesized Audio**: MIDI converted to audio for verification
            """)

# YouTube Music Tab
with tab5:
    st.header("🎵 YouTube Music")
    st.markdown("Enter a YouTube link to download music, view details, get lyrics, and chat about the music using DeepSeek.")
    
    # YouTube Link Input
    youtube_url = st.text_input(
        "YouTube Link:",
        value="",
        placeholder="https://www.youtube.com/watch?v=...",
        key="youtube_music_url"
    )
    
    # Process YouTube Link
    if youtube_url and st.button("🔍 Process YouTube Link", use_container_width=True):
        with st.spinner("🎬 Processing YouTube link..."):
            try:
                from audio_transcription import AudioTranscriber
                import yt_dlp
                import tempfile
                
                # Extract video info
                ydl_opts_info = {
                    'quiet': True,
                    'no_warnings': True,
                }
                
                with yt_dlp.YoutubeDL(ydl_opts_info) as ydl:
                    info = ydl.extract_info(youtube_url, download=False)
                    
                    # Extract relevant info
                    video_info = {
                        'title': info.get('title', 'Unknown'),
                        'uploader': info.get('uploader', 'Unknown'),
                        'description': info.get('description', ''),
                        'duration': info.get('duration', 0),
                        'view_count': info.get('view_count', 0),
                        'upload_date': info.get('upload_date', ''),
                        'thumbnail': info.get('thumbnail', ''),
                        'webpage_url': info.get('webpage_url', '')
                    }
                    
                    st.session_state.youtube_video_info = video_info
                    
                    # Extract audio
                    temp_dir = tempfile.gettempdir()
                    audio_path = AudioTranscriber.extract_audio_from_youtube(youtube_url, output_dir=temp_dir)
                    
                    if audio_path:
                        st.session_state.youtube_audio_path = audio_path
                        st.success("✓ YouTube video processed successfully!")
                    else:
                        st.warning("⚠️ Audio extraction failed, but video info is available")
                
            except Exception as e:
                st.error(f"❌ Error processing YouTube link: {e}")
                st.session_state.youtube_video_info = None
                st.session_state.youtube_audio_path = None
    
    # Show options if video is processed
    if st.session_state.youtube_video_info:
        video_info = st.session_state.youtube_video_info
        
        st.divider()
        st.subheader("📋 Video Information")
        
        # Display video info
        col1, col2 = st.columns([2, 1])
        with col1:
            st.markdown(f"**Title:** {video_info.get('title', 'Unknown')}")
            st.markdown(f"**Channel:** {video_info.get('uploader', 'Unknown')}")
            if video_info.get('duration'):
                minutes = video_info['duration'] // 60
                seconds = video_info['duration'] % 60
                st.markdown(f"**Duration:** {minutes}:{seconds:02d}")
            if video_info.get('view_count'):
                st.markdown(f"**Views:** {video_info['view_count']:,}")
        with col2:
            if video_info.get('thumbnail'):
                st.image(video_info['thumbnail'], width=200)
        
        # Options Tabs
        option_tab1, option_tab2, option_tab3, option_tab4 = st.tabs([
            "⬇️ Download MP3", 
            "📊 Music Details", 
            "📝 Get Lyrics", 
            "💬 Chat About Music"
        ])
        
        # Tab 1: Download MP3
        with option_tab1:
            st.markdown("### ⬇️ Download Music as MP3")
            
            if st.session_state.youtube_audio_path and os.path.exists(st.session_state.youtube_audio_path):
                try:
                    with open(st.session_state.youtube_audio_path, "rb") as audio_file:
                        audio_data = audio_file.read()
                    
                    # Clean filename
                    safe_title = "".join(c for c in video_info.get('title', 'song') if c.isalnum() or c in (' ', '-', '_')).rstrip()
                    filename = f"{safe_title}.mp3"
                    
                    st.audio(st.session_state.youtube_audio_path)
                    st.download_button(
                        "⬇️ Download MP3",
                        data=audio_data,
                        file_name=filename,
                        mime="audio/mpeg",
                        use_container_width=True,
                        key="download_youtube_mp3"
                    )
                except Exception as e:
                    st.error(f"❌ Error reading audio file: {e}")
            else:
                st.info("💡 Click 'Process YouTube Link' to extract audio first")
        
        # Tab 2: Music Details
        with option_tab2:
            st.markdown("### 📊 Music Details")
            
            if st.button("🔍 Get Detailed Music Information", use_container_width=True):
                if st.session_state.music_chatbot_youtube:
                    # Extract song name and artist from title (simple parsing)
                    title = video_info.get('title', '')
                    # Try to parse "Song Name - Artist" or "Artist - Song Name"
                    song_name = title
                    artist_name = None
                    
                    if ' - ' in title:
                        parts = title.split(' - ', 1)
                        song_name = parts[0].strip()
                        artist_name = parts[1].strip()
                    elif ' by ' in title.lower():
                        parts = title.lower().split(' by ', 1)
                        song_name = parts[0].strip()
                        artist_name = parts[1].strip()
                    
                    with st.spinner("🔍 Fetching music information using DeepSeek..."):
                        music_info = st.session_state.music_chatbot_youtube.get_music_info(
                            song_name=song_name,
                            artist_name=artist_name,
                            video_info=video_info
                        )
                    
                    if music_info and music_info.get('information'):
                        st.markdown("### 📋 Comprehensive Music Information")
                        st.markdown(music_info['information'])
                    else:
                        st.error("❌ Failed to fetch music information")
                else:
                    st.error("❌ Music chatbot not initialized")
        
        # Tab 3: Get Lyrics
        with option_tab3:
            st.markdown("### 📝 Get Lyrics")
            
            # Allow manual input or use video title
            col1, col2 = st.columns(2)
            with col1:
                lyrics_song_name = st.text_input(
                    "Song Name:",
                    value=video_info.get('title', ''),
                    key="lyrics_song_input"
                )
            with col2:
                lyrics_artist_name = st.text_input(
                    "Artist (Optional):",
                    value="",
                    key="lyrics_artist_input"
                )
            
            if st.button("🎵 Get Lyrics", use_container_width=True):
                if st.session_state.music_chatbot_youtube:
                    with st.spinner("🎵 Fetching lyrics using DeepSeek..."):
                        lyrics = st.session_state.music_chatbot_youtube.get_lyrics(
                            song_name=lyrics_song_name,
                            artist_name=lyrics_artist_name if lyrics_artist_name else None
                        )
                    
                    if lyrics:
                        st.session_state.current_lyrics = lyrics
                        st.session_state.current_song_info = {
                            'song': lyrics_song_name,
                            'artist': lyrics_artist_name if lyrics_artist_name else None
                        }
                        st.success("✓ Lyrics fetched successfully!")
                        st.markdown("### 📝 Lyrics")
                        st.text_area("", lyrics, height=400, key="youtube_lyrics_display", disabled=True)
                        
                        # Download option
                        st.download_button(
                            "⬇️ Download Lyrics (TXT)",
                            data=lyrics,
                            file_name=f"lyrics_{lyrics_song_name.replace(' ', '_')}.txt",
                            mime="text/plain",
                            use_container_width=True,
                            key="download_youtube_lyrics"
                        )
                    else:
                        st.error("❌ Failed to fetch lyrics")
                else:
                    st.error("❌ Music chatbot not initialized")
        
        # Tab 4: Chat About Music
        with option_tab4:
            st.markdown("### 💬 Chat About Music")
            st.markdown("Ask questions about the song, artist, lyrics, or music in general using DeepSeek.")
            
            # Clear chat button
            if len(st.session_state.youtube_music_chat_history) > 0:
                if st.button("🗑️ Clear Chat", use_container_width=True):
                    st.session_state.youtube_music_chat_history = []
                    if st.session_state.music_chatbot_youtube:
                        st.session_state.music_chatbot_youtube.clear_history()
                    st.rerun()
            
            # Display chat history
            for chat in st.session_state.youtube_music_chat_history:
                if chat['role'] == 'user':
                    with st.chat_message("user"):
                        st.write(chat['content'])
                else:
                    with st.chat_message("assistant"):
                        st.write(chat['content'])
            
            # Chat input
            user_question = st.chat_input("Ask about the song, artist, lyrics, or music...")
            
            if user_question:
                if st.session_state.music_chatbot_youtube:
                    # Add user message to history
                    st.session_state.youtube_music_chat_history.append({
                        'role': 'user',
                        'content': user_question
                    })
                    
                    # Prepare song context
                    song_context = {
                        'song_name': video_info.get('title', ''),
                        'artist_name': video_info.get('uploader', ''),
                        'video_info': video_info
                    }
                    
                    # Get response
                    with st.spinner("🤔 Thinking..."):
                        response = st.session_state.music_chatbot_youtube.chat_about_music(
                            question=user_question,
                            song_context=song_context
                        )
                    
                    if response:
                        st.session_state.youtube_music_chat_history.append({
                            'role': 'assistant',
                            'content': response
                        })
                        st.rerun()
                    else:
                        st.error("❌ Failed to get response")
                else:
                    st.error("❌ Music chatbot not initialized")
            
            # Quick question buttons
            if len(st.session_state.youtube_music_chat_history) == 0:
                st.markdown("**💡 Try asking:**")
                quick_questions = [
                    "Show me the lyrics and information about this song",
                    "Tell me about the artist",
                    "What is the meaning of this song?",
                    "What genre is this music?",
                    "When was this song released?"
                ]
                
                for question in quick_questions:
                    if st.button(f"❓ {question}", key=f"quick_music_{hash(question)}", use_container_width=True):
                        if st.session_state.music_chatbot_youtube:
                            st.session_state.youtube_music_chat_history.append({
                                'role': 'user',
                                'content': question
                            })
                            
                            song_context = {
                                'song_name': video_info.get('title', ''),
                                'artist_name': video_info.get('uploader', ''),
                                'video_info': video_info
                            }
                            
                            with st.spinner("🤔 Thinking..."):
                                response = st.session_state.music_chatbot_youtube.chat_about_music(
                                    question=question,
                                    song_context=song_context
                                )
                            
                            if response:
                                st.session_state.youtube_music_chat_history.append({
                                    'role': 'assistant',
                                    'content': response
                                })
                                st.rerun()

# Footer
st.markdown("---")
st.markdown("""
    <div style='text-align: center; color: #666; padding: 1rem;'>
        <p>🎵 Smart Music Chatbot | Powered by OpenRouter & DeepSeek</p>
        <p>Enhanced with web search capabilities for comprehensive music knowledge</p>
    </div>
""", unsafe_allow_html=True)

