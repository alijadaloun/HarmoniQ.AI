import os
import json
import tempfile
import streamlit as st

from langchain_core.messages import SystemMessage, HumanMessage
from langchain.agents import create_agent

# Import your backend functions
from mood_classifier import create_llm, mood_classifier_tool   # keep same import


# ================================
#         PAGE CONFIG
# ================================
st.set_page_config(
    page_title="🎵 Acoustic Profile Analyzer",
    page_icon="🎧",
    layout="wide",
)

st.markdown("""
# 🎵 Acoustic Profile Analyzer  
Upload any short audio clip, and the agent will analyze its **energy level**, **timbre**, and **acoustic characteristics** using  
**LangChain + your acoustic analysis tool**.

---
""")

# ================================
#           SIDEBAR
# ================================
with st.sidebar:
    st.header("⚙ Settings")

    st.info("This app uses your local LLM agent and the acoustic analysis tool.\n"
            "Make sure `.env` contains your API keys.")

    if st.button("Clear Output"):
        st.cache_data.clear()
        st.experimental_rerun()

# ================================
#     AUDIO UPLOAD SECTION
# ================================
uploaded_audio = st.file_uploader(
    "Upload an audio file to analyze:",
    type=["wav", "mp3", "ogg", "flac"],
    accept_multiple_files=False
)

if uploaded_audio:
    st.audio(uploaded_audio, format="audio/wav")

    # Save temp audio
    with tempfile.NamedTemporaryFile(delete=False, suffix=uploaded_audio.name) as tmp:
        tmp.write(uploaded_audio.read())
        temp_audio_path = tmp.name

    st.success(f"Uploaded: {uploaded_audio.name}")


# ================================
#       RUN ANALYSIS BUTTON
# ================================
run = st.button("🔍 Analyze Acoustic Profile", type="primary")

if run:
    if not uploaded_audio:
        st.error("Please upload an audio file first.")
        st.stop()

    with st.spinner("Running agent… This may take a few seconds ⏳"):
        llm = create_llm()
        if not llm:
            st.error("❌ No LLM configured. Set OPENAI_API_KEY or GEMINI_API_KEY in .env.")
            st.stop()

        # Create agent with your tool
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
            content=f"The audio file is located at '{temp_audio_path}'. "
            f"Analyze its acoustic profile using mood_classifier_tool(input_path='{temp_audio_path}')."
        )

        result = agent.invoke({"messages": [system_msg, user_msg]})

        # Extract tool output + LLM explanation
        messages = result["messages"]

        json_output = None
        explanation = None

        # Extract tool output and final AI explanation
        for msg in messages:
            if getattr(msg, "type", None) == "tool" and msg.name == "mood_classifier_tool":
                json_output = msg.content

            # Get the last AI message (final explanation after tool execution)
            if getattr(msg, "type", None) == "ai" and getattr(msg, "content", None):
                explanation = msg.content
        
        # Convert explanation to string format if needed (before display)
        explanation_text = None
        if explanation:
            if isinstance(explanation, list):
                # Handle list of content blocks (common in LangChain)
                text_parts = []
                for item in explanation:
                    if isinstance(item, dict):
                        # Extract text from dict blocks like {'type': 'text', 'text': '...'}
                        if "text" in item:
                            text_parts.append(str(item["text"]))
                        elif isinstance(item.get("content"), str):
                            text_parts.append(str(item["content"]))
                        else:
                            # Skip non-text dict items or convert if needed
                            pass
                    elif isinstance(item, str):
                        text_parts.append(item)
                    else:
                        text_parts.append(str(item))
                explanation_text = "\n".join(text_parts) if text_parts else None
            elif isinstance(explanation, dict):
                # Handle dict with 'text' key
                if "text" in explanation:
                    explanation_text = str(explanation["text"])
                elif "content" in explanation:
                    explanation_text = str(explanation["content"])
                else:
                    # Try to find any string value in the dict
                    for key, value in explanation.items():
                        if isinstance(value, str) and key != "type":
                            explanation_text = value
                            break
                    if not explanation_text:
                        explanation_text = None  # Don't show dict representation
            elif isinstance(explanation, str):
                # It's already a string - check if it looks like a dict string
                explanation_text = explanation
            else:
                # For any other type, convert to string
                explanation_text = str(explanation)

    # ================================
    #         DISPLAY RESULTS
    # ================================
    st.subheader("🎨 Acoustic Profile Result")

    if json_output:
        try:
            parsed = json.loads(json_output)
            
            # Display visual fields as code blocks
            col1, col2 = st.columns(2)
            
            with col1:
                if "timbre" in parsed:
                    st.markdown("### 🎨 Timbre")
                    st.code(parsed['timbre'], language="text")
                elif "summary" in parsed and "timbre" in parsed["summary"]:
                    st.markdown("### 🎨 Timbre")
                    st.code(parsed["summary"]['timbre'], language="text")
            
            with col2:
                if "energy_level" in parsed:
                    st.markdown("### ⚡ Energy Level")
                    st.code(parsed['energy_level'], language="text")
            
            # Display summary fields as code blocks
            if "summary" in parsed:
                st.markdown("---")
                st.markdown("### 📊 Acoustic Summary")
                
                summary_cols = st.columns(2)
                
                with summary_cols[0]:
                    if "tempo_bpm" in parsed["summary"]:
                        st.markdown("**Tempo:**")
                        st.code(f"{parsed['summary']['tempo_bpm']:.1f} BPM ({parsed['summary'].get('tempo_label', 'N/A')})", language="text")
                    
                    if "dynamic_profile" in parsed["summary"]:
                        st.markdown("**Dynamic Profile:**")
                        st.code(parsed["summary"]["dynamic_profile"], language="text")
                    
                    if "rhythmic_profile" in parsed["summary"]:
                        st.markdown("**Rhythmic Profile:**")
                        st.code(parsed["summary"]["rhythmic_profile"], language="text")
                
                with summary_cols[1]:
                    if "texture_density" in parsed["summary"]:
                        st.markdown("**Texture Density:**")
                        st.code(parsed["summary"]["texture_density"], language="text")
                    
                    if "tags" in parsed and parsed["tags"]:
                        st.markdown("**Tags:**")
                        tags_str = ", ".join(parsed["tags"])
                        st.code(tags_str, language="text")
            
            # Collapsible full JSON view
            with st.expander("📋 View Full JSON Data", expanded=False):
                st.json(parsed)

        except Exception as e:
            st.warning(f"The tool returned non-JSON output: {str(e)}")
            st.text(json_output)

    if explanation_text:
        st.markdown("---")
        st.subheader("🧠 LLM Interpretation")
        # Use markdown for better formatting of LLM response
        st.markdown(explanation_text)    

    # ================================
    #       DOWNLOAD BUTTONS
    # ================================

    if json_output:
        st.download_button(
            label="📥 Download Acoustic Profile JSON",
            data=json_output,
            file_name="acoustic_profile.json",
            mime="application/json"
        )

    if explanation_text:
        st.download_button(
            label="📥 Download Interpretation",
            data=explanation_text,
            file_name="acoustic_interpretation.txt",
            mime="text/plain"
        )

    st.success("Done! 🎉")
