#!/usr/bin/env python3
"""
Fast, Lightweight Speech-to-Text System using API
No local models - uses cloud API for maximum speed and efficiency.
"""

import os
import sys
import argparse
import time
from typing import Optional, Dict, Any

try:
    import requests
    from openai import OpenAI
except ImportError as e:
    print(f"✗ Missing required package: {e}")
    print("  Please install: pip install -r requirements_fast.txt")
    sys.exit(1)


class FastAPITranscriber:
    """
    Fast API-based transcriber using OpenAI Whisper API.
    No local models - all processing happens in the cloud.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the API transcriber.
        
        Args:
            api_key: OpenAI API key (or set OPENAI_API_KEY environment variable)
        """
        # Get API key from parameter or environment
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        if not self.api_key:
            print("✗ OpenAI API key not found!")
            print("  Set it as: export OPENAI_API_KEY='your-key-here'")
            print("  Or pass it with: --api-key 'your-key-here'")
            sys.exit(1)
        
        # Initialize OpenAI client
        self.client = OpenAI(api_key=self.api_key)
        print("🚀 API transcriber initialized (no local models needed)")
    
    def transcribe_file(
        self,
        audio_path: str,
        language: Optional[str] = None,
        timestamps: bool = False
    ) -> Dict[str, Any]:
        """
        Transcribe audio file using API.
        
        Args:
            audio_path: Path to audio file
            language: Language code ("ar" for Arabic, "en" for English, None for auto)
            timestamps: Whether to include timestamps
            
        Returns:
            Dictionary with transcription results
        """
        if not os.path.exists(audio_path):
            print(f"✗ File not found: {audio_path}")
            sys.exit(1)
        
        print(f"🎵 Transcribing: {audio_path}")
        print(f"⚙️  Using API (no local processing)")
        
        start_time = time.time()
        
        try:
            # Open audio file
            with open(audio_path, "rb") as audio_file:
                # Call OpenAI Whisper API
                transcript = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language=language,  # None = auto-detect
                    response_format="verbose_json" if timestamps else "text",
                    timestamp_granularities=["word"] if timestamps else None
                )
            
            transcription_time = time.time() - start_time
            
            # Extract results based on response format
            if timestamps and isinstance(transcript, dict):
                text = transcript.get("text", "").strip()
                detected_language = transcript.get("language", "unknown")
                segments = transcript.get("words", []) if "words" in transcript else []
            else:
                # Simple text response
                text = str(transcript).strip() if not isinstance(transcript, dict) else transcript.get("text", "").strip()
                detected_language = "auto-detected"
                segments = []
            
            print(f"✓ Transcription completed in {transcription_time:.2f} seconds")
            print(f"📊 Detected language: {detected_language}")
            print(f"📝 Text length: {len(text)} characters")
            
            # Build result dictionary
            output = {
                "text": text,
                "language": detected_language,
                "duration": transcription_time
            }
            
            # Add timestamps if requested
            if timestamps and segments:
                output["segments"] = segments
            
            return output
            
        except Exception as e:
            print(f"✗ Transcription error: {e}")
            if "api_key" in str(e).lower() or "authentication" in str(e).lower():
                print("  Check your API key is correct")
            elif "rate_limit" in str(e).lower():
                print("  Rate limit exceeded - please wait and try again")
            import traceback
            traceback.print_exc()
            sys.exit(1)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Fast API-based speech-to-text transcription (no local models)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python transcribe.py audio/song.mp3
  python transcribe.py audio/song.mp3 --timestamps
  python transcribe.py audio/song.mp3 --language ar
  python transcribe.py audio/song.mp3 --api-key sk-...
  
Environment Variable:
  export OPENAI_API_KEY='your-api-key-here'
        """
    )
    
    parser.add_argument(
        "audio_file",
        type=str,
        help="Path to audio file to transcribe"
    )
    
    parser.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="OpenAI API key (or set OPENAI_API_KEY environment variable)"
    )
    
    parser.add_argument(
        "--language",
        type=str,
        default=None,
        choices=["ar", "en"],
        help="Language code: 'ar' for Arabic, 'en' for English (default: auto-detect)"
    )
    
    parser.add_argument(
        "--timestamps",
        action="store_true",
        help="Include word-level timestamps in output"
    )
    
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output file path (default: print to stdout)"
    )
    
    args = parser.parse_args()
    
    # Initialize transcriber
    transcriber = FastAPITranscriber(api_key=args.api_key)
    
    # Transcribe
    result = transcriber.transcribe_file(
        args.audio_file,
        language=args.language,
        timestamps=args.timestamps
    )
    
    # Format output
    output_text = result["text"]
    
    if args.timestamps and "segments" in result:
        output_lines = ["=== Transcription with Timestamps ===\n"]
        for seg in result["segments"]:
            start = seg.get("start", 0)
            end = seg.get("end", 0)
            word = seg.get("word", "").strip()
            output_lines.append(f"[{start:.2f}s - {end:.2f}s] {word}")
        output_text = "\n".join(output_lines)
    
    # Save or print output
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output_text)
        print(f"\n✓ Output saved to: {args.output}")
    else:
        print("\n" + "="*60)
        print("TRANSCRIPTION RESULT:")
        print("="*60)
        print(output_text)
        print("="*60)
    
    # Print statistics
    print(f"\n📊 Statistics:")
    print(f"   Language: {result.get('language', 'unknown')}")
    print(f"   Processing time: {result.get('duration', 0):.2f} seconds")
    print(f"   API-based (no local models)")


if __name__ == "__main__":
    main()
