"""
Piano Extraction and Sheet Music Generation Module
Extracts piano notes from mixed audio, generates sheet music PDF, and synthesizes MIDI to audio.
"""

import os
import numpy as np
from typing import Optional, List, Tuple, Dict, Callable
import tempfile

# Audio processing imports
try:
    import librosa
    import soundfile as sf
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False
    librosa = None
    sf = None

# MIDI imports
try:
    from midiutil import MIDIFile
    MIDIUTIL_AVAILABLE = True
except ImportError:
    MIDIUTIL_AVAILABLE = False
    MIDIFile = None

try:
    import pretty_midi
    PRETTY_MIDI_AVAILABLE = True
except ImportError:
    PRETTY_MIDI_AVAILABLE = False
    pretty_midi = None

# Sheet music generation
try:
    import music21
    MUSIC21_AVAILABLE = True
except ImportError:
    MUSIC21_AVAILABLE = False
    music21 = None

# PDF generation
try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    canvas = None


class PianoExtractor:
    """
    Extracts piano notes from mixed audio, generates sheet music, and synthesizes MIDI to audio.
    """
    
    NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    
    def __init__(self):
        """Initialize the Piano Extractor."""
        if not LIBROSA_AVAILABLE:
            raise ImportError("librosa and soundfile are required. Install with: pip install librosa soundfile")
    
    def extract_piano_from_audio(self, audio_path: str, 
                                  target_sr: int = 16000,  # Lower SR for speed
                                  hop_length: int = 1024,  # Larger hop for speed
                                  frame_length: int = 2048,
                                  fmin: float = 27.5,  # A0 (lowest piano note)
                                  fmax: float = 4186.0,
                                  max_duration: Optional[float] = 60.0) -> Tuple[np.ndarray, int]:
        """
        Extract ONLY piano audio from mixed audio, removing vocals and other instruments.
        Uses harmonic-percussive separation and vocal suppression techniques.
        
        Args:
            audio_path: Path to input audio file
            target_sr: Target sample rate (lower = faster)
            hop_length: Hop length for STFT (larger = faster)
            frame_length: Frame length for STFT
            fmin: Minimum frequency (A0 = 27.5 Hz)
            fmax: Maximum frequency (C8 = 4186 Hz)
            max_duration: Maximum duration in seconds to process (None = full file)
            
        Returns:
            Tuple of (piano_audio_array, sample_rate) - vocals removed
        """
        if not LIBROSA_AVAILABLE:
            raise ImportError("librosa is required for audio processing")
        
        # Load audio - preserve stereo if available for better vocal removal
        y, sr = librosa.load(audio_path, sr=target_sr, mono=False, duration=max_duration)
        
        # Process stereo vs mono differently
        if len(y.shape) > 1:
            # STEREO: Use difference channel technique to remove centered vocals
            # Vocals are typically centered (same in L and R), piano is often panned
            y_left = y[0]
            y_right = y[1]
            
            # Extract harmonic components from both channels (piano is harmonic)
            y_harmonic_l, y_percussive_l = librosa.effects.hpss(y_left, margin=8.0)
            y_harmonic_r, y_percussive_r = librosa.effects.hpss(y_right, margin=8.0)
            
            # Difference channel: L - R removes centered vocals, keeps panned instruments
            y_diff = y_harmonic_l - y_harmonic_r
            
            # Sum channel: L + R keeps everything (but we'll filter it)
            y_sum = (y_harmonic_l + y_harmonic_r) / 2
            
            # Blend: prefer difference (less vocals) but keep some sum for fullness
            y = 0.8 * y_diff + 0.2 * y_sum
        else:
            # MONO: Use HPSS to separate harmonic (piano) from percussive (drums/vocals)
            y_harmonic, y_percussive = librosa.effects.hpss(y, margin=8.0)
            # Piano is primarily harmonic, vocals have more percussive/transient elements
            y = y_harmonic
        
        # Apply frequency filtering to focus on piano range and suppress vocal frequencies
        stft = librosa.stft(y, hop_length=hop_length, n_fft=frame_length)
        frequencies = librosa.fft_frequencies(sr=sr, n_fft=frame_length)
        magnitudes = np.abs(stft)
        phases = np.angle(stft)
        
        # Create mask for piano frequency range
        piano_mask = (frequencies >= fmin) & (frequencies <= fmax)
        
        # Suppress vocal frequency ranges (vocals: ~85-255 Hz fundamental, but harmonics extend higher)
        # Vocal fundamentals: 85-255 Hz (male: 85-180 Hz, female: 165-255 Hz)
        # Vocal harmonics extend up to ~3000 Hz, but we'll suppress the fundamental range more aggressively
        vocal_fundamental_min = 80.0
        vocal_fundamental_max = 300.0
        vocal_mask = ~((frequencies >= vocal_fundamental_min) & (frequencies <= vocal_fundamental_max))
        
        # Also suppress very high frequencies (above piano range) that might contain vocal artifacts
        high_freq_mask = frequencies <= fmax
        
        # Combine masks: keep piano range, suppress vocal fundamentals, remove high noise
        combined_mask = piano_mask & vocal_mask & high_freq_mask
        
        # Apply spectral subtraction: reduce energy in vocal range
        stft_filtered = stft.copy()
        
        # Strong suppression in vocal fundamental range
        for i, freq in enumerate(frequencies):
            if not combined_mask[i]:
                # Suppress non-piano frequencies
                stft_filtered[i, :] *= 0.1  # Reduce by 90%
            elif (freq >= vocal_fundamental_min) and (freq <= vocal_fundamental_max):
                # Extra suppression for vocal fundamental range
                stft_filtered[i, :] *= 0.05  # Reduce by 95%
        
        # Apply magnitude-based filtering: keep strong harmonic components (piano)
        # Reduce components that look like vocal formants
        magnitudes_filtered = np.abs(stft_filtered)
        # Enhance strong harmonic components (piano has clear harmonics)
        harmonic_enhancement = np.ones_like(magnitudes_filtered)
        for i in range(1, len(frequencies) - 1):
            # If this frequency is a harmonic of a lower frequency, enhance it (piano characteristic)
            for harmonic in [2, 3, 4]:  # Check 2nd, 3rd, 4th harmonics
                if i * harmonic < len(frequencies):
                    if magnitudes_filtered[i * harmonic, :].max() > 0.3:
                        harmonic_enhancement[i, :] *= 1.2
        
        stft_filtered = stft_filtered * harmonic_enhancement
        
        # Convert back to time domain
        y_filtered = librosa.istft(stft_filtered, hop_length=hop_length, n_fft=frame_length)
        
        # Apply additional filtering: remove residual vocal-like transients
        # Use median filtering to smooth out vocal artifacts
        if len(y_filtered) > 0:
            # Simple smoothing to reduce vocal transients
            window_size = int(sr * 0.01)  # 10ms window
            if window_size > 1:
                y_smooth = np.convolve(y_filtered, np.ones(window_size)/window_size, mode='same')
                y_filtered = 0.8 * y_filtered + 0.2 * y_smooth
        
        # Normalize audio
        if np.max(np.abs(y_filtered)) > 0:
            y_filtered = y_filtered / np.max(np.abs(y_filtered))
        
        return y_filtered, sr
    
    def extract_notes_from_piano_audio(self, audio_array: np.ndarray, sr: int,
                                       hop_length: int = 1024,  # Larger hop for speed
                                       frame_length: int = 2048,
                                       fmin: float = 27.5,
                                       fmax: float = 4186.0) -> List[Tuple[float, str, int, float, float]]:
        """
        Extract musical notes from piano audio using optimized pitch detection.
        
        Args:
            audio_array: Audio signal array
            sr: Sample rate
            hop_length: Hop length for analysis (larger = faster)
            frame_length: Frame length for analysis
            fmin: Minimum frequency
            fmax: Maximum frequency
            
        Returns:
            List of tuples: (time, note_name, octave, frequency, duration)
        """
        if not LIBROSA_AVAILABLE:
            raise ImportError("librosa is required")
        
        # Extract fundamental frequencies using pyin with optimized parameters
        f0, voiced_flag, voiced_probs = librosa.pyin(
            audio_array,
            fmin=fmin,
            fmax=fmax,
            frame_length=frame_length,
            hop_length=hop_length,
            n_thresholds=50  # Reduced from 100 for speed
        )
        
        # Simplified note extraction (skip complex polyphonic detection for speed)
        notes = []
        times = librosa.frames_to_time(np.arange(len(f0)), sr=sr, hop_length=hop_length)
        
        # Process each time frame - simplified approach
        for i, (time, freq) in enumerate(zip(times, f0)):
            if not np.isnan(freq) and voiced_flag[i] and fmin <= freq <= fmax:
                note_name, octave = self._frequency_to_note(freq)
                if note_name:
                    # Simplified duration estimation
                    duration = self._estimate_note_duration_fast(f0, i, times, hop_length, sr)
                    notes.append((time, note_name, octave, freq, duration))
        
        # Sort by time
        notes.sort(key=lambda x: x[0])
        
        return notes
    
    def _frequency_to_note(self, frequency: float) -> Tuple[Optional[str], Optional[int]]:
        """Convert frequency to note name and octave."""
        if frequency <= 0:
            return None, None
        
        A4 = 440.0
        semitones = 12 * np.log2(frequency / A4)
        semitones_rounded = round(semitones)
        
        note_index = (semitones_rounded + 9) % 12
        octave = 4 + (semitones_rounded + 9) // 12
        
        note_name = self.NOTE_NAMES[note_index]
        return note_name, octave
    
    def _estimate_note_duration(self, f0_array: np.ndarray, start_idx: int, 
                               times: np.ndarray, hop_length: int, sr: int) -> float:
        """Estimate note duration by checking how long the frequency remains stable."""
        if start_idx >= len(f0_array) - 1:
            return 0.5
        
        start_freq = f0_array[start_idx]
        if np.isnan(start_freq):
            return 0.5
        
        duration_frames = 1
        tolerance = start_freq * 0.05  # 5% frequency tolerance
        
        for i in range(start_idx + 1, len(f0_array)):
            if np.isnan(f0_array[i]):
                break
            if abs(f0_array[i] - start_freq) <= tolerance:
                duration_frames += 1
            else:
                break
        
        duration_seconds = librosa.frames_to_time(duration_frames, sr=sr, hop_length=hop_length)
        return max(0.25, min(duration_seconds, 4.0))  # Clamp between 0.25 and 4 seconds
    
    def _estimate_note_duration_fast(self, f0_array: np.ndarray, start_idx: int, 
                                     times: np.ndarray, hop_length: int, sr: int) -> float:
        """Fast duration estimation - simplified version."""
        if start_idx >= len(times) - 1:
            return 0.5
        
        # Use fixed duration based on tempo (simplified)
        # Average note duration is roughly 0.5 seconds for most music
        return 0.5
    
    def _find_peaks(self, array: np.ndarray, threshold: float = 0.3) -> List[int]:
        """Find peaks in an array above threshold."""
        peaks = []
        for i in range(1, len(array) - 1):
            if array[i] > threshold and array[i] > array[i-1] and array[i] > array[i+1]:
                peaks.append(i)
        return peaks
    
    def notes_to_midi(self, notes: List[Tuple[float, str, int, float, float]], 
                     output_path: str, tempo: int = 120) -> bool:
        """
        Convert extracted notes to MIDI file.
        
        Args:
            notes: List of (time, note_name, octave, frequency, duration) tuples
            output_path: Path to save MIDI file
            tempo: Tempo in BPM
            
        Returns:
            True if successful
        """
        if not MIDIUTIL_AVAILABLE:
            raise ImportError("midiutil is required. Install with: pip install midiutil")
        
        try:
            midi = MIDIFile(1)
            track = 0
            channel = 0
            volume = 100
            
            midi.addTempo(track, 0, tempo)
            
            note_to_midi = {
                'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5,
                'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11
            }
            
            for time_sec, note_name, octave, freq, duration in notes:
                time_beat = (time_sec * tempo) / 60.0
                midi_note = (octave + 1) * 12 + note_to_midi[note_name]
                duration_beat = max(0.25, (duration * tempo) / 60.0)
                
                midi.addNote(track, channel, midi_note, time_beat, duration_beat, volume)
            
            with open(output_path, "wb") as f:
                midi.writeFile(f)
            
            return True
        except Exception as e:
            raise Exception(f"Error creating MIDI file: {e}")
    
    def midi_to_audio(self, midi_path: str, output_audio_path: str, 
                     sr: int = 22050, instrument: int = 0) -> bool:
        """
        Convert MIDI file to audio using pretty_midi.
        
        Args:
            midi_path: Path to MIDI file
            output_audio_path: Path to save audio file
            sr: Sample rate for output audio
            instrument: MIDI instrument number (0 = Acoustic Grand Piano)
            
        Returns:
            True if successful
        """
        if not PRETTY_MIDI_AVAILABLE:
            raise ImportError("pretty_midi is required. Install with: pip install pretty_midi")
        
        try:
            # Load MIDI file
            midi_data = pretty_midi.PrettyMIDI(midi_path)
            
            # Synthesize to audio using fluidsynth
            # Note: This requires fluidsynth library to be available
            # pretty_midi will use fluidsynth if available, otherwise it may raise an error
            audio = midi_data.fluidsynth(fs=sr)
            
            # Normalize
            if np.max(np.abs(audio)) > 0:
                audio = audio / np.max(np.abs(audio))
            
            # Save as WAV
            sf.write(output_audio_path, audio, sr)
            
            return True
        except Exception as e:
            # Provide helpful error message
            error_msg = str(e)
            if 'fluidsynth' in error_msg.lower() or 'soundfont' in error_msg.lower():
                raise Exception(
                    f"MIDI synthesis failed: {error_msg}\n\n"
                    "💡 Tip: For better MIDI-to-audio synthesis, you may need to install fluidsynth.\n"
                    "On Windows: Download fluidsynth from https://www.fluidsynth.org/\n"
                    "On Linux: sudo apt-get install fluidsynth\n"
                    "On macOS: brew install fluidsynth"
                )
            else:
                raise Exception(f"Error synthesizing MIDI to audio: {e}")
    
    def generate_sheet_music_pdf(self, notes: List[Tuple[float, str, int, float, float]], 
                                 output_path: str, title: str = "Piano Sheet Music") -> bool:
        """
        Generate sheet music PDF from extracted notes using music21.
        
        Args:
            notes: List of (time, note_name, octave, frequency, duration) tuples
            output_path: Path to save PDF
            title: Title for the sheet music
            
        Returns:
            True if successful
        """
        if not MUSIC21_AVAILABLE:
            # Fallback to simple PDF
            return self._generate_simple_sheet_pdf(notes, output_path, title)
        
        try:
            # Create a music21 stream
            stream = music21.stream.Stream()
            stream.metadata = music21.metadata.Metadata()
            stream.metadata.title = title
            
            # Group notes by time to create chords
            from collections import defaultdict
            notes_by_time = defaultdict(list)
            
            for time, note_name, octave, freq, duration in notes:
                # Round time to nearest 16th note for cleaner sheet music
                rounded_time = round(time * 4) / 4
                notes_by_time[rounded_time].append((note_name, octave, duration))
            
            # Convert to music21 notes
            current_time = 0.0
            for time in sorted(notes_by_time.keys()):
                time_beat = time * 4  # Convert to quarter notes
                
                if time_beat > current_time:
                    # Add rest if there's a gap
                    rest_duration = time_beat - current_time
                    rest = music21.note.Rest(quarterLength=rest_duration)
                    stream.append(rest)
                    current_time = time_beat
                
                # Get notes at this time
                note_data = notes_by_time[time]
                
                if len(note_data) == 1:
                    # Single note
                    note_name, octave, duration = note_data[0]
                    note = music21.note.Note(f"{note_name}{octave}")
                    note.quarterLength = max(0.25, duration * 4)  # Convert to quarter notes
                    stream.append(note)
                    current_time += note.quarterLength
                else:
                    # Chord
                    chord_notes = []
                    max_duration = max(d[2] for d in note_data)
                    for note_name, octave, duration in note_data:
                        chord_notes.append(music21.note.Note(f"{note_name}{octave}"))
                    chord = music21.chord.Chord(chord_notes)
                    chord.quarterLength = max(0.25, max_duration * 4)
                    stream.append(chord)
                    current_time += chord.quarterLength
            
            # Generate PDF
            stream.write('musicxml.pdf', fp=output_path)
            
            return True
        except Exception as e:
            # Fallback to simple PDF if music21 fails
            print(f"Warning: music21 PDF generation failed: {e}. Using simple PDF.")
            return self._generate_simple_sheet_pdf(notes, output_path, title)
    
    def _generate_simple_sheet_pdf(self, notes: List[Tuple[float, str, int, float, float]], 
                                  output_path: str, title: str) -> bool:
        """Generate a simple text-based sheet music PDF."""
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab is required for PDF generation")
        
        try:
            c = canvas.Canvas(output_path, pagesize=letter)
            width, height = letter
            margin = 0.75 * inch
            y = height - margin
            
            # Title
            c.setFont("Helvetica-Bold", 20)
            c.drawString(margin, y, title)
            y -= 0.5 * inch
            
            # Instructions
            c.setFont("Helvetica", 10)
            c.drawString(margin, y, "Piano Notes Extracted from Audio")
            y -= 0.4 * inch
            
            # Group notes by measure (4 beats = 1 measure at 120 BPM)
            from collections import defaultdict
            measures = defaultdict(list)
            
            for time, note_name, octave, freq, duration in notes:
                measure_num = int(time // 2.0)  # 2 seconds per measure at 120 BPM
                measures[measure_num].append((time, note_name, octave, duration))
            
            # Draw staff lines and notes
            staff_y = y
            staff_height = 2 * inch
            line_spacing = 0.2 * inch
            
            # Draw staff
            for i in range(5):
                line_y = staff_y - (i * line_spacing)
                c.line(margin, line_y, width - margin, line_y)
            
            y = staff_y - staff_height - 0.3 * inch
            
            # Draw notes
            c.setFont("Helvetica", 9)
            for measure_num in sorted(measures.keys()):
                if y < margin:
                    c.showPage()
                    y = height - margin
                    c.setFont("Helvetica-Bold", 20)
                    c.drawString(margin, y, title)
                    y -= 0.3 * inch
                    c.setFont("Helvetica", 9)
                
                measure_notes = measures[measure_num]
                x = margin + (measure_num % 4) * 2 * inch
                
                for time, note_name, octave, duration in measure_notes:
                    note_text = f"{note_name}{octave} ({duration:.2f}s)"
                    c.drawString(x, y, note_text)
                    y -= 0.15 * inch
            
            c.showPage()
            c.save()
            return True
        except Exception as e:
            raise Exception(f"Error creating simple PDF: {e}")
    
    def process_audio_to_piano_sheet(self, audio_path: str, output_dir: str,
                                    tempo: int = 120,
                                    max_duration: Optional[float] = 60.0,
                                    callback: Optional[Callable[[int, str], None]] = None) -> Dict[str, str]:
        """
        Complete workflow: Extract piano → Generate MIDI → Generate PDF → Synthesize audio.
        Optimized for speed.
        
        Args:
            audio_path: Path to input audio file
            output_dir: Directory for output files
            tempo: Tempo in BPM
            max_duration: Maximum duration in seconds to process (None = full file, 60 = first minute)
            callback: Optional callback function(step, message) for progress updates
            
        Returns:
            Dictionary with paths to generated files:
            {
                'piano_audio': path to extracted piano audio,
                'midi': path to MIDI file,
                'pdf': path to sheet music PDF,
                'synthesized_audio': path to synthesized MIDI audio
            }
        """
        os.makedirs(output_dir, exist_ok=True)
        
        base_name = os.path.splitext(os.path.basename(audio_path))[0]
        
        # Step 1: Extract piano from audio (optimized)
        if callback:
            callback(1, "Extracting piano from mixed audio...")
        piano_audio, sr = self.extract_piano_from_audio(audio_path, max_duration=max_duration)
        piano_audio_path = os.path.join(output_dir, f"{base_name}_piano.wav")
        sf.write(piano_audio_path, piano_audio, sr)
        
        # Step 2: Extract notes (optimized)
        if callback:
            callback(2, "Extracting musical notes...")
        notes = self.extract_notes_from_piano_audio(piano_audio, sr)
        
        if not notes:
            raise Exception("No notes extracted from audio. Please check the audio file.")
        
        # Step 3: Generate MIDI
        if callback:
            callback(3, "Generating MIDI file...")
        midi_path = os.path.join(output_dir, f"{base_name}_piano.mid")
        self.notes_to_midi(notes, midi_path, tempo=tempo)
        
        # Step 4: Generate PDF (use simple PDF for speed)
        if callback:
            callback(4, "Generating sheet music PDF...")
        pdf_path = os.path.join(output_dir, f"{base_name}_sheet_music.pdf")
        # Use simple PDF generation for speed (skip music21 if it's slow)
        try:
            self.generate_sheet_music_pdf(notes, pdf_path, title=f"Piano Sheet Music - {base_name}")
        except Exception as e:
            # Fallback to simple PDF if music21 fails or is slow
            print(f"Warning: Advanced PDF generation failed, using simple PDF: {e}")
            self._generate_simple_sheet_pdf(notes, pdf_path, f"Piano Sheet Music - {base_name}")
        
        # Step 5: Synthesize MIDI to audio (optional - can be skipped if too slow)
        synthesized_audio_path = None
        try:
            if callback:
                callback(5, "Synthesizing MIDI to audio...")
            synthesized_audio_path = os.path.join(output_dir, f"{base_name}_synthesized.wav")
            self.midi_to_audio(midi_path, synthesized_audio_path, sr=sr)
        except Exception as e:
            print(f"Warning: MIDI synthesis failed (optional step): {e}")
            synthesized_audio_path = None
        
        return {
            'piano_audio': piano_audio_path,
            'midi': midi_path,
            'pdf': pdf_path,
            'synthesized_audio': synthesized_audio_path,
            'notes_count': len(notes)
        }

