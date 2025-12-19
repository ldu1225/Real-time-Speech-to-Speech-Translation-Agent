# Real-time Speech-to-Speech Translation Agent

This project implements a real-time, bi-directional Speech-to-Speech translation agent using the Google Gemini Live API (`models/gemini-2.5-flash-native-audio-preview-12-2025`).

## Features

-   **Bi-directional Translation:** Automatically detects and translates between Korean and English.
-   **Low Latency:** Optimized for speed to provide a near-simultaneous interpretation experience.
-   **Echo Cancellation:** Implements strict "Walkie-Talkie" mode (microphone muted during playback) to prevent audio feedback loops on standard speakers.
-   **Visual Feedback:** Terminal indicators show audio input levels and activity.

## Prerequisites

-   Python 3.10+
-   `portaudio` (usually required for PyAudio).
    -   macOS: `brew install portaudio`
-   Google Cloud Project with Gemini API enabled.
-   Gemini API Key.

## Installation

1.  Clone the repository (or download the files):
    ```sh
    # Assuming you are in the directory
    cd STS
    ```

2.  Install dependencies:
    ```sh
    pip install -r requirements.txt
    ```
    *Note: If you encounter issues installing `pyaudio` on macOS, ensure you have portaudio installed (`brew install portaudio`) and try:*
    ```sh
    pip install --global-option='build_ext' --global-option='-I/opt/homebrew/include' --global-option='-L/opt/homebrew/lib' pyaudio
    ```

## Configuration

Set your Gemini API Key as an environment variable. Do **NOT** hardcode it in the files.

```sh
export GEMINI_API_KEY="your_active_api_key_here"
```

## Usage

Run the main script:

```sh
python main.py
```

### Controls & Indicators

-   **Input Level:** `.` (Low), `*` (Medium), `!` (High) - Shows microphone activity.
-   **Status:** `-` (Playing Audio/Mic Muted).
-   **Exit:** Press `Ctrl+C` to stop (may need to press it twice or hold due to async loop).

## Echo Cancellation Note

This agent is designed to be usable with **speakers** (no headphones required).

To prevent "infinite feedback loops" (where the mic hears the AI and re-translates it), the agent uses **Strict Echo Cancellation (Walkie-Talkie Mode)**.
-   **Microphone is MUTED** while the AI is speaking.
-   You must wait for the AI to finish before speaking again.

This sacrifices the "barge-in" capability (interrupting the AI) for stability and usability on standard laptops/desktops.

## Troubleshooting

-   **WebSocket Error 1007:** This usually relates to audio encoding. The current code uses Base64 encoded PCM to avoid this.
-   **No Audio Output:** Check your system volume. The script uses the default system output device.
-   **Silence/No Translation:** Speak clearly. The model sometimes pauses if the input is too short or unclear. Press `Enter` in the terminal to force an "End of Turn" signal if it gets stuck (though the script does this automatically on silence).
