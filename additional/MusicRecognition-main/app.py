"""
Streamlit App for Music Recognition
CPU-compatible music recognition using AudD API
"""

import os
import streamlit as st
from dotenv import load_dotenv
from pathlib import Path

from music_recognition import (
    load_audio_bytes_to_wav_bytes,
    recognize_with_audd,
    get_spotify_metadata,
    extract_audio_features_from_wav_bytes,
    heuristic_mood_from_features,
    SingerAgent,
    create_singer_agent,
    MusicRAGChatbot,
    create_rag_chatbot,
)

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title='Music Recognition',
    page_icon='🎵',
    layout='centered'
)

# Create tabs for different features
tab1, tab2, tab3 = st.tabs(['🎵 Music Recognition', '🎤 Singer Agent', '💬 Music Chatbot'])

# ============================================================================
# TAB 1: Music Recognition (Original Features)
# ============================================================================
with tab1:
    st.title('🎵 Music Recognition')
    st.markdown('Upload an audio file to identify the song and get metadata')

    # Sidebar settings
    st.sidebar.header('⚙️ Settings')

    # API token input
    default_token = os.getenv('AUDD_API_TOKEN', '')
    audd_token = st.sidebar.text_input(
        'AudD API Token',
        value=default_token,
        type='password',
        help='Enter your AudD API token or set AUDD_API_TOKEN in .env file'
    )

    # File uploader
    uploaded_file = st.file_uploader(
        'Upload audio file',
        type=['mp3', 'wav', 'm4a', 'ogg', 'flac'],
        help='Supported formats: MP3, WAV, M4A, OGG, FLAC'
    )

    if uploaded_file:
        # Display uploaded audio
        st.audio(uploaded_file)
        
        # Read audio bytes first
        raw_bytes = uploaded_file.read()
        
        # Show file info
        file_size_mb = len(raw_bytes) / (1024 * 1024)
        st.caption(f'📁 Original file size: {file_size_mb:.2f} MB')
        
        with st.spinner('Processing audio...'):
            try:
                # Convert to WAV
                wav_bytes = load_audio_bytes_to_wav_bytes(raw_bytes)
                wav_size_mb = len(wav_bytes) / (1024 * 1024)
                st.success(f'✅ Audio converted successfully! (WAV size: {wav_size_mb:.2f} MB)')
                
                # Recognition section
                st.subheader('🔍 Recognition Results')
                
                if not audd_token:
                    st.warning('⚠️ Please enter your AudD API token to use recognition')
                else:
                    # Recognize with AudD
                    with st.spinner('Identifying song... (this may take 10-60 seconds depending on file size)'):
                        recognition_result = recognize_with_audd(wav_bytes, api_token=audd_token)
                    
                    # Check for errors in response
                    if recognition_result.get('status') == 'error':
                        # This is a valid API response (not a connection error)
                        error_data = recognition_result.get('error', {})
                        error_code = error_data.get('error_code', 'Unknown')
                        error_msg = error_data.get('error_message', 'Unknown error')
                        
                        if error_code == 300:
                            st.warning(f'⚠️ Audio not recognized: {error_msg}')
                            st.info('💡 **Tips:**\n'
                                   '- Try a different audio clip (2-12 seconds is recommended)\n'
                                   '- Ensure the audio quality is good\n'
                                   '- Make sure the file contains actual music/audio, not silence')
                        else:
                            st.error(f'❌ AudD API error (code {error_code}): {error_msg}')
                    elif 'error' in recognition_result:
                        # This is a connection/request error
                        error_msg = recognition_result["error"]
                        st.error(f'❌ Recognition error: {error_msg}')
                        
                        # Show debug info in expander
                        with st.expander('🔍 Debug Information'):
                            st.write('**Error Details:**')
                            st.code(error_msg, language='text')
                            st.write('**File Info:**')
                            st.write(f'- Original size: {file_size_mb:.2f} MB')
                            st.write(f'- WAV size: {wav_size_mb:.2f} MB')
                            st.write(f'- WAV bytes: {len(wav_bytes):,} bytes')
                        
                        # Provide helpful suggestions based on error type
                        if 'timeout' in error_msg.lower() or 'timed out' in error_msg.lower():
                            st.info('💡 **Tips to fix timeout:**\n'
                                   '- Try using a shorter audio clip (10-30 seconds is usually enough)\n'
                                   '- Check your internet connection\n'
                                   '- The file may be too large - try compressing or trimming it')
                        elif 'connection' in error_msg.lower():
                            st.info('💡 **Connection issues:**\n'
                                   '- The error details above show the actual issue\n'
                                   '- Check if your firewall/proxy is blocking the request\n'
                                   '- Verify your internet connection and API token\n'
                                   '- The AudD API might be temporarily unavailable')
                        elif 'too large' in error_msg.lower():
                            st.info('💡 **File size issue:**\n'
                                   '- AudD has a 10MB limit\n'
                                   '- Try using a shorter audio clip\n'
                                   '- The app will automatically trim long files, but very large files may still fail')
                        elif 'http' in error_msg.lower() or 'status' in error_msg.lower():
                            st.info('💡 **HTTP Error:**\n'
                                   '- Check the error code above\n'
                                   '- 401/403: API token might be invalid\n'
                                   '- 429: Rate limit exceeded, wait a moment\n'
                                   '- 500: Server error, try again later')
                    elif recognition_result.get('status') == 'success' and recognition_result.get('result'):
                        # Successful recognition!
                        result = recognition_result['result']
                        
                        # Display recognition results
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.metric('🎵 Title', result.get('title', 'Unknown'))
                        with col2:
                            st.metric('👤 Artist', result.get('artist', 'Unknown'))
                        
                        # Additional info
                        if result.get('album'):
                            st.write(f'**Album:** {result["album"]}')
                        if result.get('release_date'):
                            st.write(f'**Release Date:** {result["release_date"]}')
                        if result.get('label'):
                            st.write(f'**Label:** {result["label"]}')
                        
                        # Spotify links
                        if result.get('spotify'):
                            spotify_data = result['spotify']
                            if isinstance(spotify_data, dict):
                                spotify_url = spotify_data.get('external_urls', {}).get('spotify')
                                if spotify_url:
                                    st.markdown(f'🔗 [Open on Spotify]({spotify_url})')
                        
                        # Apple Music links
                        if result.get('apple_music'):
                            apple_data = result['apple_music']
                            if isinstance(apple_data, dict):
                                apple_url = apple_data.get('url')
                                if apple_url:
                                    st.markdown(f'🍎 [Open on Apple Music]({apple_url})')
                        
                        # Fetch additional Spotify metadata
                        title = result.get('title')
                        artist = result.get('artist')
                        
                        if title and artist:
                            st.subheader('📊 Additional Metadata')
                            with st.spinner('Fetching Spotify metadata...'):
                                spotify_meta = get_spotify_metadata(track_name=title, artist=artist)
                            
                            if 'error' not in spotify_meta and spotify_meta:
                                st.json(spotify_meta)
                                
                                # Preview audio if available
                                if spotify_meta.get('preview_url'):
                                    st.audio(spotify_meta['preview_url'])
                                    st.caption('30-second preview from Spotify')
                            elif 'error' in spotify_meta:
                                st.info(f'Spotify metadata: {spotify_meta["error"]}')
                        
                        # Display raw JSON
                        with st.expander('📋 Raw Recognition Data'):
                            st.json(recognition_result)
                    else:
                        st.info('ℹ️ No match found. Try a different audio file or check the audio quality.')
                
                # Audio features section
                st.subheader('🎚️ Audio Features & Mood')
                
                with st.spinner('Extracting audio features...'):
                    features = extract_audio_features_from_wav_bytes(wav_bytes)
                
                if 'error' not in features:
                    # Mood classification
                    mood = heuristic_mood_from_features(features)
                    mood_emoji = {
                        'energetic': '⚡',
                        'happy': '😊',
                        'calm': '😌',
                        'unknown': '❓'
                    }
                    st.metric('Mood', f"{mood_emoji.get(mood, '')} {mood.capitalize()}")
                    
                    # Display features
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric('MFCC Features', len(features.get('mfcc_mean', [])))
                    with col2:
                        st.metric('Chroma Features', len(features.get('chroma_mean', [])))
                    with col3:
                        st.metric('Zero Crossing Rate', f"{features.get('zcr_mean', 0):.4f}")
                    
                    # Detailed features
                    with st.expander('📊 Detailed Features'):
                        st.json(features)
                else:
                    st.error(f'Feature extraction error: {features["error"]}')
            
            except RuntimeError as e:
                # Handle backend errors with helpful message
                error_msg = str(e)
                st.error(f'❌ {error_msg}')
                if 'No audio backend' in error_msg or 'ffmpeg' in error_msg.lower():
                    st.info('💡 **Tip:** WAV files work without any additional setup. Try converting your audio file to WAV format first.')
                    st.markdown("""
                    **To install ffmpeg on Windows:**
                    1. Download from https://ffmpeg.org/download.html
                    2. Extract and add to PATH
                    3. Or use: `winget install ffmpeg`
                    """)
            except Exception as e:
                st.error(f'❌ Error processing audio: {str(e)}')
                st.exception(e)

    else:
        st.info('👆 Please upload an audio file to get started')
        st.markdown("""
        ### How to use:
        1. Enter your AudD API token in the sidebar (or set it in `.env` file)
        2. Upload an audio file (MP3, WAV, M4A, OGG, or FLAC)
        3. Wait for recognition and analysis results
        
        ### Features:
        - 🎵 Song identification using AudD API
        - 📊 Audio feature extraction (MFCC, Chroma, Zero Crossing Rate)
        - 😊 Mood classification
        - 🔗 Links to Spotify and Apple Music
        - 📈 Additional metadata from Spotify
        """)

# ============================================================================
# TAB 2: Singer Agent (New Feature)
# ============================================================================
with tab2:
    st.title('🎤 Singer Agent')
    st.markdown('Convert text/lyrics to singing audio with customizable voice styles')
    
    # Initialize singer agent in session state
    if 'singer_agent' not in st.session_state:
        output_dir = Path("output")
        output_dir.mkdir(exist_ok=True)
        try:
            st.session_state.singer_agent = create_singer_agent(
                output_dir=str(output_dir),
                voice_style="default"
            )
        except ImportError as e:
            st.error(f'❌ {str(e)}')
            st.stop()
    
    # Voice style selection
    available_styles = st.session_state.singer_agent.list_voice_styles()
    selected_style = st.selectbox(
        '🎭 Voice Style',
        available_styles,
        index=available_styles.index(st.session_state.singer_agent.voice_style),
        help='Choose a voice style for the singing'
    )
    st.session_state.singer_agent.set_voice_style(selected_style)
    
    # Lyrics input
    st.subheader('📝 Enter Lyrics')
    lyrics = st.text_area(
        'Lyrics to sing',
        height=200,
        placeholder='Enter your lyrics here...\n\nExample:\nIn the morning light\nI see your face so bright\nTogether we\'ll make it through\nJust me and you',
        help='Type or paste the lyrics you want to convert to singing audio'
    )
    
    # Generate button
    if st.button('🎵 Generate Singing Audio', type='primary', use_container_width=True):
        if not lyrics or not lyrics.strip():
            st.warning('⚠️ Please enter some lyrics to sing')
        else:
            with st.spinner('🎤 Generating singing audio... (this may take a few seconds)'):
                try:
                    audio_path = st.session_state.singer_agent.sing(
                        lyrics=lyrics.strip(),
                        voice_style=selected_style
                    )
                    
                    st.success('✅ Singing audio generated successfully!')
                    
                    # Display audio player
                    st.subheader('🎧 Generated Audio')
                    st.audio(audio_path)
                    
                    # Download button
                    with open(audio_path, 'rb') as audio_file:
                        audio_bytes = audio_file.read()
                        st.download_button(
                            label='📥 Download Audio',
                            data=audio_bytes,
                            file_name=Path(audio_path).name,
                            mime='audio/wav',
                            use_container_width=True
                        )
                    
                    st.info(f'💾 Audio saved to: `{audio_path}`')
                    
                except Exception as e:
                    st.error(f'❌ Error generating audio: {str(e)}')
                    st.exception(e)
    
    # Info section
    with st.expander('ℹ️ About Singer Agent'):
        st.markdown("""
        ### How it works:
        - Uses **ElevenLabs API** for high-quality text-to-speech with natural singing voices
        - Generates background music to accompany the vocals
        - Supports multiple voice styles: pop, rock, jazz, classical, rap, country, R&B
        
        ### Voice Styles:
        - **Pop**: Upbeat, clear, melodic
        - **Rock**: Powerful, energetic, strong
        - **Jazz**: Smooth, soulful, expressive
        - **Classical**: Elegant, refined, operatic
        - **Rap**: Rhythmic, fast-paced, spoken
        - **Country**: Twangy, warm, storytelling
        - **R&B**: Smooth, soulful, emotional
        
        ### Requirements:
        - Internet connection (for ElevenLabs API)
        - No GPU required - runs entirely on CPU
        - Fast generation (typically 3-10 seconds depending on lyrics length)
        """)

# ============================================================================
# TAB 3: Music RAG Chatbot (New Feature)
# ============================================================================
with tab3:
    st.title('💬 Music Chatbot')
    st.markdown('Ask questions about music theory, practice, and more! Powered by RAG (Retrieval Augmented Generation)')
    
    # Initialize RAG chatbot in session state
    if 'rag_chatbot' not in st.session_state:
        try:
            with st.spinner('🔄 Initializing RAG chatbot... (this may take a minute on first run)'):
                st.session_state.rag_chatbot = create_rag_chatbot(
                    pdfs_dir="music_recognition/pdfs",
                    vector_db_path="music_recognition/vector_db"
                )
            st.success('✅ RAG chatbot ready!')
        except ImportError as e:
            st.error(f'❌ Missing dependency: {str(e)}')
            st.info('💡 Please install required packages: `pip install PyPDF2 sentence-transformers faiss-cpu transformers torch`')
            st.stop()
        except ValueError as e:
            st.error(f'❌ Configuration error: {str(e)}')
            st.info('💡 This is a free solution - no API keys needed! Just ensure all dependencies are installed.')
            st.stop()
        except RuntimeError as e:
            st.error(f'❌ Model loading error: {str(e)}')
            st.info('💡 Please ensure transformers and torch are installed: `pip install transformers torch`')
            st.stop()
        except Exception as e:
            st.error(f'❌ Error initializing chatbot: {str(e)}')
            st.exception(e)
            st.stop()
    
    # Chat interface
    st.subheader('💭 Chat with Music Knowledge Base')
    
    # Initialize chat history
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    
    # Display chat history
    chat_container = st.container()
    with chat_container:
        for i, (role, message) in enumerate(st.session_state.chat_history):
            if role == 'user':
                with st.chat_message("user"):
                    st.write(message)
            else:
                with st.chat_message("assistant"):
                    # Display message (handle both string and dict formats)
                    if isinstance(message, dict) and 'answer' in message:
                        st.write(message['answer'])
                        # Show sources if available
                        if message.get('sources'):
                            with st.expander('📚 Sources'):
                                for source in message['sources']:
                                    st.write(f"• {source}")
                        # Show retrieved chunks if available
                        if message.get('chunks'):
                            with st.expander('🔍 Retrieved Context'):
                                for j, chunk in enumerate(message['chunks'], 1):
                                    st.markdown(f"**Chunk {j}** (from {chunk['source']}, similarity: {chunk['similarity']})")
                                    st.text(chunk['text'])
                    else:
                        st.write(message)
    
    # User input
    user_question = st.chat_input("Ask a question about music...")
    
    if user_question:
        # Add user message to history
        st.session_state.chat_history.append(('user', user_question))
        
        # Get response from RAG chatbot
        with st.spinner('🤔 Thinking...'):
            try:
                result = st.session_state.rag_chatbot.query(user_question, top_k=3)
                
                # Format response
                response_text = result['answer']
                if result['sources']:
                    response_text += f"\n\n📚 *Sources: {', '.join(result['sources'])}*"
                
                # Add assistant response to history
                st.session_state.chat_history.append(('assistant', {
                    'answer': result['answer'],
                    'sources': result['sources'],
                    'chunks': result['chunks']
                }))
                
                # Display response
                with st.chat_message("assistant"):
                    st.write(result['answer'])
                    
                    # Show sources
                    if result['sources']:
                        with st.expander('📚 Sources'):
                            for source in result['sources']:
                                st.write(f"• {source}")
                    
                    # Show retrieved chunks (optional, in expander)
                    if result['chunks']:
                        with st.expander('🔍 Retrieved Context'):
                            for i, chunk in enumerate(result['chunks'], 1):
                                st.markdown(f"**Chunk {i}** (from {chunk['source']}, similarity: {chunk['similarity']})")
                                st.text(chunk['text'])
                
                # Rerun to update chat display
                st.rerun()
                
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                st.session_state.chat_history.append(('assistant', error_msg))
                st.error(error_msg)
                st.exception(e)
                st.rerun()
    
    # Sidebar controls
    with st.sidebar:
        st.header('⚙️ Chatbot Settings')
        
        # Rebuild vector database button
        if st.button('🔄 Rebuild Vector Database', help='Rebuild the vector database from PDFs'):
            with st.spinner('Rebuilding vector database... (this may take a few minutes)'):
                try:
                    st.session_state.rag_chatbot.rebuild_vector_db()
                    st.success('✅ Vector database rebuilt successfully!')
                except Exception as e:
                    st.error(f'❌ Error rebuilding: {str(e)}')
        
        # Info about the chatbot
        with st.expander('ℹ️ About Music Chatbot'):
            st.markdown("""
            ### How it works:
            - **RAG Pipeline**: Retrieval Augmented Generation
            - **Chunking**: PDFs are split into manageable text chunks
            - **Embedding**: Text chunks are converted to vector embeddings
            - **Vector Database**: Embeddings stored in FAISS for fast retrieval
            - **Retrieval**: Relevant chunks retrieved based on your question
            - **LLM**: Free local Hugging Face model generates answers (no API key needed!)
            
            ### Knowledge Base:
            The chatbot uses PDF documents from the `pdfs` folder:
            - Music theory guides
            - Music practice materials
            - Music psychology and science
            
            ### Requirements:
            - **100% FREE** - No API keys needed!
            - **Local Processing** - Runs entirely on your machine
            - First run downloads the model (one-time, ~500MB)
            - First run builds vector database (takes a few minutes)
            - Subsequent runs are fast (model and database cached)
            
            ### Tips:
            - Ask specific questions for better results
            - Questions about music theory, practice, and concepts work best
            - The chatbot uses context from the PDF documents
            - Model runs locally - completely free and private!
            """)

