"""
Audio feature extraction and mood classification
Uses librosa (same as original notebook) - CPU-compatible, Python 3.13 compatible
"""

import io
import tempfile
import os
import numpy as np
import soundfile as sf
import librosa
from typing import Dict


def extract_audio_features_from_wav_bytes(wav_bytes: bytes, sr: int = 22050) -> Dict:
    """
    Extract audio features from WAV bytes using librosa (same as original notebook).
    
    Args:
        wav_bytes: WAV format audio bytes
        sr: Target sample rate for feature extraction (default: 22050)
    
    Returns:
        Dictionary with extracted features (mfcc_mean, chroma_mean, zcr_mean)
    """
    try:
        # Read WAV bytes using soundfile (same approach as notebook)
        try:
            data, _ = sf.read(io.BytesIO(wav_bytes))
        except Exception:
            # Fallback: write to temp file and read
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.wav')
            tmp.write(wav_bytes)
            tmp.flush()
            tmp.close()
            try:
                data, _ = sf.read(tmp.name)
            finally:
                try:
                    os.unlink(tmp.name)
                except Exception:
                    pass
        
        # Convert to mono if stereo
        if len(data.shape) > 1:
            data = np.mean(data, axis=1)
        
        # Ensure float32
        data = data.astype(np.float32)
        
        # Extract features using librosa (same as notebook)
        mfcc = librosa.feature.mfcc(y=data, sr=sr, n_mfcc=13)
        chroma = librosa.feature.chroma_stft(y=data, sr=sr)
        zcr = librosa.feature.zero_crossing_rate(y=data)
        
        features = {
            'mfcc_mean': np.mean(mfcc, axis=1).tolist(),
            'chroma_mean': np.mean(chroma, axis=1).tolist(),
            'zcr_mean': float(np.mean(zcr))
        }
        return features
    except Exception as e:
        return {'error': f'Feature extraction failed: {e}'}


def heuristic_mood_from_features(features: Dict) -> str:
    """
    A simple heuristic mood classifier based on audio features.
    
    Args:
        features: Dictionary with audio features (mfcc_mean, chroma_mean, zcr_mean)
    
    Returns:
        Estimated mood: 'energetic', 'happy', 'calm', or 'unknown'
    """
    try:
        z = features.get('zcr_mean', 0)
        mf = np.array(features.get('mfcc_mean', [0]))
        energy = np.mean(np.abs(mf)) if mf.size > 0 else 0
        
        if energy > 40 and z > 0.05:
            return 'energetic'
        if energy > 20:
            return 'happy'
        return 'calm'
    except Exception:
        return 'unknown'

