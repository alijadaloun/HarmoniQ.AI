"""
Audio preprocessing utilities
Converts various audio formats to WAV bytes using librosa/soundfile (like original notebook)
CPU-compatible, Python 3.13 compatible - works without ffmpeg
"""

import io
import tempfile
import os
import numpy as np
import soundfile as sf

# Try to import librosa (primary method)
try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

# Try pydub as fallback (requires ffmpeg on Windows)
try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False


def load_audio_bytes_to_wav_bytes(audio_bytes: bytes, target_sr: int = 44100) -> bytes:
    """
    Convert any uploaded audio bytes into WAV bytes at target sample rate.
    Uses librosa/soundfile (primary) or pydub (fallback) - same approach as original notebook.
    Works with MP3, WAV, M4A, OGG, etc.
    
    Args:
        audio_bytes: Raw audio bytes from uploaded file
        target_sr: Target sample rate (default: 44100)
    
    Returns:
        WAV format bytes at target sample rate
    """
    # Method 1: Try librosa + soundfile (works without ffmpeg, same as notebook)
    if LIBROSA_AVAILABLE:
        try:
            # Write bytes to temp file (librosa needs a file path for some formats)
            with tempfile.NamedTemporaryFile(delete=False, suffix='.tmp') as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name
            
            try:
                # Load audio with librosa (handles resampling and mono conversion)
                data, sr = librosa.load(tmp_path, sr=target_sr, mono=True)
                
                # Convert to WAV bytes using soundfile
                buf = io.BytesIO()
                sf.write(buf, data, target_sr, format='WAV')
                wav_bytes = buf.getvalue()
                return wav_bytes
            finally:
                # Clean up temp file
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
        except Exception as e:
            # If librosa fails, try pydub fallback
            if PYDUB_AVAILABLE:
                pass  # Will try pydub below
            else:
                raise RuntimeError(f"Audio conversion failed with librosa: {e}. Install librosa or ffmpeg for pydub.")
    
    # Method 2: Fallback to pydub (requires ffmpeg on Windows)
    if PYDUB_AVAILABLE:
        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
            audio = audio.set_frame_rate(target_sr).set_channels(1)
            buf = io.BytesIO()
            audio.export(buf, format='wav')
            return buf.getvalue()
        except FileNotFoundError:
            raise RuntimeError(
                "ffmpeg not found. Please install ffmpeg:\n"
                "Windows: Download from https://ffmpeg.org/download.html or use: winget install ffmpeg\n"
                "Or install librosa: pip install librosa soundfile"
            )
        except Exception as e:
            raise RuntimeError(f"Audio conversion failed: {e}")
    
    # If neither method is available
    raise RuntimeError(
        "No audio conversion library available. Please install:\n"
        "pip install librosa soundfile\n"
        "Or: pip install pydub (requires ffmpeg)"
    )


def save_wav_bytes(path: str, wav_bytes: bytes):
    """Save WAV bytes to a file."""
    with open(path, 'wb') as f:
        f.write(wav_bytes)

