"""
Spotify metadata fetching
"""

import os
from typing import Dict, Optional

try:
    import spotipy
    from spotipy.oauth2 import SpotifyClientCredentials
    SPOTIPY_AVAILABLE = True
except ImportError:
    SPOTIPY_AVAILABLE = False
    spotipy = None


# Initialize Spotify client if credentials are available
spotify_client = None
if SPOTIPY_AVAILABLE:
    client_id = os.getenv('SPOTIPY_CLIENT_ID')
    client_secret = os.getenv('SPOTIPY_CLIENT_SECRET')
    if client_id and client_secret:
        try:
            auth_manager = SpotifyClientCredentials(
                client_id=client_id,
                client_secret=client_secret
            )
            spotify_client = spotipy.Spotify(auth_manager=auth_manager)
        except Exception:
            spotify_client = None


def get_spotify_metadata(
    track_name: Optional[str] = None,
    artist: Optional[str] = None,
    spotify_client_instance: Optional[object] = None
) -> Dict:
    """
    Query Spotify for track metadata.
    
    Args:
        track_name: Name of the track
        artist: Name of the artist
        spotify_client_instance: Optional Spotify client (uses global if None)
    
    Returns:
        Dictionary with track metadata or error message
    """
    client = spotify_client_instance or spotify_client
    
    if client is None:
        return {'error': 'Spotify not configured. Set SPOTIPY_CLIENT_ID and SPOTIPY_CLIENT_SECRET.'}
    
    # Build search query
    if artist and track_name:
        q = f'track:{track_name} artist:{artist}'
    elif track_name:
        q = track_name
    elif artist:
        q = artist
    else:
        return {'error': 'Either track_name or artist must be provided'}
    
    try:
        results = client.search(q, type='track', limit=1)
        items = results.get('tracks', {}).get('items', [])
        
        if not items:
            return {}
        
        item = items[0]
        return {
            'name': item['name'],
            'artists': [a['name'] for a in item['artists']],
            'album': item['album']['name'],
            'spotify_url': item['external_urls']['spotify'],
            'preview_url': item.get('preview_url'),
            'release_date': item['album'].get('release_date'),
            'popularity': item.get('popularity'),
            'duration_ms': item.get('duration_ms'),
        }
    except Exception as e:
        return {'error': f'Spotify query failed: {e}'}

