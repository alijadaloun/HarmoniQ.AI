import os
import io
import json
import tempfile
from typing import Dict, Any

import numpy as np
from dotenv import load_dotenv

from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent

# =============================
#  OPTIONAL AUDIO LIBRARIES
# =============================
try:
    import librosa
    import soundfile as sf
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False

# =============================
#  OPTIONAL HUGGINGFACE STUFF
# =============================
try:
    from transformers import pipeline
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False

# =============================
#  ENV
# =============================
load_dotenv()


# =============================
#  LLM FACTORY
# =============================
def create_llm():
    """
    Create an LLM using available credentials.
    Prefers Gemini if GEMINI_API_KEY is set, otherwise OpenAI.
    """
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    if gemini_key:
        return ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            api_key=gemini_key,
            temperature=0.0,
        )
    elif openai_key:
        return ChatOpenAI(
            model="gpt-4o-mini",
            api_key=openai_key,
            temperature=0.0,
        )
    else:
        return None

def classify_mood(audio_file: bytes, file_format: str = "wav") -> Dict[str, Any]:
    if not AUDIO_AVAILABLE:
        return {"error": "Audio libraries missing"}

    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{file_format}") as tmp:
            tmp.write(audio_file)
            tmp_path = tmp.name

        y, sr = librosa.load(tmp_path, sr=22050, duration=30, mono=True)
        if len(y) < sr * 2:
            return {"error": "Audio too short"}

        rms = librosa.feature.rms(y=y)[0]
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)

        avg_rms = float(np.mean(rms))
        raw_onset = float(np.mean(onset_env))
        raw_mfcc_var = float(np.var(mfcc))

        centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
        bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr)[0]

        avg_centroid = float(np.mean(centroid))
        avg_bandwidth = float(np.mean(bandwidth))
        zcr = float(np.mean(librosa.feature.zero_crossing_rate(y)[0]))

        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        tempo = float(tempo)

        # ---------- High-level categorical descriptors ----------

        # Tempo label
        if tempo < 80:
            tempo_label = "slow"
        elif tempo < 120:
            tempo_label = "moderate"
        else:
            tempo_label = "fast"

        # Loudness / dynamics (robust normalization)
        rms_p10 = float(np.percentile(rms, 10))
        rms_p90 = float(np.percentile(rms, 90))
        rms_norm = (avg_rms - rms_p10) / (rms_p90 - rms_p10 + 1e-9)
        rms_norm = float(np.clip(rms_norm, 0.0, 1.0))

        if rms_norm < 0.3:
            dynamic_profile = "soft"
        elif rms_norm < 0.7:
            dynamic_profile = "medium"
        else:
            dynamic_profile = "strong"

        # Onset / rhythmic activity
        onset_energy = float(np.log1p(raw_onset))
        onset_median = float(np.median(onset_env))
        onset_norm = onset_energy / (onset_median + 1e-9)
        onset_norm = float(np.clip(onset_norm, 0.0, 3.0))

        if onset_norm < 0.8:
            rhythmic_profile = "smooth"
        elif onset_norm < 1.6:
            rhythmic_profile = "groovy"
        else:
            rhythmic_profile = "driving"

        # Timbre (brightness)
        timbre_score = float(
            0.65 * (avg_centroid / 3000.0) +
            0.35 * (avg_bandwidth / 4000.0)
        )

        if timbre_score < 0.45:
            timbre = "dark"
        elif timbre_score < 0.75:
            timbre = "neutral"
        else:
            timbre = "bright"

        # Texture density (harmonic/texture complexity)
        mfcc_var_log = float(np.log1p(raw_mfcc_var))
        if mfcc_var_log < 6.0:
            texture_density = "sparse"
        elif mfcc_var_log < 8.5:
            texture_density = "medium"
        else:
            texture_density = "dense"

        # Expression (using HF model if available)
        expression = "unknown"
        if HF_AVAILABLE:
            try:
                emo = pipeline(
                    "audio-classification",
                    model="MIT/ast-finetuned-audioset-10-10-0.4593",
                    device=-1
                )
                top = emo(tmp_path)[0]
                tag = top["label"].lower()

                if any(x in tag for x in ["choir", "vocal", "sing", "speech"]):
                    expression = "vocal"
                elif any(x in tag for x in ["instrument", "guitar", "piano", "string"]):
                    expression = "instrumental"
                elif any(x in tag for x in ["drum", "beat", "percussion"]):
                    expression = "rhythmic"
                elif "ambient" in tag:
                    expression = "ambient"
                else:
                    expression = "mixed"
            except:
                expression = "unknown"

        # Quick human-friendly tags (for playlist / use-case thinking)
        tags = []

        if tempo_label == "slow":
            tags.append("slow-paced")
        elif tempo_label == "moderate":
            tags.append("mid-tempo")
        else:
            tags.append("fast-tempo")

        if dynamic_profile == "soft":
            tags.append("gentle-dynamics")
        elif dynamic_profile == "strong":
            tags.append("powerful-dynamics")

        if rhythmic_profile == "smooth":
            tags.append("smooth-flow")
        elif rhythmic_profile == "groovy":
            tags.append("rhythmic-groove")
        else:
            tags.append("driving-rhythm")

        if timbre == "dark":
            tags.append("warm-dark-tone")
        elif timbre == "bright":
            tags.append("bright-edgy-tone")

        if texture_density == "sparse":
            tags.append("minimal-texture")
        elif texture_density == "dense":
            tags.append("rich-texture")

        if expression != "unknown":
            tags.append(f"{expression}-focused")

        # Summary block for the LLM / UI
        summary = {
            "tempo_bpm": tempo,
            "tempo_label": tempo_label,
            "dynamic_profile": dynamic_profile,
            "rhythmic_profile": rhythmic_profile,
            "timbre": timbre,
            "texture_density": texture_density,
            "expression": expression,
        }

        # Low-level features for more advanced analysis
        features = {
            "tempo": tempo,
            "avg_rms": avg_rms,
            "onset_energy_log": onset_energy,
            "mfcc_variance_log": mfcc_var_log,
            "spectral_centroid": avg_centroid,
            "spectral_bandwidth": avg_bandwidth,
            "zcr": zcr,
            "rms_norm": rms_norm,
            "onset_norm": onset_norm,
        }

        return {
            "timbre": timbre,
            "expression": expression,
            "summary": summary,
            "tags": tags,
            "features": features,
        }

    except Exception as e:
        return {"error": str(e)}

    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

# =============================
#  LANGCHAIN TOOL
# =============================
@tool
def mood_classifier_tool(input_path: str = "sound.wav") -> str:
    """
    Classify the mood of a local audio file.

    Args:
        input_path: Path to the audio file on disk (default: 'sound.wav')

    Returns:
        JSON string with mood tags, confidence, and extracted features.
    """
    if not os.path.exists(input_path):
        return json.dumps({
            "mood_tags": ["error"],
            "confidence": 0.0,
            "error": f"File '{input_path}' does not exist."
        })

    # Infer file format from extension (default to 'wav')
    ext = os.path.splitext(input_path)[1].lower().lstrip(".") or "wav"

    with open(input_path, "rb") as f:
        audio_bytes = f.read()

    result = classify_mood(audio_bytes, file_format=ext)

    # Return as JSON string so the agent can consume it cleanly
    return json.dumps(result)


# =============================
#  MAIN: LLM + AGENT + FILE OUTPUT
# =============================
def __main__():
    llm = create_llm()
    if not llm:
        print("Error: No LLM configured. Please set OPENAI_API_KEY or GEMINI_API_KEY in .env file.")
        return None

    if not os.path.exists("sound.wav"):
        print("Error: 'sound.wav' not found in current directory.")
        return None

    # Create agent with mood classification tool
    agent = create_agent(llm, tools=[mood_classifier_tool])

    system_msg = SystemMessage(
        content=(
        "You are an expert music analyst and composer-friendly assistant. "
        "You analyze the acoustic profile of an audio file using the tool "
        "'mood_classifier_tool', which actually returns a detailed acoustic and musical characterization.\n\n"
        "TOOL BEHAVIOR AND CALLING RULES:\n"
        "1. When the user gives you a file path, you MUST call the tool exactly as:\n"
        "   mood_classifier_tool(input_path=<the exact path provided>)\n"
        "2. Do NOT modify, shorten, or reinterpret the path.\n"
        "3. Do NOT assume 'sound.wav'. Always use the path provided by the user.\n"
        "4. If the user says: 'file is here: /tmp/abc123.mp3', you must call:\n"
        "   mood_classifier_tool(input_path='/tmp/abc123.mp3').\n\n"
        "INTERPRETING THE TOOL OUTPUT:\n"
        "The tool returns a JSON object with at least these keys:\n"
        "- 'timbre': one of 'dark', 'neutral', 'bright'.\n"
        "- 'expression': one of 'vocal', 'instrumental', 'rhythmic', 'ambient', 'mixed', or 'unknown'.\n"
        "- 'summary': a dict that includes:\n"
        "    - 'tempo_bpm': numeric tempo in BPM.\n"
        "    - 'tempo_label': 'slow', 'moderate', or 'fast'.\n"
        "    - 'dynamic_profile': 'soft', 'medium', or 'strong'.\n"
        "    - 'rhythmic_profile': 'smooth', 'groovy', or 'driving'.\n"
        "    - 'timbre': same as top-level timbre.\n"
        "    - 'texture_density': 'sparse', 'medium', or 'dense'.\n"
        "    - 'expression': same as top-level expression.\n"
        "- 'tags': a list of short descriptors like 'slow-paced', 'rich-texture', 'rhythmic-groove', etc.\n"
        "- 'features': a dict of numeric DSP features (tempo, rms, spectral_centroid, etc.).\n\n"
        "YOUR JOB WHEN EXPLAINING RESULTS:\n"
        "1. Write in clear, non-technical musical language (imagine you are talking to a composer or content creator "
        "with no DSP or machine learning background).\n"
        "2. Explain EACH of the high-level categories:\n"
        "   - Tempo and tempo_label: what does this BPM and label mean for musical pacing and feel?\n"
        "   - Dynamic_profile: what does 'soft', 'medium', or 'strong' tell us about loudness and impact?\n"
        "   - Rhythmic_profile: what does 'smooth', 'groovy', or 'driving' imply about rhythmic motion?\n"
        "   - Timbre: what does 'dark', 'neutral', or 'bright' mean for tone color and instrumentation?\n"
        "   - Texture_density: what does 'sparse', 'medium', or 'dense' say about how many layers or instruments "
        "are active?\n"
        "   - Expression: does the track feel vocal-focused, instrumental, rhythm-driven, ambient, or mixed?\n"
        "3. Use the 'tags' list to summarize the character in a compact way (e.g., 'slow-paced, warm-dark-tone, "
        "rich-texture').\n"
        "4. Then, based on the whole profile, propose 2–4 concrete use cases for this track, such as:\n"
        "   - 'Background music for a reflective scene in a short film.'\n"
        "   - 'Intro music for a tech podcast.'\n"
        "   - 'Energetic track for a workout montage.'\n"
        "   Tailor these suggestions to the actual tempo, dynamics, timbre, and texture.\n"
        "5. Avoid DSP jargon like 'MFCC', 'spectral centroid', or 'zero-crossing rate'. If you need to refer to "
        "features, translate them to musical concepts (brightness, warmth, density, etc.).\n\n"
        "STYLE GUIDELINES:\n"
        "- Be specific, not generic.\n"
        "- Do not just restate numbers; interpret them musically.\n"
        "- Structure your answer into short sections or bullet points so it is easy to skim.\n"
        "- Never invent details that are not implied by the acoustic profile.\n"
        )
    )



    user_msg = HumanMessage(
        content=(
            "We have an audio file called 'sound.wav' in the current folder. "
            "Please classify the mood of the audio file using your tools and save the result "
            "as 'mood_analysis.json'. Then briefly describe what you did in a few sentences."
        )
    )

    print("Sending request to agent...")

    result = agent.invoke({"messages": [system_msg, user_msg]})
    messages = result["messages"]

    json_output = None
    llm_text_output = None

    # Extract tool JSON result + final LLM explanation
    for msg in messages:
        # Tool output from mood_classifier_tool
        if getattr(msg, "type", None) == "tool" and getattr(msg, "name", "") == "mood_classifier_tool":
            json_output = msg.content

        # Last AI message with explanation
        if getattr(msg, "type", None) == "ai" and msg.content:
            llm_text_output = msg.content

    # Write JSON analysis if available
    if json_output:
        try:
            # Validate it's valid JSON
            parsed = json.loads(json_output)
            with open("mood_analysis.json", "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2)
            print("✔ Mood JSON saved → mood_analysis.json")
        except json.JSONDecodeError:
            # If tool returned something non-JSON, still save raw
            with open("mood_analysis.json", "w", encoding="utf-8") as f:
                f.write(json_output)
            print("⚠ Tool output was not valid JSON; saved raw text to mood_analysis.json")

    # Save LLM explanation
    if llm_text_output:
        with open("mood_explanation.txt", "w", encoding="utf-8") as f:
            f.write(llm_text_output)
        print("✔ LLM explanation saved → mood_explanation.txt")

    print("\nDone.")
    return llm_text_output


if __name__ == "__main__":
    __main__()
