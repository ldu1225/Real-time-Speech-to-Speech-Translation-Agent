# config.py
import os

# Google Gemini API Config
API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL_NAME = "models/gemini-2.5-flash-native-audio-preview-09-2025"

# Audio Config
FORMAT_STR = "paInt16"  # Will be mapped to pyaudio constant in agent
CHANNELS = 1
SEND_SAMPLE_RATE = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE = 1024

# System Instruction
SYSTEM_INSTRUCTION = """
You are a real-time speech-to-speech translator. 
Your task is to translate whatever is said into the target language.
If the input is in Korean, translate it to English.
If the input is in English, translate it to Korean.
Do not answer the user's question, just translate it.
Maintain the original tone and emotion as much as possible.
"""
