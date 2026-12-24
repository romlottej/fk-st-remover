# F\*\*k-S\*\*t Remover

![The program with a video, its subtitles, and four bleeped words](docs/window.png)

You add a video or a sound file. It writes the subtitles, marks the swear words, and you decide which ones get the bleep. You get a clean copy and a clean `.srt` file.

Everything runs on your own computer. Nothing is uploaded.

## Start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and ffmpeg.

- **Windows:** `winget install astral-sh.uv Gyan.FFmpeg`, then double-click `start.bat`
- **Mac**, with [Homebrew](https://brew.sh): `brew install uv ffmpeg-full`, then double-click `start.command`. The plain `ffmpeg` works too, but cannot put subtitles into the picture.
- **Linux:** install `ffmpeg` and uv, then run `./start.command`

The first start downloads the Python parts and takes longer. If your system has no program window for it, it opens in the browser.

## Use

1. Drop in a file or a folder. In a browser, paste the path instead.
2. Press **Write the subtitles**. The first time, this downloads a speech model (0.5 to 3.1 GB, it picks one that fits your PC). You can also load an `.srt` file or type the lines, and then no model is needed.
3. Correct the lines beside the player. Click a line and the player jumps there.
4. Swear words are yellow until you bleep them: one by one, or all at once. For any other word, put the cursor into it and press **Bleep the word**. **Bleep here** covers a moment without a word, such as a doorbell or a name.
5. Press **Make the clean copy**.

You hear every bleep in the player before you make anything. The result is a new folder beside your original, and the original is never changed:

```
My talk clean/
  My talk clean.mp4     the sound with the bleeps, the picture copied as it was
  My talk clean.srt     the subtitles, with f*** or without
```

If you put the subtitles into the picture, the picture has to be encoded again. Otherwise it stays the same, bit for bit.

## Swear words

English and Hungarian are built in. For any other language, write your own list under **For all files**: `merde, scheiß*`. A star takes every ending. Words you never want marked have their own list. Mild words are left out on purpose.

Subtitles work in every language the speech model knows, which is about a hundred.

## Without the window

For scripts and AI agents. It bleeps every swear word it finds and prints what it did as JSON:

```
uv run --no-dev --extra speech python clean.py "My talk.mp4" --lang en
uv run --no-dev python clean.py "My talk.mp4" --srt talk.srt --more "crap, heck*" --silence
```

## What it does not do well

- The speech model mishears words, and it may leave a swear word out altogether. Listen to the result before it goes on air.
- Two people talking at once: the bleep covers both.
- The time of a word can be off by a tenth of a second. The bleep is a little wider than the word for that reason, and you can set how much.
- With `.srt` files the time of a word is a guess from its place in the line. Let the program listen if you need it exact, or set the bleep by hand.
- Music under the speech goes silent with the word. If you have the voice on its own track, clean that file instead.
- Files with several sound tracks get only the first one, so that nothing slips through on another.

On a Mac with an Intel processor the speech part is not available. Loading and typing subtitles works.

## Tests

```
uv sync --extra window --extra speech
uv run playwright install chromium
uv run pytest -n auto
```

## Licence

MIT, see [LICENSE](LICENSE). Parts by others are in [THIRD_PARTY.md](THIRD_PARTY.md).
