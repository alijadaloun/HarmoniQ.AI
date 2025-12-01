"""
Song recognition using AudD API
"""

import os
import io
import requests
from typing import Dict, Any
import time

# AudD API endpoints
AUDD_RECOGNIZE_URL = 'https://api.audd.io/'
AUDD_RECOGNIZE_URL_ALTERNATIVE = 'https://api.audd.io/recognize'

# Maximum file size for AudD (10MB limit)
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB in bytes


def _trim_audio_if_needed(wav_bytes: bytes, max_duration_seconds: int = 30) -> bytes:
    """
    Trim audio to first N seconds if needed to reduce file size.
    AudD typically only needs the first 10-30 seconds for recognition.
    """
    try:
        import soundfile as sf
        import numpy as np
        
        # Read audio
        data, sr = sf.read(io.BytesIO(wav_bytes))
        
        # Calculate max samples
        max_samples = max_duration_seconds * sr
        
        # Trim if too long
        if len(data) > max_samples:
            data = data[:max_samples]
        
        # Convert back to WAV bytes
        buf = io.BytesIO()
        sf.write(buf, data, sr, format='WAV')
        return buf.getvalue()
    except Exception:
        # If trimming fails, return original
        return wav_bytes


def recognize_with_audd(wav_bytes: bytes, api_token: str = None, max_retries: int = 2) -> Dict[str, Any]:
    """
    Send wav bytes to AudD and return parsed result (or empty dict on failure).
    Matches the working implementation from the notebook.
    
    Args:
        wav_bytes: WAV format audio bytes
        api_token: AudD API token (if None, uses AUDD_API_TOKEN env var)
        max_retries: Maximum number of retry attempts (default: 2)
    
    Returns:
        Dictionary with recognition results or error message
    """
    token = api_token or os.getenv('AUDD_API_TOKEN')
    if not token:
        return {'error': 'AUDD_API_TOKEN not set in environment or provided as parameter'}
    
    # Check file size and trim if necessary
    if len(wav_bytes) > MAX_FILE_SIZE:
        # Try to trim to first 30 seconds (usually enough for recognition)
        wav_bytes = _trim_audio_if_needed(wav_bytes, max_duration_seconds=30)
        
        # If still too large, trim more aggressively
        if len(wav_bytes) > MAX_FILE_SIZE:
            wav_bytes = _trim_audio_if_needed(wav_bytes, max_duration_seconds=10)
        
        # If still too large, return error
        if len(wav_bytes) > MAX_FILE_SIZE:
            return {'error': f'Audio file too large ({len(wav_bytes) / 1024 / 1024:.1f}MB). Maximum size is 10MB. Please use a shorter audio clip.'}
    
    # Prepare request - matching notebook implementation
    files = {'file': ('audio.wav', wav_bytes, 'audio/wav')}
    data = {
        'api_token': token,
        'return': 'timecode,apple_music,spotify'
    }
    
    # Retry logic with simple timeout (matching notebook)
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            # Use simple timeout like notebook (single value, not tuple)
            # Notebook used timeout=30, but we'll use a longer timeout for larger files
            file_size_mb = len(wav_bytes) / (1024 * 1024)
            if file_size_mb > 5:
                timeout_seconds = 120  # 2 minutes for very large files
            elif file_size_mb > 2:
                timeout_seconds = 90   # 90 seconds for medium files
            else:
                timeout_seconds = 60  # 60 seconds for small files (longer than notebook's 30 for safety)
            
            # Simple request matching notebook implementation
            resp = requests.post(
                AUDD_RECOGNIZE_URL,
                data=data,
                files=files,
                timeout=timeout_seconds  # Single timeout value like notebook
            )
            
            # Try to parse JSON response (matching notebook approach)
            try:
                result = resp.json()
            except Exception as e:
                # If JSON parsing fails, return error like notebook
                return {'error': f'Invalid response from AudD: {e}'}
            
            # Return the result directly (matching notebook)
            return result
            
        except requests.exceptions.Timeout as e:
            last_error = f'Request timed out after {timeout_seconds}s. The audio file might be too large or the server is slow.'
            if attempt < max_retries:
                time.sleep(2)  # Wait before retry
                continue
                
        except requests.exceptions.ConnectionError as e:
            # More detailed connection error info
            error_details = str(e)
            if hasattr(e, 'args') and e.args:
                error_details = str(e.args[0]) if e.args else str(e)
            
            # Check if it's actually a connection issue or something else
            if 'timeout' in error_details.lower() or 'timed out' in error_details.lower():
                last_error = f'Connection timeout: {error_details}'
            elif 'refused' in error_details.lower() or 'reset' in error_details.lower():
                last_error = f'Connection refused: {error_details}. Check firewall/proxy settings.'
            else:
                last_error = f'Connection error: {error_details}'
            
            if attempt < max_retries:
                time.sleep(2)
                continue
                
        except requests.exceptions.HTTPError as e:
            # HTTP errors (4xx, 5xx)
            status_code = e.response.status_code if hasattr(e, 'response') and e.response else 'Unknown'
            last_error = f'HTTP error {status_code}: {str(e)}'
            if attempt < max_retries:
                time.sleep(2)
                continue
                
        except requests.exceptions.RequestException as e:
            # Other request exceptions
            error_type = type(e).__name__
            last_error = f'Request failed ({error_type}): {str(e)}'
            if attempt < max_retries:
                time.sleep(2)
                continue
                
        except Exception as e:
            # Catch-all for unexpected errors (matching notebook's simple approach)
            error_type = type(e).__name__
            last_error = f'Unexpected error ({error_type}): {str(e)}'
            if attempt < max_retries:
                time.sleep(2)
                continue
    
    return {'error': last_error or 'Failed to connect to AudD API after multiple attempts'}

