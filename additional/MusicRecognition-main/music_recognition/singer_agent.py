"""
Singer Agent - Converts text/lyrics to singing audio with voice style control.
Uses ElevenLabs API for high-quality voice synthesis.
Enhanced with background music generation.
"""

import os
import io
import numpy as np
import soundfile as sf
from typing import Optional, Dict, Any, Tuple
from pathlib import Path
import warnings
import tempfile
from dotenv import load_dotenv
warnings.filterwarnings("ignore")

# Load environment variables from project root
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)
# Also try loading from current directory (for app.py location)
load_dotenv()

try:
    from elevenlabs import ElevenLabs
    ELEVENLABS_AVAILABLE = True
except ImportError:
    ELEVENLABS_AVAILABLE = False

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

try:
    from scipy import signal
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False


class SingerAgent:
    """
    Agent that converts text/lyrics to singing audio with customizable voice styles.
    Uses ElevenLabs API for high-quality voice synthesis with background music.
    """
    
    # ElevenLabs API Key - will be loaded from environment variable in __init__
    ELEVENLABS_API_KEY = ""  # Placeholder, actual value loaded from .env
    
    # Voice style configurations with ElevenLabs voice IDs and settings
    # Note: These are example voice IDs - you may need to adjust based on available voices
    VOICE_STYLES = {
        "pop": {
            "voice_id": "21m00Tcm4TlvDq8ikWAM",  # Rachel - clear, melodic
            "model_id": "eleven_multilingual_v2",
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.0,
            "use_speaker_boost": True,
            "music_key": "C",
            "music_scale": "major",
            "bpm": 120,
            "chord_progression": ["C", "Am", "F", "G"],
            "bass_pattern": "simple",
            "drum_pattern": "pop",
        },
        "rock": {
            "voice_id": "pNInz6obpgDQGcFmaJgB",  # Adam - powerful, energetic
            "model_id": "eleven_multilingual_v2",
            "stability": 0.4,
            "similarity_boost": 0.8,
            "style": 0.2,
            "use_speaker_boost": True,
            "music_key": "E",
            "music_scale": "minor",
            "bpm": 140,
            "chord_progression": ["Em", "C", "G", "D"],
            "bass_pattern": "driving",
            "drum_pattern": "rock",
        },
        "jazz": {
            "voice_id": "EXAVITQu4vr4xnSDxMaL",  # Bella - smooth, soulful
            "model_id": "eleven_multilingual_v2",
            "stability": 0.6,
            "similarity_boost": 0.7,
            "style": 0.1,
            "use_speaker_boost": True,
            "music_key": "Bb",
            "music_scale": "major",
            "bpm": 90,
            "chord_progression": ["Bbmaj7", "Ebmaj7", "Gm7", "Cm7"],
            "bass_pattern": "walking",
            "drum_pattern": "jazz",
        },
        "classical": {
            "voice_id": "21m00Tcm4TlvDq8ikWAM",  # Rachel - elegant, refined
            "model_id": "eleven_multilingual_v2",
            "stability": 0.7,
            "similarity_boost": 0.8,
            "style": 0.0,
            "use_speaker_boost": True,
            "music_key": "D",
            "music_scale": "major",
            "bpm": 80,
            "chord_progression": ["D", "Bm", "G", "A"],
            "bass_pattern": "sustained",
            "drum_pattern": "none",
        },
        "rap": {
            "voice_id": "pNInz6obpgDQGcFmaJgB",  # Adam - rhythmic, fast
            "model_id": "eleven_multilingual_v2",
            "stability": 0.3,
            "similarity_boost": 0.7,
            "style": 0.3,
            "use_speaker_boost": True,
            "music_key": "A",
            "music_scale": "minor",
            "bpm": 95,
            "chord_progression": ["Am", "F", "C", "G"],
            "bass_pattern": "heavy",
            "drum_pattern": "hiphop",
        },
        "country": {
            "voice_id": "EXAVITQu4vr4xnSDxMaL",  # Bella - warm, storytelling
            "model_id": "eleven_multilingual_v2",
            "stability": 0.55,
            "similarity_boost": 0.75,
            "style": 0.15,
            "use_speaker_boost": True,
            "music_key": "G",
            "music_scale": "major",
            "bpm": 110,
            "chord_progression": ["G", "C", "D", "G"],
            "bass_pattern": "simple",
            "drum_pattern": "country",
        },
        "r&b": {
            "voice_id": "21m00Tcm4TlvDq8ikWAM",  # Rachel - smooth, emotional
            "model_id": "eleven_multilingual_v2",
            "stability": 0.6,
            "similarity_boost": 0.75,
            "style": 0.1,
            "use_speaker_boost": True,
            "music_key": "F",
            "music_scale": "minor",
            "bpm": 100,
            "chord_progression": ["Fm", "Ab", "Db", "C"],
            "bass_pattern": "smooth",
            "drum_pattern": "r&b",
        },
        "default": {
            "voice_id": "21m00Tcm4TlvDq8ikWAM",  # Rachel - balanced
            "model_id": "eleven_multilingual_v2",
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.0,
            "use_speaker_boost": True,
            "music_key": "C",
            "music_scale": "major",
            "bpm": 110,
            "chord_progression": ["C", "Am", "F", "G"],
            "bass_pattern": "simple",
            "drum_pattern": "pop",
        },
    }
    
    def __init__(
        self,
        output_dir: str = "output",
        voice_style: str = "default",
        api_key: Optional[str] = None,
    ):
        """
        Initialize the Singer Agent.
        
        Args:
            output_dir: Directory to save generated audio files
            voice_style: Default voice style (e.g., "pop", "rock", "jazz", "classical", "rap")
            api_key: Optional ElevenLabs API key (uses default if not provided)
        """
        if not ELEVENLABS_AVAILABLE:
            raise ImportError(
                "elevenlabs is required. Install it with: pip install elevenlabs"
            )
        
        # Get API key: use provided, then reload from env var
        if api_key:
            self.api_key = api_key
        else:
            # Reload environment to ensure latest values
            load_dotenv(dotenv_path=env_path, override=True)
            load_dotenv(override=True)
            env_key = os.getenv("ELEVENLABS_API_KEY", "")
            if env_key:
                self.api_key = env_key
            else:
                raise ValueError("ELEVENLABS_API_KEY not found. Please set it in .env file or pass as parameter.")
        
        self.client = ElevenLabs(api_key=self.api_key)
        
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.voice_style = voice_style.lower()
        
        # Verify voice style
        if self.voice_style not in self.VOICE_STYLES:
            print(f"Warning: Style '{voice_style}' not recognized. Using 'default'.")
            self.voice_style = "default"
    
    def sing(
        self,
        lyrics: str,
        voice_style: Optional[str] = None,
        output_filename: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        Convert lyrics to singing audio using ElevenLabs API.
        
        Args:
            lyrics: The lyrics/text to sing
            voice_style: Voice style (overrides default if provided)
            output_filename: Optional custom filename for output
            **kwargs: Additional parameters (ignored)
            
        Returns:
            Path to the generated audio file
        """
        style = (voice_style or self.voice_style).lower()
        
        # Get voice configuration
        if style not in self.VOICE_STYLES:
            style = "default"
        
        voice_config = self.VOICE_STYLES[style]
        
        # Generate audio
        audio_path = self._generate_audio(
            lyrics,
            voice_config,
            output_filename,
            style_name=style,
        )
        
        return audio_path
    
    def _generate_audio(
        self,
        lyrics: str,
        voice_config: Dict[str, Any],
        output_filename: Optional[str] = None,
        style_name: Optional[str] = None,
    ) -> str:
        """
        Generate audio from lyrics using ElevenLabs API with background music.
        
        Args:
            lyrics: Lyrics to sing
            voice_config: Voice configuration dict
            output_filename: Optional custom filename
            style_name: Style name for style-specific processing
            
        Returns:
            Path to generated audio file
        """
        if output_filename is None:
            import hashlib
            filename_hash = hashlib.md5(lyrics.encode()).hexdigest()[:8]
            output_filename = f"song_{filename_hash}.wav"
        
        output_path = self.output_dir / output_filename
        
        # Validate lyrics are provided
        if not lyrics or not lyrics.strip():
            raise ValueError("Lyrics cannot be empty. Please provide text/lyrics to sing.")
        
        # Generate audio with ElevenLabs API
        print(f"DEBUG: Generating voice from lyrics using ElevenLabs (length: {len(lyrics)} chars)")
        try:
            audio_bytes = self._generate_with_elevenlabs(lyrics.strip(), voice_config)
            print(f"DEBUG: ElevenLabs generated {len(audio_bytes) if audio_bytes else 0} bytes of audio")
        except Exception as e:
            raise RuntimeError(f"Failed to generate voice audio from lyrics using ElevenLabs: {e}. "
                             f"Please ensure lyrics are provided and ElevenLabs API is working correctly.")
        
        # Validate that voice was generated
        if not audio_bytes or len(audio_bytes) < 100:
            raise RuntimeError(f"ElevenLabs returned empty or invalid audio (length: {len(audio_bytes) if audio_bytes else 0} bytes). "
                             f"Lyrics may be empty or API failed. Lyrics provided: '{lyrics[:50]}...'")
        
        print(f"DEBUG: Voice audio bytes validated, length: {len(audio_bytes)} bytes")
        
        # Load audio from bytes
        print("DEBUG: Loading audio from bytes...")
        try:
            audio_array, sample_rate = self._load_audio_from_bytes(audio_bytes)
            print(f"DEBUG: Audio loaded. Array length: {len(audio_array)}, sample rate: {sample_rate}")
        except Exception as e:
            raise RuntimeError(f"Failed to load audio from ElevenLabs output: {e}")
        
        # Validate voice array is not empty
        voice_max = np.max(np.abs(audio_array)) if len(audio_array) > 0 else 0
        voice_rms = np.sqrt(np.mean(audio_array**2)) if len(audio_array) > 0 else 0
        print(f"DEBUG: Voice validation - Length: {len(audio_array)}, Max: {voice_max:.6f}, RMS: {voice_rms:.6f}")
        
        if len(audio_array) == 0:
            raise RuntimeError("Voice audio array is empty after loading. ElevenLabs may not have generated audio properly.")
        if voice_max < 0.001:
            raise RuntimeError(f"Voice audio is too quiet (max amplitude: {voice_max:.6f}). "
                             f"Voice signal may be lost. Please check lyrics input and ElevenLabs configuration.")
        
        # Normalize voice
        voice_normalized = audio_array.copy()
        voice_max = np.max(np.abs(voice_normalized))
        if voice_max > 0:
            voice_normalized = voice_normalized / voice_max * 0.95
        
        # Generate background music (pass style name) - ensure duration matches voice exactly
        music_duration = len(audio_array) / sample_rate
        background_music = self._generate_background_music(music_duration, voice_config, sample_rate, style_name)
        
        # Ensure music and voice have same length
        if len(background_music) != len(audio_array):
            min_len = min(len(audio_array), len(background_music))
            audio_array = audio_array[:min_len]
            background_music = background_music[:min_len]
            voice_normalized = voice_normalized[:min_len]
        
        # Mix voice and music (voice should be dominant)
        try:
            # Ensure voice is much louder than music - voice is PRIMARY
            voice_level = 0.90  # 90% voice
            music_level = 0.10   # 10% music (very quiet background)
            
            # Normalize both to similar levels first
            voice_max = np.max(np.abs(audio_array))
            music_max = np.max(np.abs(background_music))
            
            if voice_max > 0:
                voice_scaled = audio_array / voice_max * voice_level
            else:
                voice_scaled = audio_array
            
            if music_max > 0:
                music_scaled = background_music / music_max * music_level
            else:
                music_scaled = background_music
            
            # Mix them
            final_audio = voice_scaled + music_scaled
            
            # Final normalization
            final_max = np.max(np.abs(final_audio))
            if final_max > 0:
                final_audio = final_audio / final_max * 0.95
            
            # Validate voice is still present in mix
            voice_peaks = np.abs(audio_array) > (np.max(np.abs(audio_array)) * 0.3)
            if np.sum(voice_peaks) > 0:
                mixed_at_peaks = np.abs(final_audio[voice_peaks])
                if np.max(mixed_at_peaks) < 0.1:
                    # Voice is being lost, use voice-only
                    print("Warning: Voice not audible in mix, using voice-only")
                    final_audio = voice_normalized
            else:
                # No voice peaks found, use voice-only
                print("Warning: No voice peaks detected, using voice-only")
                final_audio = voice_normalized
                
        except Exception as e:
            print(f"Warning: Mixing failed ({e}), using voice-only to ensure lyrics are audible")
            # Fallback: use voice only if mixing fails
            final_audio = voice_normalized
        
        # Save audio
        sf.write(str(output_path), final_audio, sample_rate)
        
        return str(output_path)
    
    def _generate_with_elevenlabs(self, text: str, voice_config: Dict[str, Any]) -> bytes:
        """Generate audio using ElevenLabs API."""
        voice_id = voice_config["voice_id"]
        model_id = voice_config["model_id"]
        stability = voice_config.get("stability", 0.5)
        similarity_boost = voice_config.get("similarity_boost", 0.75)
        style = voice_config.get("style", 0.0)
        use_speaker_boost = voice_config.get("use_speaker_boost", True)
        
        # Generate audio using ElevenLabs API
        audio = self.client.text_to_speech.convert(
            text=text,
            voice_id=voice_id,
            model_id=model_id,
            voice_settings={
                "stability": stability,
                "similarity_boost": similarity_boost,
                "style": style,
                "use_speaker_boost": use_speaker_boost,
            },
            output_format="mp3_44100_128",
        )
        
        # Convert generator to bytes
        audio_bytes = b""
        for chunk in audio:
            if chunk:
                audio_bytes += chunk
        
        return audio_bytes
    
    def _load_audio_from_bytes(self, audio_bytes: bytes) -> Tuple[np.ndarray, int]:
        """
        Load audio from bytes (MP3 format from ElevenLabs).
        
        Returns:
            Tuple of (audio_array, sample_rate)
        """
        audio_array = None
        sr = None
        
        # Try librosa first (handles MP3 well)
        if LIBROSA_AVAILABLE:
            try:
                import tempfile
                import os
                # Write to temp file (librosa needs a file path for MP3)
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp:
                    tmp.write(audio_bytes)
                    tmp_path = tmp.name
                
                try:
                    audio_array, sr = librosa.load(tmp_path, sr=22050, mono=True)
                finally:
                    try:
                        os.unlink(tmp_path)
                    except Exception:
                        pass
            except Exception as e:
                print(f"Warning: librosa failed to load audio: {e}")
        
        # Try pydub as fallback
        if audio_array is None:
            try:
                from pydub import AudioSegment
                import tempfile
                import os
                # Write to temp file
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp:
                    tmp.write(audio_bytes)
                    tmp_path = tmp.name
                
                try:
                    audio = AudioSegment.from_file(tmp_path)
                    audio = audio.set_frame_rate(22050).set_channels(1)
                    # Convert to numpy array
                    audio_array = np.array(audio.get_array_of_samples(), dtype=np.float32)
                    audio_array = audio_array / (2**15)  # Normalize from int16 to float32
                    sr = 22050
                finally:
                    try:
                        os.unlink(tmp_path)
                    except Exception:
                        pass
            except Exception as e:
                print(f"Warning: pydub failed to load audio: {e}")
        
        # If all methods failed, raise error
        if audio_array is None or sr is None:
            raise RuntimeError(f"Failed to load audio from ElevenLabs output. "
                             f"Audio bytes length: {len(audio_bytes)}. "
                             f"Tried librosa and pydub. "
                             f"Please ensure ElevenLabs is generating audio correctly.")
        
        # Validate audio was loaded
        if len(audio_array) == 0:
            raise RuntimeError("Loaded audio array is empty. ElevenLabs may not have generated any audio.")
        
        # Convert to mono if stereo
        if len(audio_array.shape) > 1:
            audio_array = np.mean(audio_array, axis=1)
        
        # Ensure float32
        audio_array = audio_array.astype(np.float32)
        
        return audio_array, sr
    
    def _generate_background_music(self, duration: float, voice_config: Dict[str, Any], sample_rate: int = 22050, style_name: Optional[str] = None) -> np.ndarray:
        """
        Generate procedural background music based on style.
        
        Args:
            duration: Duration in seconds
            voice_config: Voice configuration with music parameters
            sample_rate: Sample rate for audio
            style_name: Style name for style-specific processing
            
        Returns:
            Background music as numpy array
        """
        num_samples = int(duration * sample_rate)
        t = np.linspace(0, duration, num_samples)
        
        # Get music parameters
        key = voice_config.get("music_key", "C")
        scale = voice_config.get("music_scale", "major")
        bpm = voice_config.get("bpm", 110)
        chord_progression = voice_config.get("chord_progression", ["C", "Am", "F", "G"])
        bass_pattern = voice_config.get("bass_pattern", "simple")
        drum_pattern = voice_config.get("drum_pattern", "pop")
        
        # Generate chord progression with style-specific characteristics
        chords = self._generate_chords(duration, chord_progression, key, scale, sample_rate, bpm, style_name)
        
        # Generate bass line
        bass = self._generate_bass(duration, chord_progression, key, scale, sample_rate, bpm, bass_pattern, style_name)
        
        # Generate drums
        drums = self._generate_drums(duration, sample_rate, bpm, drum_pattern, style_name)
        
        # Style-specific mixing ratios (emphasize different elements per style)
        style_mix = {
            "pop": {"chords": 0.35, "bass": 0.25, "drums": 0.40},
            "rock": {"chords": 0.30, "bass": 0.35, "drums": 0.35},
            "jazz": {"chords": 0.50, "bass": 0.30, "drums": 0.20},
            "classical": {"chords": 0.70, "bass": 0.30, "drums": 0.0},
            "rap": {"chords": 0.20, "bass": 0.40, "drums": 0.40},
            "country": {"chords": 0.40, "bass": 0.25, "drums": 0.35},
            "r&b": {"chords": 0.35, "bass": 0.30, "drums": 0.35},
        }
        
        mix_ratios = style_mix.get(style_name, {"chords": 0.4, "bass": 0.3, "drums": 0.3})
        music = (chords * mix_ratios["chords"] + 
                bass * mix_ratios["bass"] + 
                drums * mix_ratios["drums"])
        
        # Apply style-specific EQ and effects
        music = self._apply_music_effects(music, sample_rate, voice_config, style_name)
        
        # Normalize - make music MUCH quieter as background (voice is primary)
        max_val = np.max(np.abs(music))
        if max_val > 0:
            music = music / max_val * 0.20  # 20% volume (very quiet background, voice is 90%)
        
        return music
    
    def _generate_chords(self, duration: float, progression: list, key: str, scale: str, sr: int, bpm: int, style: Optional[str] = None) -> np.ndarray:
        """Generate chord progression with style-specific timbres."""
        num_samples = int(duration * sr)
        audio = np.zeros(num_samples, dtype=np.float32)
        
        # Note frequencies (C4 = 261.63 Hz)
        note_freqs = {
            "C": 261.63, "C#": 277.18, "D": 293.66, "D#": 311.13,
            "E": 329.63, "F": 349.23, "F#": 369.99, "G": 392.00,
            "G#": 415.30, "A": 440.00, "A#": 466.16, "B": 493.88
        }
        
        # Chord intervals (major, minor, etc.)
        chord_intervals = {
            "major": [0, 4, 7],  # Root, major third, fifth
            "minor": [0, 3, 7],
            "maj7": [0, 4, 7, 11],
            "min7": [0, 3, 7, 10],
        }
        
        beats_per_chord = 4  # 4 beats per chord
        samples_per_beat = int(sr * 60 / bpm)
        samples_per_chord = samples_per_beat * beats_per_chord
        
        # Calculate how many times to loop the progression
        num_chords_per_loop = len(progression)
        total_chords_needed = int(np.ceil(duration * bpm / 60 / beats_per_chord))
        
        t = np.linspace(0, duration, num_samples)
        
        for i in range(total_chords_needed):
            chord_name = progression[i % num_chords_per_loop]
            # Parse chord (e.g., "C", "Am", "Bbmaj7")
            root_note = chord_name[0]
            if len(chord_name) > 1 and chord_name[1] == "#":
                root_note = chord_name[:2]
                chord_type = chord_name[2:] if len(chord_name) > 2 else "major"
            else:
                chord_type = chord_name[1:] if len(chord_name) > 1 else "major"
            
            if chord_type == "":
                chord_type = "major"
            elif chord_type == "m":
                chord_type = "minor"
            
            # Get root frequency
            root_freq = note_freqs.get(root_note, 261.63)
            
            # Get intervals
            intervals = chord_intervals.get(chord_type, chord_intervals["major"])
            
            # Generate chord
            chord_start = i * samples_per_chord
            chord_end = min((i + 1) * samples_per_chord, num_samples)
            chord_samples = chord_end - chord_start
            
            if chord_samples > 0:
                chord_t = np.linspace(0, chord_samples / sr, chord_samples)
                
                # Generate each note in chord with style-specific timbres
                for interval in intervals:
                    freq = root_freq * (2 ** (interval / 12))
                    
                    # Style-specific harmonic content
                    if style == "rock":
                        # Rock: more distortion-like harmonics
                        note = (np.sin(2 * np.pi * freq * chord_t) * 0.25 +
                               np.sin(2 * np.pi * freq * 2 * chord_t) * 0.20 +
                               np.sin(2 * np.pi * freq * 3 * chord_t) * 0.15 +
                               np.sin(2 * np.pi * freq * 4 * chord_t) * 0.10)
                    elif style == "jazz":
                        # Jazz: smoother, more complex harmonics
                        note = (np.sin(2 * np.pi * freq * chord_t) * 0.35 +
                               np.sin(2 * np.pi * freq * 2 * chord_t) * 0.20 +
                               np.sin(2 * np.pi * freq * 3 * chord_t) * 0.15 +
                               np.sin(2 * np.pi * freq * 5 * chord_t) * 0.10)
                    elif style == "classical":
                        # Classical: pure, clean tones
                        note = (np.sin(2 * np.pi * freq * chord_t) * 0.40 +
                               np.sin(2 * np.pi * freq * 2 * chord_t) * 0.20 +
                               np.sin(2 * np.pi * freq * 3 * chord_t) * 0.10)
                    elif style == "rap" or style == "r&b":
                        # Rap/R&B: simpler, more percussive
                        note = (np.sin(2 * np.pi * freq * chord_t) * 0.30 +
                               np.sin(2 * np.pi * freq * 2 * chord_t) * 0.15)
                    else:
                        # Pop/Country/Default: balanced harmonics
                        note = (np.sin(2 * np.pi * freq * chord_t) * 0.3 +
                               np.sin(2 * np.pi * freq * 2 * chord_t) * 0.15 +
                               np.sin(2 * np.pi * freq * 3 * chord_t) * 0.1)
                    
                    # Apply envelope (attack, sustain, release)
                    envelope = np.ones_like(note)
                    attack_len = int(sr * 0.1)
                    release_len = int(sr * 0.2)
                    if len(envelope) > attack_len:
                        envelope[:attack_len] = np.linspace(0, 1, attack_len)
                    if len(envelope) > release_len:
                        envelope[-release_len:] = np.linspace(1, 0, release_len)
                    
                    note *= envelope
                    audio[chord_start:chord_end] += note
        
        return audio
    
    def _generate_bass(self, duration: float, progression: list, key: str, scale: str, sr: int, bpm: int, pattern: str, style: Optional[str] = None) -> np.ndarray:
        """Generate bass line with style-specific characteristics."""
        num_samples = int(duration * sr)
        audio = np.zeros(num_samples, dtype=np.float32)
        
        note_freqs = {
            "C": 130.81, "C#": 138.59, "D": 146.83, "D#": 155.56,
            "E": 164.81, "F": 174.61, "F#": 185.00, "G": 196.00,
            "G#": 207.65, "A": 220.00, "A#": 233.08, "B": 246.94
        }
        
        samples_per_beat = int(sr * 60 / bpm)
        
        # Pattern definitions
        patterns = {
            "simple": [1, 0, 1, 0],  # On every beat
            "driving": [1, 0, 1, 1],  # More active
            "walking": [1, 1, 1, 1],  # Continuous
            "sustained": [1, 0, 0, 0],  # Long notes
            "heavy": [1, 0, 1, 0],  # Strong beats
            "smooth": [1, 0, 0, 1],  # Gentle
        }
        
        pattern_notes = patterns.get(pattern, patterns["simple"])
        
        beats_per_chord = 4
        samples_per_chord = samples_per_beat * beats_per_chord
        
        # Calculate how many times to loop the progression
        num_chords_per_loop = len(progression)
        total_chords_needed = int(np.ceil(duration * bpm / 60 / beats_per_chord))
        
        for i in range(total_chords_needed):
            chord_name = progression[i % num_chords_per_loop]
            root_note = chord_name[0]
            if len(chord_name) > 1 and chord_name[1] == "#":
                root_note = chord_name[:2]
            
            root_freq = note_freqs.get(root_note, 130.81)
            
            chord_start = i * samples_per_chord
            chord_end = min((i + 1) * samples_per_chord, num_samples)
            
            for beat_idx, play_note in enumerate(pattern_notes):
                if play_note:
                    beat_start = chord_start + beat_idx * samples_per_beat
                    beat_end = min(beat_start + samples_per_beat, chord_end)
                    beat_samples = beat_end - beat_start
                    
                    if beat_samples > 0:
                        beat_t = np.linspace(0, beat_samples / sr, beat_samples)
                        # Style-specific bass timbres
                        if style == "rock":
                            # Rock: punchy, more harmonics
                            bass_note = (np.sin(2 * np.pi * root_freq * beat_t) * 0.35 +
                                        np.sin(2 * np.pi * root_freq * 2 * beat_t) * 0.25 +
                                        np.sin(2 * np.pi * root_freq * 3 * beat_t) * 0.15)
                        elif style == "rap":
                            # Rap: deep, sub-bass emphasis
                            bass_note = (np.sin(2 * np.pi * root_freq * beat_t) * 0.45 +
                                        np.sin(2 * np.pi * root_freq * 2 * beat_t) * 0.30)
                        elif style == "jazz":
                            # Jazz: smooth, walking bass
                            bass_note = (np.sin(2 * np.pi * root_freq * beat_t) * 0.40 +
                                        np.sin(2 * np.pi * root_freq * 2 * beat_t) * 0.20 +
                                        np.sin(2 * np.pi * root_freq * 3 * beat_t) * 0.10)
                        else:
                            # Default: balanced bass
                            bass_note = (np.sin(2 * np.pi * root_freq * beat_t) * 0.4 +
                                        np.sin(2 * np.pi * root_freq * 2 * beat_t) * 0.2)
                        
                        # Envelope
                        envelope = np.ones_like(bass_note)
                        attack = int(sr * 0.05)
                        release = int(sr * 0.1)
                        if len(envelope) > attack:
                            envelope[:attack] = np.linspace(0, 1, attack)
                        if len(envelope) > release:
                            envelope[-release:] = np.linspace(1, 0, release)
                        
                        bass_note *= envelope
                        audio[beat_start:beat_end] += bass_note
        
        return audio
    
    def _generate_drums(self, duration: float, sr: int, bpm: int, pattern: str, style: Optional[str] = None) -> np.ndarray:
        """Generate drum pattern with style-specific characteristics."""
        num_samples = int(duration * sr)
        audio = np.zeros(num_samples, dtype=np.float32)
        
        samples_per_beat = int(sr * 60 / bpm)
        
        # Pattern definitions (kick, snare, hihat)
        patterns = {
            "pop": {
                "kick": [1, 0, 0, 0, 1, 0, 0, 0],  # On 1 and 5
                "snare": [0, 0, 0, 0, 1, 0, 0, 0],  # On 5
                "hihat": [1, 0, 1, 0, 1, 0, 1, 0],  # Every beat
            },
            "rock": {
                "kick": [1, 0, 0, 0, 1, 0, 0, 0],
                "snare": [0, 0, 0, 0, 1, 0, 0, 0],
                "hihat": [1, 1, 1, 1, 1, 1, 1, 1],  # Continuous
            },
            "jazz": {
                "kick": [1, 0, 0, 0, 0, 0, 0, 0],
                "snare": [0, 0, 0, 0, 1, 0, 0, 0],
                "hihat": [0, 1, 0, 1, 0, 1, 0, 1],  # Off-beat
            },
            "hiphop": {
                "kick": [1, 0, 0, 1, 0, 0, 1, 0],
                "snare": [0, 0, 1, 0, 0, 0, 1, 0],
                "hihat": [1, 0, 1, 0, 1, 0, 1, 0],
            },
            "country": {
                "kick": [1, 0, 0, 0, 1, 0, 0, 0],
                "snare": [0, 0, 0, 0, 1, 0, 0, 0],
                "hihat": [1, 0, 1, 0, 1, 0, 1, 0],
            },
            "r&b": {
                "kick": [1, 0, 0, 0, 1, 0, 0, 0],
                "snare": [0, 0, 0, 0, 1, 0, 0, 0],
                "hihat": [1, 0, 1, 0, 1, 0, 1, 0],
            },
            "none": {
                "kick": [0, 0, 0, 0, 0, 0, 0, 0],
                "snare": [0, 0, 0, 0, 0, 0, 0, 0],
                "hihat": [0, 0, 0, 0, 0, 0, 0, 0],
            },
        }
        
        drum_pattern = patterns.get(pattern, patterns["pop"])
        pattern_length = len(drum_pattern["kick"])
        
        # Generate kick (low frequency) - loop pattern throughout duration
        kick_freq = 60  # Hz
        num_beats = int(duration * bpm / 60)
        for beat_idx in range(num_beats):
            pattern_idx = beat_idx % pattern_length
            if drum_pattern["kick"][pattern_idx]:
                beat_start = beat_idx * samples_per_beat
                beat_end = beat_start + int(samples_per_beat * 0.3)  # Short kick
                if beat_end <= num_samples:
                    beat_t = np.linspace(0, (beat_end - beat_start) / sr, beat_end - beat_start)
                    kick = np.sin(2 * np.pi * kick_freq * beat_t) * np.exp(-beat_t * 10) * 0.3
                    audio[beat_start:beat_end] += kick
        
        # Generate snare (mid-high frequency with noise) - loop pattern
        for beat_idx in range(num_beats):
            pattern_idx = beat_idx % pattern_length
            if drum_pattern["snare"][pattern_idx]:
                beat_start = beat_idx * samples_per_beat
                beat_end = beat_start + int(samples_per_beat * 0.2)
                if beat_end <= num_samples:
                    beat_samples = beat_end - beat_start
                    # Snare = noise + tone
                    noise = np.random.normal(0, 0.1, beat_samples)
                    tone = np.sin(2 * np.pi * 200 * np.linspace(0, beat_samples / sr, beat_samples))
                    snare = (noise + tone * 0.3) * np.exp(-np.linspace(0, 1, beat_samples) * 15) * 0.25
                    audio[beat_start:beat_end] += snare
        
        # Generate hihat (high frequency) - loop pattern
        for beat_idx in range(num_beats):
            pattern_idx = beat_idx % pattern_length
            if drum_pattern["hihat"][pattern_idx]:
                beat_start = beat_idx * samples_per_beat
                beat_end = beat_start + int(samples_per_beat * 0.1)
                if beat_end <= num_samples:
                    beat_samples = beat_end - beat_start
                    beat_t = np.linspace(0, beat_samples / sr, beat_samples)
                    # Hihat = high frequency noise
                    hihat = np.random.normal(0, 0.05, beat_samples) * np.exp(-beat_t * 50) * 0.2
                    audio[beat_start:beat_end] += hihat
        
        return audio
    
    def _apply_music_effects(self, music: np.ndarray, sr: int, voice_config: Dict[str, Any], style: Optional[str] = None) -> np.ndarray:
        """Apply style-specific effects to music."""
        if SCIPY_AVAILABLE:
            try:
                nyquist = sr / 2
                
                # Style-specific filtering
                if style == "rock":
                    # Rock: brighter, less filtering
                    cutoff = 10000
                elif style == "jazz":
                    # Jazz: warm, smooth
                    cutoff = 7000
                elif style == "classical":
                    # Classical: clean, full range
                    cutoff = 12000
                elif style == "rap" or style == "r&b":
                    # Rap/R&B: emphasize low end, filter highs
                    cutoff = 6000
                else:
                    # Pop/Country: balanced
                    cutoff = 8000
                
                b, a = signal.butter(4, cutoff / nyquist, btype='low')
                music = signal.filtfilt(b, a, music)
            except Exception:
                pass
        
        return music
    
    def list_voice_styles(self) -> list:
        """Return list of available voice styles."""
        return list(self.VOICE_STYLES.keys())
    
    def set_voice_style(self, style: str):
        """Set the default voice style."""
        style_lower = style.lower()
        if style_lower in self.VOICE_STYLES:
            self.voice_style = style_lower
        else:
            print(f"Warning: Style '{style}' not recognized. Using 'default'.")
            self.voice_style = "default"
    
    def list_available_voices(self):
        """List all available ElevenLabs voices."""
        if not ELEVENLABS_AVAILABLE:
            return []
        try:
            voices = self.client.voices.get_all()
            return [{"voice_id": voice.voice_id, "name": voice.name} for voice in voices.voices]
        except Exception as e:
            print(f"Error fetching voices: {e}")
            return []


def create_singer_agent(output_dir: str = "output", voice_style: str = "default", api_key: Optional[str] = None) -> SingerAgent:
    """
    Factory function to create a SingerAgent instance.
    
    Args:
        output_dir: Directory to save generated audio files
        voice_style: Default voice style
        api_key: Optional ElevenLabs API key
        
    Returns:
        SingerAgent instance
    """
    return SingerAgent(output_dir=output_dir, voice_style=voice_style, api_key=api_key)
