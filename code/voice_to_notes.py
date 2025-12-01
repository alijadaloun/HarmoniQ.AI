"""
Voice to Music Notes Module
Converts audio/voice to musical notes using pitch detection.
"""

import os
import numpy as np
from typing import Optional, List, Tuple
import json

# Optional imports for audio processing
try:
    import librosa
    import soundfile as sf
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False
    librosa = None
    sf = None

try:
    from midiutil import MIDIFile
    MIDIUTIL_AVAILABLE = True
except ImportError:
    MIDIUTIL_AVAILABLE = False
    MIDIFile = None

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    canvas = None

try:
    import music21
    MUSIC21_AVAILABLE = True
except ImportError:
    MUSIC21_AVAILABLE = False
    music21 = None


class VoiceToNotes:
    """Converts audio/voice to musical notes."""
    
    # Musical note frequencies (A4 = 440 Hz)
    NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    
    def __init__(self):
        """Initialize the Voice to Notes converter."""
        pass
    
    def frequency_to_note(self, frequency: float) -> Tuple[str, int]:
        """
        Convert frequency (Hz) to musical note name and octave.
        
        Args:
            frequency: Frequency in Hz
            
        Returns:
            Tuple of (note_name, octave) e.g., ('A', 4)
        """
        if frequency <= 0:
            return None, None
        
        # A4 = 440 Hz
        A4 = 440.0
        # Calculate semitones from A4
        semitones = 12 * np.log2(frequency / A4)
        # Round to nearest semitone
        semitones_rounded = round(semitones)
        
        # Calculate note and octave
        note_index = (semitones_rounded + 9) % 12  # A is at index 9
        octave = 4 + (semitones_rounded + 9) // 12
        
        note_name = self.NOTE_NAMES[note_index]
        return note_name, octave
    
    def extract_notes_from_audio(self, audio_path: str, 
                                  hop_length: int = 512,
                                  frame_length: int = 2048,
                                  target_sr: int = 16000,
                                  max_duration: Optional[float] = 30.0) -> List[Tuple[float, str, int, float]]:
        """
        Extract musical notes from audio file using pitch detection.
        
        Args:
            audio_path: Path to audio file
            hop_length: Hop length for analysis (smaller = more detailed)
            frame_length: Frame length for analysis
            target_sr: Sample rate to resample audio for faster processing
            max_duration: Only analyze the first N seconds (improves speed)
            
        Returns:
            List of tuples: (time, note_name, octave, frequency)
        """
        if not LIBROSA_AVAILABLE:
            raise ImportError("librosa is required. Install with: pip install librosa soundfile")
        
        try:
            # Load audio file with optional downsampling and trimming for faster processing
            y, sr = librosa.load(
                audio_path,
                sr=target_sr,
                mono=True,
                duration=max_duration
            )
            
            # Extract pitch using librosa's pyin (probabilistic YIN)
            # This is good for monophonic audio (single voice/instrument)
            f0, voiced_flag, voiced_probs = librosa.pyin(
                y,
                fmin=librosa.note_to_hz('C2'),  # Minimum frequency (C2 ~65 Hz)
                fmax=librosa.note_to_hz('C7'),  # Maximum frequency (C7 ~2093 Hz)
                frame_length=frame_length,
                hop_length=hop_length
            )
            
            # Convert frequencies to notes
            notes = []
            times = librosa.frames_to_time(np.arange(len(f0)), sr=sr, hop_length=hop_length)
            
            for i, (time, freq) in enumerate(zip(times, f0)):
                if not np.isnan(freq) and voiced_flag[i]:
                    note_name, octave = self.frequency_to_note(freq)
                    if note_name:
                        notes.append((time, note_name, octave, freq))
            
            return notes
            
        except Exception as e:
            raise Exception(f"Error extracting notes from audio: {str(e)}")
    
    def notes_to_midi(self, notes: List[Tuple[float, str, int, float]], 
                      output_path: str, tempo: int = 120) -> bool:
        """
        Convert notes to MIDI file.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            output_path: Path to save MIDI file
            tempo: Tempo in BPM
            
        Returns:
            True if successful, False otherwise
        """
        if not MIDIUTIL_AVAILABLE:
            raise ImportError("midiutil is required. Install with: pip install midiutil")
        
        try:
            # Create MIDI file
            midi = MIDIFile(1)  # One track
            track = 0
            time = 0
            channel = 0
            volume = 100
            
            midi.addTempo(track, time, tempo)
            
            # Convert note names to MIDI numbers
            note_to_midi = {
                'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5,
                'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11
            }
            
            # Group notes by time and convert to MIDI
            current_time = 0
            for time_sec, note_name, octave, freq in notes:
                # Convert time to beats (assuming tempo)
                time_beat = (time_sec * tempo) / 60.0
                
                # Calculate MIDI note number
                midi_note = (octave + 1) * 12 + note_to_midi[note_name]
                
                # Add note (duration = 0.5 beats)
                duration = 0.5
                midi.addNote(track, channel, midi_note, time_beat, duration, volume)
            
            # Save MIDI file
            with open(output_path, "wb") as output_file:
                midi.writeFile(output_file)
            
            return True
            
        except Exception as e:
            raise Exception(f"Error creating MIDI file: {str(e)}")
    
    def notes_to_text(self, notes: List[Tuple[float, str, int, float]]) -> str:
        """
        Convert notes to readable text format.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            
        Returns:
            Formatted text string
        """
        lines = []
        lines.append("Musical Notes Extracted from Audio\n")
        lines.append("=" * 50)
        lines.append(f"{'Time (s)':<12} {'Note':<8} {'Octave':<8} {'Frequency (Hz)':<15}")
        lines.append("-" * 50)
        
        for time, note_name, octave, freq in notes:
            lines.append(f"{time:<12.2f} {note_name:<8} {octave:<8} {freq:<15.2f}")
        
        lines.append("=" * 50)
        lines.append(f"\nTotal notes: {len(notes)}")
        
        return "\n".join(lines)
    
    def notes_to_json(self, notes: List[Tuple[float, str, int, float]]) -> str:
        """
        Convert notes to JSON format.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            
        Returns:
            JSON string
        """
        notes_data = [
            {
                "time": time,
                "note": note_name,
                "octave": octave,
                "frequency": freq,
                "full_note": f"{note_name}{octave}"
            }
            for time, note_name, octave, freq in notes
        ]
        
        return json.dumps(notes_data, indent=2)

    def notes_to_pdf(self, notes: List[Tuple[float, str, int, float]], output_path: str,
                     title: str = "Piano Note Sheet") -> bool:
        """
        Create a PDF note sheet summarizing the extracted notes.

        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            output_path: Path where the PDF will be saved
            title: Title to display on the PDF

        Returns:
            True if successful, False otherwise
        """
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab is required for PDF export. Install with: pip install reportlab")

        try:
            c = canvas.Canvas(output_path, pagesize=letter)
            width, height = letter
            margin = 0.75 * inch
            y = height - margin

            c.setFont("Helvetica-Bold", 18)
            c.drawString(margin, y, title)
            y -= 0.4 * inch

            c.setFont("Helvetica", 12)
            c.drawString(margin, y, "Extracted piano-friendly notes")
            y -= 0.3 * inch

            headers = ["#", "Time (s)", "Note", "Octave", "Frequency (Hz)"]
            col_widths = [0.5 * inch, 1.0 * inch, 1.0 * inch, 1.0 * inch, 1.5 * inch]

            def draw_header():
                nonlocal y
                c.setFont("Helvetica-Bold", 11)
                x = margin
                for header, width_col in zip(headers, col_widths):
                    c.drawString(x, y, header)
                    x += width_col + 0.2 * inch
                y -= 0.2 * inch
                c.line(margin, y, width - margin, y)
                y -= 0.15 * inch

            draw_header()
            c.setFont("Helvetica", 10)

            for idx, (time, note_name, octave, freq) in enumerate(notes, start=1):
                if y < margin:
                    c.showPage()
                    y = height - margin
                    draw_header()

                row_values = [
                    str(idx),
                    f"{time:.2f}",
                    note_name,
                    str(octave),
                    f"{freq:.2f}"
                ]

                x = margin
                for value, width_col in zip(row_values, col_widths):
                    c.drawString(x, y, value)
                    x += width_col + 0.2 * inch
                y -= 0.18 * inch

            c.showPage()
            c.save()
            return True
        except Exception as e:
            raise Exception(f"Error creating PDF: {str(e)}")
    
    def visualize_notes(self, notes: List[Tuple[float, str, int, float]], 
                        output_path: Optional[str] = None) -> Optional[object]:
        """
        Create a visualization of the musical notes.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            output_path: Optional path to save the visualization image
            
        Returns:
            Plotly figure object for display
        """
        try:
            import plotly.graph_objects as go
            from plotly.subplots import make_subplots
        except ImportError:
            raise ImportError("plotly is required. Install with: pip install plotly")
        
        if not notes:
            return None
        
        # Extract data
        times = [note[0] for note in notes]
        note_names = [note[1] for note in notes]
        octaves = [note[2] for note in notes]
        frequencies = [note[3] for note in notes]
        
        # Create full note names (e.g., "C4", "A#5")
        full_notes = [f"{name}{octave}" for name, octave in zip(note_names, octaves)]
        
        # Convert notes to MIDI numbers for visualization
        note_to_midi = {
            'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5,
            'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11
        }
        midi_numbers = [(octave + 1) * 12 + note_to_midi[name] for name, octave in zip(note_names, octaves)]
        
        # Create subplots: Piano Roll and Frequency over Time
        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Piano Roll - Musical Notes Over Time', 'Frequency Over Time'),
            vertical_spacing=0.15,
            row_heights=[0.6, 0.4]
        )
        
        # Piano Roll visualization
        # Create color map for different octaves
        colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8', '#F7DC6F', '#BB8FCE']
        note_colors = [colors[octave % len(colors)] for octave in octaves]
        
        # Add scatter plot for piano roll
        fig.add_trace(
            go.Scatter(
                x=times,
                y=midi_numbers,
                mode='markers',
                marker=dict(
                    size=10,
                    color=note_colors,
                    line=dict(width=1, color='black'),
                    opacity=0.7
                ),
                text=full_notes,
                hovertemplate='<b>%{text}</b><br>Time: %{x:.2f}s<br>MIDI: %{y}<extra></extra>',
                name='Notes'
            ),
            row=1, col=1
        )
        
        # Add horizontal lines for each MIDI note (piano keys)
        unique_midi = sorted(set(midi_numbers))
        for midi in unique_midi:
            fig.add_hline(
                y=midi,
                line_dash="dash",
                line_color="lightgray",
                opacity=0.3,
                row=1, col=1
            )
        
        # Frequency over time
        fig.add_trace(
            go.Scatter(
                x=times,
                y=frequencies,
                mode='lines+markers',
                marker=dict(size=5, color='#2E86AB'),
                line=dict(color='#2E86AB', width=2),
                name='Frequency',
                hovertemplate='Time: %{x:.2f}s<br>Frequency: %{y:.2f} Hz<extra></extra>'
            ),
            row=2, col=1
        )
        
        # Update layout
        fig.update_layout(
            height=700,
            title_text="Musical Notes Visualization",
            title_x=0.5,
            showlegend=False,
            hovermode='closest'
        )
        
        # Update y-axis for piano roll (show note names)
        note_labels = {}
        for midi in unique_midi:
            octave = (midi // 12) - 1
            note_idx = midi % 12
            note_name = self.NOTE_NAMES[note_idx]
            note_labels[midi] = f"{note_name}{octave}"
        
        fig.update_yaxes(
            title_text="MIDI Note Number",
            tickmode='array',
            tickvals=list(note_labels.keys()),
            ticktext=list(note_labels.values()),
            row=1, col=1
        )
        
        fig.update_xaxes(title_text="Time (seconds)", row=1, col=1)
        fig.update_yaxes(title_text="Frequency (Hz)", row=2, col=1)
        fig.update_xaxes(title_text="Time (seconds)", row=2, col=1)
        
        # Save if output path provided
        if output_path:
            try:
                fig.write_image(output_path)
            except Exception as e:
                print(f"Warning: Could not save image: {e}")
                print("Install kaleido for image export: pip install kaleido")
        
        return fig
    
    def create_note_sequence_chart(self, notes: List[Tuple[float, str, int, float]]) -> Optional[object]:
        """
        Create a simple note sequence bar chart.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            
        Returns:
            Plotly figure object
        """
        try:
            import plotly.graph_objects as go
        except ImportError:
            raise ImportError("plotly is required. Install with: pip install plotly")
        
        if not notes:
            return None
        
        # Group notes by their full name and count occurrences
        from collections import Counter
        full_notes = [f"{note[1]}{note[2]}" for note in notes]
        note_counts = Counter(full_notes)
        
        # Sort by frequency
        sorted_notes = sorted(note_counts.items(), key=lambda x: x[1], reverse=True)
        note_names = [note[0] for note in sorted_notes]
        counts = [note[1] for note in sorted_notes]
        
        # Create bar chart
        fig = go.Figure(data=[
            go.Bar(
                x=note_names,
                y=counts,
                marker_color='#4ECDC4',
                text=counts,
                textposition='auto',
            )
        ])
        
        fig.update_layout(
            title="Note Frequency Distribution",
            xaxis_title="Musical Notes",
            yaxis_title="Occurrence Count",
            height=400
        )
        
        return fig
    
    def create_piano_roll_sheet_music(self, notes: List[Tuple[float, str, int, float]]) -> Optional[object]:
        """
        Create a piano roll style visualization that looks like sheet music.
        Shows notes on a staff-like grid that pianists can read.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            
        Returns:
            Plotly figure object with staff-like visualization
        """
        try:
            import plotly.graph_objects as go
        except ImportError:
            raise ImportError("plotly is required. Install with: pip install plotly")
        
        if not notes:
            return None
        
        # Extract data
        times = [note[0] for note in notes]
        note_names = [note[1] for note in notes]
        octaves = [note[2] for note in notes]
        
        # Create full note names
        full_notes = [f"{name}{octave}" for name, octave in zip(note_names, octaves)]
        
        # Convert to MIDI numbers
        note_to_midi = {
            'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5,
            'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11
        }
        midi_numbers = [(octave + 1) * 12 + note_to_midi[name] for name, octave in zip(note_names, octaves)]
        
        # Create staff lines (every 12 semitones = one octave)
        min_midi = min(midi_numbers) if midi_numbers else 36
        max_midi = max(midi_numbers) if midi_numbers else 96
        
        # Round to octave boundaries
        min_octave = (min_midi // 12) * 12
        max_octave = ((max_midi // 12) + 1) * 12
        
        # Create figure
        fig = go.Figure()
        
        # Add staff lines (horizontal lines every 12 semitones = one octave)
        for midi in range(min_octave, max_octave + 1, 12):
            fig.add_hline(
                y=midi,
                line_dash="solid",
                line_color="black",
                line_width=2,
                opacity=0.5
            )
        
        # Add note lines (every semitone) - lighter lines for white keys
        for midi in range(min_octave, max_octave + 1):
            if midi % 12 in [0, 2, 4, 5, 7, 9, 11]:  # White keys (C, D, E, F, G, A, B)
                fig.add_hline(
                    y=midi,
                    line_dash="dot",
                    line_color="lightgray",
                    opacity=0.3
                )
        
        # Group notes by time to show duration
        from collections import defaultdict
        notes_by_time = defaultdict(list)
        for i, (time, note_name, octave, freq) in enumerate(notes):
            rounded_time = round(time * 4) / 4  # Quarter note resolution
            notes_by_time[rounded_time].append((midi_numbers[i], full_notes[i], time))
        
        # Create note rectangles (like note heads on staff)
        for time_group in sorted(notes_by_time.keys()):
            for midi, full_note, orig_time in notes_by_time[time_group]:
                # Create a rectangle for each note
                fig.add_shape(
                    type="rect",
                    x0=time_group - 0.1,
                    x1=time_group + 0.1,
                    y0=midi - 0.5,
                    y1=midi + 0.5,
                    fillcolor="black",
                    line=dict(color="black", width=1),
                    opacity=0.8
                )
        
        # Add scatter for note labels
        fig.add_trace(
            go.Scatter(
                x=times,
                y=midi_numbers,
                mode='markers+text',
                marker=dict(
                    size=15,
                    color='black',
                    symbol='square',
                    line=dict(width=1, color='white')
                ),
                text=full_notes,
                textposition="middle right",
                textfont=dict(size=10, color='black'),
                hovertemplate='<b>%{text}</b><br>Time: %{x:.2f}s<br>MIDI: %{y}<extra></extra>',
                name='Notes'
            )
        )
        
        # Create note name labels for Y-axis
        note_labels = {}
        for midi in range(min_octave, max_octave + 1):
            octave = (midi // 12) - 1
            note_idx = midi % 12
            note_name = self.NOTE_NAMES[note_idx]
            note_labels[midi] = f"{note_name}{octave}"
        
        # Update layout to look like sheet music
        fig.update_layout(
            height=600,
            title="Sheet Music View (Piano Reading Format)",
            title_x=0.5,
            showlegend=False,
            hovermode='closest',
            xaxis=dict(
                title="Time (seconds)",
                showgrid=True,
                gridcolor='lightgray',
                gridwidth=1
            ),
            yaxis=dict(
                title="Musical Notes (Staff)",
                tickmode='array',
                tickvals=list(range(min_octave, max_octave + 1, 1)),
                ticktext=[note_labels.get(i, '') for i in range(min_octave, max_octave + 1)],
                showgrid=True,
                gridcolor='lightgray',
                gridwidth=0.5,
                range=[min_octave - 2, max_octave + 2]
            ),
            plot_bgcolor='white',
            paper_bgcolor='white'
        )
        
        return fig
    
    def create_text_staff(self, notes: List[Tuple[float, str, int, float]]) -> str:
        """
        Create a text-based musical staff representation.
        This is a fallback when music21 is not available or fails.
        
        Args:
            notes: List of (time, note_name, octave, frequency) tuples
            
        Returns:
            Text representation of the staff
        """
        # Group notes by time
        from collections import defaultdict
        notes_by_time = defaultdict(list)
        
        for time, note_name, octave, freq in notes:
            rounded_time = round(time * 2) / 2  # Half-second resolution
            notes_by_time[rounded_time].append((note_name, octave))
        
        # Create staff representation
        lines = []
        lines.append("=" * 80)
        lines.append("MUSICAL STAFF NOTATION (Piano Reading Format)")
        lines.append("=" * 80)
        lines.append("")
        lines.append("Treble Clef (Right Hand) / Bass Clef (Left Hand)")
        lines.append("")
        lines.append("Time    | Notes (Octave)")
        lines.append("-" * 80)
        
        for time in sorted(notes_by_time.keys()):
            note_data = notes_by_time[time]
            note_strings = [f"{name}{octave}" for name, octave in note_data]
            notes_str = ", ".join(note_strings)
            lines.append(f"{time:6.2f}s | {notes_str}")
        
        lines.append("-" * 80)
        lines.append("")
        lines.append("Note: This is a simplified representation.")
        lines.append("For full sheet music, install music21: pip install music21")
        
        return "\n".join(lines)

