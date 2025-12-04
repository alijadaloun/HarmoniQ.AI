# Code Directory Cleanup Report

## Analysis Date
Generated after analyzing all files in the `code/` directory.

---

## ✅ FILES CURRENTLY IN USE (DO NOT DELETE)

### Core Application Files
- **app.py** - Main Streamlit application (actively used)
- **music_tools.py** - LangChain tool wrappers (imported by app.py)
- **music_chatbot.py** - Database chatbot (imported by music_tools.py)
- **music_chatbot_youtube.py** - YouTube processing (imported by music_tools.py)
- **piano_extraction.py** - Piano extraction functionality (imported by music_tools.py)
- **audio_transcription.py** - Audio transcription (imported by music_tools.py, music_chatbot.py)
- **lyrics_translation.py** - Lyrics translation (imported by music_chatbot.py)
- **pdf_generator.py** - PDF generation (imported by music_chatbot.py)
- **mood_classifier.py** - Mood classification tool (imported by music_tools.py)

### Configuration Files
- **requirements.txt** - Python dependencies (required)
- **env.example** - Environment variable template (useful for setup)

### Data Directories (KEEP)
- **pdfs/** - Contains music theory PDFs used by RAG chatbot (required)
- **vector_db/** - Contains FAISS index and metadata for RAG (required)
- **input_notes/** - Contains test/example PDF (may be used for testing)

---

## ❌ FILES THAT CAN BE SAFELY REMOVED

### 1. **streamlit_app.py** - ⚠️ DUPLICATE/OLD VERSION
   - **Status**: Appears to be an older or alternative version of `app.py`
   - **Reason**: You're currently using `app.py` as the main application
   - **Action**: **SAFE TO DELETE** (unless you need it as a backup)
   - **Size**: Large file (~1156 lines)

### 2. **transcribe.py** - ⚠️ STANDALONE SCRIPT
   - **Status**: Standalone CLI script for audio transcription
   - **Reason**: Not imported by any other file; uses OpenAI API directly
   - **Action**: **SAFE TO DELETE** if you don't need CLI transcription
   - **Note**: Functionality may be covered by `audio_transcription.py`

### 3. **voice_to_notes.py** - ⚠️ UNUSED MODULE
   - **Status**: Not imported anywhere in the codebase
   - **Reason**: Appears to be an alternative implementation for voice-to-notes
   - **Action**: **SAFE TO DELETE** (functionality covered by `piano_extraction.py`)

### 4. **profile_analyzer.py** - ⚠️ STANDALONE STREAMLIT APP
   - **Status**: Separate Streamlit application for acoustic profile analysis
   - **Reason**: Not imported by `app.py`; standalone app
   - **Action**: **SAFE TO DELETE** if functionality is integrated into main app
   - **Note**: Uses `mood_classifier.py` which is already used by main app

### 5. **pdf_to_piano_sheet.py** - ⚠️ STANDALONE UTILITY
   - **Status**: Standalone script for converting PDF notes to sheet music
   - **Reason**: Not imported anywhere; has hardcoded paths
   - **Action**: **SAFE TO DELETE** if not needed as a utility script
   - **Note**: Contains hardcoded MuseScore paths (Windows-specific)

### 6. **onsets_to_midi.py** - ⚠️ ONLY USED BY OLD APP
   - **Status**: Only imported by `streamlit_app.py` (old version)
   - **Reason**: Not used by current `app.py`
   - **Action**: **SAFE TO DELETE** if you remove `streamlit_app.py`

---

## 🗑️ DIRECTORIES TO CLEAN

### 1. **__pycache__/** - Python Cache
   - **Status**: Auto-generated Python bytecode cache
   - **Action**: **SAFE TO DELETE** (will be regenerated automatically)
   - **Command**: `rm -rf __pycache__` (Linux/Mac) or `rmdir /s __pycache__` (Windows)

---

## 📋 RECOMMENDED CLEANUP ACTIONS

### High Priority (Safe to Remove)
1. Delete `streamlit_app.py` (if you're sure `app.py` is the main app)
2. Delete `__pycache__/` directory
3. Delete `voice_to_notes.py` (unused)

### Medium Priority (Review First)
4. Delete `transcribe.py` (if CLI transcription not needed)
5. Delete `profile_analyzer.py` (if functionality integrated into main app)
6. Delete `pdf_to_piano_sheet.py` (if not used as utility)
7. Delete `onsets_to_midi.py` (if removing streamlit_app.py)

### Low Priority (Keep for Now)
- Keep `input_notes/` if used for testing
- Keep all files in `pdfs/` and `vector_db/` (required for RAG)

---

## 🔍 VERIFICATION STEPS

Before deleting files, verify:
1. Run your main application (`app.py`) to ensure it works
2. Test all features to confirm nothing breaks
3. Check if any deleted files are referenced in documentation
4. Consider moving important files to a backup folder first

---

## 📊 SUMMARY

**Total Files Analyzed**: ~20 Python files
**Files Safe to Delete**: 6-7 files
**Estimated Space Saved**: ~50-100 KB (code files)
**Cache to Remove**: `__pycache__/` (varies in size)

**Main Application**: `app.py` (keep this!)
**Core Dependencies**: All files imported by `music_tools.py` (keep these!)

---

## ⚠️ IMPORTANT NOTES

1. **Backup First**: Before deleting, consider creating a backup or using version control (git)
2. **Test After Cleanup**: Run the application after cleanup to ensure everything works
3. **Documentation**: Update any documentation that references deleted files
4. **Dependencies**: Ensure `requirements.txt` doesn't list dependencies only used by deleted files

---

## 🛠️ SUGGESTED CLEANUP COMMANDS

```bash
# Navigate to code directory
cd code

# Remove Python cache
rm -rf __pycache__

# Remove unused files (after verification)
rm streamlit_app.py
rm voice_to_notes.py
rm transcribe.py
rm profile_analyzer.py
rm pdf_to_piano_sheet.py
rm onsets_to_midi.py
```

---

## ✅ FINAL CHECKLIST

- [ ] Backup important files
- [ ] Test main application (`app.py`)
- [ ] Remove `__pycache__/`
- [ ] Remove confirmed unused files
- [ ] Test application again after cleanup
- [ ] Update documentation if needed

