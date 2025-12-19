# agent.py
import asyncio
import traceback
import pyaudio
from google import genai
from google.genai import types
from google.genai.types import (
    LiveConnectConfig,
    PrebuiltVoiceConfig,
    SpeechConfig,
    VoiceConfig,
)
import config

class TranslationAgent:
    def __init__(self):
        self.api_key = config.API_KEY
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")
        
        self.client = genai.Client(
            http_options={"api_version": "v1beta"},
            api_key=self.api_key,
        )
        
        self.pya = pyaudio.PyAudio()
        self.audio_in_queue = asyncio.Queue()
        self.out_queue = asyncio.Queue(maxsize=5)
        self.session = None

        # Build Config
        self.config = LiveConnectConfig(
            response_modalities=["AUDIO"],
            speech_config=SpeechConfig(
                voice_config=VoiceConfig(
                    prebuilt_voice_config=PrebuiltVoiceConfig(voice_name="Zephyr")
                )
            ),
            system_instruction=types.Content(parts=[types.Part(text=config.SYSTEM_INSTRUCTION)]),
        )

    async def listen_audio(self):
        """Captures audio from microphone and puts it in out_queue."""
        mic_info = self.pya.get_default_input_device_info()
        print(f"[Audio] Using microphone: {mic_info['name']}")
        
        audio_format = getattr(pyaudio, config.FORMAT_STR)
        stream = await asyncio.to_thread(
            self.pya.open,
            format=audio_format,
            channels=config.CHANNELS,
            rate=config.SEND_SAMPLE_RATE,
            input=True,
            input_device_index=mic_info["index"],
            frames_per_buffer=config.CHUNK_SIZE,
        )
        
        kwargs = {"exception_on_overflow": False} if __debug__ else {}
        
        try:
            while True:
                data = await asyncio.to_thread(stream.read, config.CHUNK_SIZE, **kwargs)
                await self.out_queue.put({"data": data, "mime_type": "audio/pcm"})
        except Exception as e:
            print(f"[Listen Error] {e}")
        finally:
            stream.stop_stream()
            stream.close()

    async def send_realtime(self):
        """Sends audio data from out_queue to Gemini."""
        while True:
            msg = await self.out_queue.get()
            if self.session:
                await self.session.send(input=msg)

    async def receive_audio(self):
        """Receives audio from Gemini and puts it in audio_in_queue."""
        while True:
            try:
                turn = self.session.receive()
                async for response in turn:
                    if data := response.data:
                        self.audio_in_queue.put_nowait(data)
                        continue
                    if text := response.text:
                        print(f"[Model Text] {text}")
            except Exception as e:
                print(f"[Receive Error] {e}")
                break

    async def play_audio(self):
        """Plays audio from audio_in_queue."""
        audio_format = getattr(pyaudio, config.FORMAT_STR)
        stream = await asyncio.to_thread(
            self.pya.open,
            format=audio_format,
            channels=config.CHANNELS,
            rate=config.RECEIVE_SAMPLE_RATE,
            output=True,
        )
        
        try:
            while True:
                bytestream = await self.audio_in_queue.get()
                await asyncio.to_thread(stream.write, bytestream)
        except Exception as e:
            print(f"[Play Error] {e}")
        finally:
            stream.stop_stream()
            stream.close()

    async def run(self):
        print("--- Starting Translation Agent ---")
        try:
            async with (
                self.client.aio.live.connect(model=config.MODEL_NAME, config=self.config) as session,
                asyncio.TaskGroup() as tg,
            ):
                self.session = session
                
                # Start background tasks
                tg.create_task(self.listen_audio())
                tg.create_task(self.send_realtime())
                tg.create_task(self.receive_audio())
                tg.create_task(self.play_audio())
                
                # Keep running until cancelled
                # We can add a way to stop later, for now Ctrl+C handles it
                while True:
                    await asyncio.sleep(1)

        except asyncio.CancelledError:
            print("--- Agent Stopped ---")
        except ExceptionGroup as EG:
            traceback.print_exception(EG)
        except Exception as e:
            traceback.print_exc()
        finally:
            self.pya.terminate()
