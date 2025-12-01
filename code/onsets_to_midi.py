"""
Utilities for converting audio to MIDI using Magenta's Onsets & Frames model.
"""

import os
import subprocess
from typing import Optional

import librosa
import soundfile as sf


def audio_to_midi(
    audio_path: str,
    output_dir: str,
    infer_script: Optional[str] = None,
    model_dir: Optional[str] = None
) -> str:
    """
    Convert an audio file to a MIDI file using Magenta's Onsets & Frames infer.py.

    Args:
        audio_path: Path to the input audio file (any format supported by librosa).
        output_dir: Directory where temporary and output files will be written.
        infer_script: Optional path to infer.py. If not provided, uses the
            ONSETS_FRAMES_INFER_SCRIPT environment variable.
        model_dir: Optional model directory / checkpoint dir.
            If not provided, uses ONSETS_FRAMES_MODEL_DIR env variable.

    Returns:
        Path to the generated MIDI file.

    Raises:
        FileNotFoundError: If audio file or infer script/model dir not found.
        RuntimeError: If the infer script fails to execute.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    infer_script = infer_script or os.getenv("ONSETS_FRAMES_INFER_SCRIPT")
    if not infer_script or not os.path.exists(infer_script):
        raise FileNotFoundError(
            "infer.py script not found. Set ONSETS_FRAMES_INFER_SCRIPT env var or pass infer_script."
        )

    model_dir = model_dir or os.getenv("ONSETS_FRAMES_MODEL_DIR")
    if not model_dir:
        raise FileNotFoundError(
            "Model directory not provided. Set ONSETS_FRAMES_MODEL_DIR env var or pass model_dir."
        )

    os.makedirs(output_dir, exist_ok=True)

    processed_wav = os.path.join(output_dir, "input_mono_16k.wav")
    midi_output = os.path.join(output_dir, "prediction.mid")

    # Convert to mono WAV at 16 kHz
    audio, _ = librosa.load(audio_path, sr=16000, mono=True)
    sf.write(processed_wav, audio, 16000)

    cmd = [
        "python",
        infer_script,
        "--model_dir", model_dir,
        "--audio_file", processed_wav,
        "--output_file", midi_output,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"Onsets & Frames inference failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    if not os.path.exists(midi_output):
        raise FileNotFoundError("Inference completed but MIDI output was not created.")

    return midi_output

