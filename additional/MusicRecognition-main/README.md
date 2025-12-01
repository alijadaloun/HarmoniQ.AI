# Music Recognition

A comprehensive CPU-compatible music application featuring song recognition, text-to-singing conversion, and an AI-powered music chatbot. Built with Streamlit for an intuitive web interface.

## Features

### 🎵 Music Recognition
- **Song Recognition**: Identify songs from audio files using AudD API
- **Audio Analysis**: Extract audio features (MFCC, Chroma, Zero Crossing Rate)
- **Mood Classification**: Simple heuristic mood detection
- **Metadata**: Get Spotify and Apple Music links with additional track information

### 🎤 Singer Agent
- **Text-to-Singing**: Convert lyrics to natural-sounding singing audio using ElevenLabs API
- **Voice Styles**: Multiple voice styles (pop, rock, jazz, classical, rap, country, R&B)
- **Background Music**: Automatically generates background music to accompany vocals
- **High Quality**: Professional-grade audio output

### 💬 Music RAG Chatbot
- **AI-Powered Q&A**: Ask questions about music theory, practice, and concepts
- **Knowledge Base**: Built from PDF documents on music theory and practice
- **100% Free**: Uses local Hugging Face models - no API keys required
- **Context-Aware**: Retrieval Augmented Generation (RAG) for accurate, sourced answers

### 💻 Technical
- **CPU Compatible**: No GPU required, works on any machine
- **Cross-Platform**: Works on Windows, Linux, and Mac
- **Easy Setup**: Simple installation and configuration

## Setup

### 1. Create and activate virtual environment

**Windows:**

The virtual environment is already created. You have two options:

**Option A: Activate (if execution policy allows):**
```bash
venv\Scripts\activate
```

**Option B: Use venv Python directly (no activation needed):**
If you get an execution policy error, you can use the venv's Python directly without activating:
```bash
# Install packages
venv\Scripts\python.exe -m pip install -r requirements.txt

# Run the app
venv\Scripts\python.exe -m streamlit run app.py
```

**Option C: Bypass execution policy (one-time, run PowerShell as Admin):**
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```
Then you can use `venv\Scripts\activate` normally.

**Linux/Mac:**
```bash
python -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure API keys

Edit the `.env` file with your API keys:

```
AUDD_API_TOKEN=your_audd_token_here
SPOTIPY_CLIENT_ID=your_spotify_client_id
SPOTIPY_CLIENT_SECRET=your_spotify_client_secret
```

Or set them in the Streamlit app sidebar.

**Note:** The Singer Agent requires an ElevenLabs API key. The RAG Chatbot works completely free without any API keys.

## Usage

### Run Streamlit App

```bash
streamlit run app.py
```

Or with venv (Windows):
```bash
venv\Scripts\python.exe -m streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`

The application features three main tabs:
1. **🎵 Music Recognition**: Upload audio files to identify songs and analyze features
2. **🎤 Singer Agent**: Convert text/lyrics to singing audio with customizable voice styles
3. **💬 Music Chatbot**: Ask questions about music theory and practice

### Use as Python Module

#### Music Recognition
```python
from music_recognition import (
    load_audio_bytes_to_wav_bytes,
    recognize_with_audd,
    get_spotify_metadata,
    extract_audio_features_from_wav_bytes,
    heuristic_mood_from_features,
)

# Load and convert audio
with open('song.mp3', 'rb') as f:
    audio_bytes = f.read()
wav_bytes = load_audio_bytes_to_wav_bytes(audio_bytes)

# Recognize song
result = recognize_with_audd(wav_bytes, api_token='your_token')
print(result)

# Extract features
features = extract_audio_features_from_wav_bytes(wav_bytes)
mood = heuristic_mood_from_features(features)
print(f"Mood: {mood}")
```

#### Singer Agent
```python
from music_recognition import create_singer_agent

# Create singer agent
agent = create_singer_agent(
    output_dir="output",
    voice_style="pop"  # Options: pop, rock, jazz, classical, rap, country, rnb
)

# Generate singing audio
audio_path = agent.sing(
    lyrics="In the morning light, I see your face so bright",
    voice_style="pop"
)
print(f"Audio saved to: {audio_path}")
```

#### RAG Chatbot
```python
from music_recognition import create_rag_chatbot

# Create chatbot
chatbot = create_rag_chatbot(
    pdfs_dir="music_recognition/pdfs",
    vector_db_path="music_recognition/vector_db"
)

# Ask a question
result = chatbot.query("What is a major scale?", top_k=3)
print(result['answer'])
print(f"Sources: {result['sources']}")
```

## Project Structure

```
MusicRecognition/
├── venv/                      # Virtual environment
├── music_recognition/         # Main package
│   ├── __init__.py
│   ├── audio_utils.py          # Audio preprocessing
│   ├── recognizer.py           # AudD recognition
│   ├── spotify_metadata.py     # Spotify API integration
│   ├── audio_features.py       # Feature extraction & mood
│   ├── singer_agent.py         # ElevenLabs text-to-singing
│   ├── rag_chatbot.py          # RAG chatbot implementation
│   ├── pdfs/                   # PDF documents for chatbot knowledge base
│   └── vector_db/              # Vector database for RAG (auto-generated)
├── output/                     # Generated audio files (auto-created)
├── app.py                      # Streamlit application
├── requirements.txt            # Python dependencies
├── .env                        # API keys (create manually)
└── README.md                   # This file
```

## API Keys

### Required API Keys

#### AudD API (Required for Music Recognition)
- Get your free API token at: https://audd.io/
- Free tier includes limited requests per month
- Required for song recognition feature

#### ElevenLabs API (Required for Singer Agent)
- Sign up at: https://elevenlabs.io/
- Get your API key from the dashboard
- Required for text-to-singing conversion
- Free tier available with limited usage

### Optional API Keys

#### Spotify API (Optional - for enhanced metadata)
- Create an app at: https://developer.spotify.com/dashboard
- Get Client ID and Client Secret
- Used for fetching additional track metadata and previews
- Not required - app works without it

## Dependencies

### Core Dependencies
- `streamlit`: Web interface framework
- `requests`: HTTP requests to APIs
- `python-dotenv`: Environment variable management
- `numpy`: Numerical operations
- `scipy`: Signal processing and feature extraction

### Music Recognition
- `librosa`: Audio analysis and feature extraction
- `soundfile`: Audio file I/O
- `pydub`: Audio manipulation
- `audioop-lts`: Audio operations
- `spotipy`: Spotify API client (optional)

### Singer Agent
- `elevenlabs`: ElevenLabs API client for text-to-speech
- `edge-tts`: Alternative TTS (fallback)
- `aiohttp`: Async HTTP client

### RAG Chatbot
- `PyPDF2`: PDF document parsing
- `sentence-transformers`: Text embeddings
- `faiss-cpu`: Vector similarity search
- `transformers`: Hugging Face transformers library
- `torch`: PyTorch for model inference

**Note:** All dependencies are CPU-compatible. No GPU required.

**Note:** 
- **WAV files** work out of the box (no additional setup needed)
- **MP3, M4A, OGG, FLAC** require `ffmpeg` to be installed on your system

### Installing FFmpeg (for MP3/M4A/OGG support)

**Windows:**
1. Download from https://ffmpeg.org/download.html (or use `winget install ffmpeg`)
2. Extract and add `ffmpeg.exe` to your PATH environment variable
3. Verify: `ffmpeg -version` in command prompt

**Alternative:** Convert audio files to WAV format first (no ffmpeg needed)

## Features Details

### Music Recognition Tab
- Upload audio files (MP3, WAV, M4A, OGG, FLAC)
- Automatic audio format conversion
- Real-time song identification via AudD API
- Audio feature extraction (MFCC, Chroma, Zero Crossing Rate)
- Mood classification based on audio features
- Direct links to Spotify and Apple Music
- Additional metadata from Spotify API

### Singer Agent Tab
- Convert any text/lyrics to singing audio
- Multiple voice styles: pop, rock, jazz, classical, rap, country, R&B
- Automatic background music generation
- High-quality audio output (WAV format)
- Download generated audio files
- Fast generation (typically 3-10 seconds)

### Music Chatbot Tab
- Ask questions about music theory, practice, and concepts
- Powered by RAG (Retrieval Augmented Generation)
- Knowledge base from PDF documents
- 100% free - uses local Hugging Face models
- No API keys required
- First run downloads model (~500MB, one-time)
- Vector database auto-built on first run
- Sources and context provided with answers

## Technical Notes

- **CPU-Compatible**: All processing runs on CPU - no GPU required
- **Audio Processing**: Uses librosa for CPU-based audio analysis
- **Mood Classification**: Simple heuristic-based mood detection
- **RAG Chatbot**: Uses local models for privacy and cost-effectiveness
- **Vector Database**: FAISS for fast similarity search
- **Model Caching**: Models and vector database are cached after first run

## Troubleshooting

### Audio Format Issues
- **WAV files** work out of the box (no additional setup needed)
- **MP3, M4A, OGG, FLAC** require `ffmpeg` to be installed on your system
- **Installing FFmpeg (Windows)**: Download from https://ffmpeg.org/download.html or use `winget install ffmpeg`
- **Alternative**: Convert audio files to WAV format first (no ffmpeg needed)

### RAG Chatbot First Run
- First run downloads the language model (~500MB) - this is a one-time download
- First run builds the vector database from PDFs (takes a few minutes)
- Subsequent runs are fast as everything is cached
- Ensure you have internet connection for the first run

### API Issues
- Check your API tokens in `.env` file or Streamlit sidebar
- Verify internet connection for API-dependent features
- AudD API has rate limits on free tier
- ElevenLabs API has usage limits on free tier

## License

This project is for educational purposes.

