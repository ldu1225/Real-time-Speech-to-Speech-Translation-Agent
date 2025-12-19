# translation_agent.py

import os
import asyncio
import traceback
import pyaudio
import sys
import argparse
import warnings
import logging
import base64
from google import genai
from google.genai import types

# Suppress Warnings
warnings.filterwarnings("ignore")
logging.getLogger("absl").setLevel(logging.ERROR)
os.environ["GRPC_VERBOSITY"] = "ERROR"
os.environ["GLOG_minloglevel"] = "3"

import math
import struct

# Audio Configuration
FORMAT = pyaudio.paInt16
CHANNELS = 1
SEND_SAMPLE_RATE = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE = 512

# Model Configuration
MODEL = "models/gemini-2.5-flash-native-audio-preview-12-2025"

# System Instruction
TRANSLATION_INSTRUCTION = """
You are a simultaneous interpreter. 
Translate spoken language between Korean and English INSTANTLY.
- LOW LATENCY is critical.
- Translate segment by segment.
- Keep translations short and direct.
- Do NOT generate text or thoughts. Output AUDIO only.
"""

client = genai.Client(
    http_options={"api_version": "v1beta"},
    api_key=os.environ.get("GEMINI_API_KEY"),
)

CONFIG = types.LiveConnectConfig(
    response_modalities=["AUDIO"],
    speech_config=types.SpeechConfig(
        voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Zephyr")
        )
    ),
    context_window_compression=types.ContextWindowCompressionConfig(
        trigger_tokens=25600,
        sliding_window=types.SlidingWindow(target_tokens=12800),
    ),
    system_instruction=types.Content(parts=[types.Part(text=TRANSLATION_INSTRUCTION)]),
)

pya = pyaudio.PyAudio()

class AudioLoop:
    def __init__(self):
        self.audio_in_queue = None
        self.out_queue = None
        self.session = None
        self.is_playing = False
        
    def clear_queue(self):
        while not self.audio_in_queue.empty():
            try:
                self.audio_in_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    async def send_text(self):
        """Allows text input for debugging or interruption."""
        while True:
            text = await asyncio.to_thread(input, "message > ")
            if text.lower() == "q":
                break
            if self.session:
                await self.session.send(input=text or ".", end_of_turn=True)

    async def send_realtime(self):
        """Reads audio from out_queue and sends to Gemini."""
        print("[System] Ready to send audio... (visualizer: . = mic input, * = audio output)")
        while True:
            msg = await self.out_queue.get()
            
            # Use Base64 Encoding for Robustness
            b64_str = base64.b64encode(msg["data"]).decode("utf-8")
            
            await self.session.send(
                input={"data": b64_str, "mime_type": "audio/pcm"},
                end_of_turn=False
            )
            print(".", end="", flush=True)

    async def listen_audio(self):
        """Captures microphone input."""
        mic_info = pya.get_default_input_device_info()
        print(f"[System] Listening on: {mic_info['name']}")
        print("[System] 🔇 Strict Echo Cancellation Enabled (Walkie-Talkie Mode) 🔇")
        print("[System] AI will stop listening while speaking to prevent infinite loops.")
        
        self.audio_stream = await asyncio.to_thread(
            pya.open,
            format=FORMAT,
            channels=CHANNELS,
            rate=SEND_SAMPLE_RATE,
            input=True,
            input_device_index=mic_info["index"],
            frames_per_buffer=CHUNK_SIZE,
        )
        
        kwargs = {"exception_on_overflow": False} if __debug__ else {}
        
        print("[System] audio volume visualizer: - (silence), . (quiet), ! (loud)")
        
        while True:
            data = await asyncio.to_thread(self.audio_stream.read, CHUNK_SIZE, **kwargs)
            
            # Software Echo Cancellation (Strict)
            # Mute microphone completely while AI is speaking.
            if self.is_playing:
                continue

            # Simple volume calculation
            try:
                shorts = struct.unpack('h' * (len(data) // 2), data)
                sum_squares = sum(s**2 for s in shorts)
                rms = math.sqrt(sum_squares / len(shorts))
                
                if rms > 1000:
                    print("!", end="", flush=True)
                elif rms > 100:
                    print(".", end="", flush=True)
            except:
                pass

            # Always send audio data (if not muted above)
            await self.out_queue.put({"data": data, "mime_type": "audio/pcm"})

    async def receive_audio(self):
        """Receives audio chunks from Gemini."""
        print("[System] Connected. Waiting for response...")
        while True:
            try:
                turn = self.session.receive()
                async for response in turn:
                    if response.data:
                        self.audio_in_queue.put_nowait(response.data)
                        print("*", end="", flush=True)
            except Exception as e:
                pass

    async def play_audio(self):
        """Plays received audio."""
        stream = await asyncio.to_thread(
            pya.open,
            format=FORMAT,
            channels=CHANNELS,
            rate=RECEIVE_SAMPLE_RATE,
            output=True,
        )
        while True:
            bytestream = await self.audio_in_queue.get()
            
            self.is_playing = True
            await asyncio.to_thread(stream.write, bytestream)
            
            if self.audio_in_queue.empty():
                 self.is_playing = False

    async def run(self):
        try:
            async with (
                client.aio.live.connect(model=MODEL, config=CONFIG) as session,
                asyncio.TaskGroup() as tg,
            ):
                self.session = session
                self.audio_in_queue = asyncio.Queue()
                self.out_queue = asyncio.Queue(maxsize=5)

                tg.create_task(self.send_text())
                tg.create_task(self.send_realtime())
                tg.create_task(self.listen_audio())
                tg.create_task(self.receive_audio())
                tg.create_task(self.play_audio())

                print("[System] Agent Running. Press Ctrl+C to quit.")
                
                while True:
                    await asyncio.sleep(1)

        except asyncio.CancelledError:
            pass
        except ExceptionGroup as EG:
            if hasattr(self, 'audio_stream'):
                self.audio_stream.close()
            traceback.print_exception(EG)
        except Exception as e:
            print(f"[Error] {e}")

if __name__ == "__main__":
    if not os.environ.get("GEMINI_API_KEY"):
        print("Error: GEMINI_API_KEY is not set.")
        sys.exit(1)

    main_loop = AudioLoop()
    try:
        asyncio.run(main_loop.run())
    except KeyboardInterrupt:
        print("\n[System] Stopped by user.")
