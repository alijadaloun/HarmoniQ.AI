"""
Music Recognition Package
CPU-compatible music recognition using AudD API
"""

from .audio_utils import load_audio_bytes_to_wav_bytes
from .recognizer import recognize_with_audd
from .spotify_metadata import get_spotify_metadata
from .audio_features import extract_audio_features_from_wav_bytes, heuristic_mood_from_features
from .singer_agent import SingerAgent, create_singer_agent
from .rag_chatbot import MusicRAGChatbot, create_rag_chatbot

__all__ = [
    'load_audio_bytes_to_wav_bytes',
    'recognize_with_audd',
    'get_spotify_metadata',
    'extract_audio_features_from_wav_bytes',
    'heuristic_mood_from_features',
    'SingerAgent',
    'create_singer_agent',
    'MusicRAGChatbot',
    'create_rag_chatbot',
]

