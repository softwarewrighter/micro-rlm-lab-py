#!/bin/bash
set -euo pipefail

# Create full video with title and intro slides
# Usage: ./make_full_video.sh [output_name]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_NAME="${1:-rlm_dag_full}"

echo "=============================================="
echo "  RLM Phase -1: Full Video with Intro Slides"
echo "=============================================="
echo ""

cd "$SCRIPT_DIR"

# Check for required files
if [ ! -f "slides/title.png" ] || [ ! -f "slides/intro.png" ]; then
    echo "Converting SVG slides to PNG..."
    mkdir -p slides
    magick slides/title.svg -resize 1920x1080 slides/title.png
    magick slides/intro.svg -resize 1920x1080 slides/intro.png
fi

# Check for DAG frames
if [ ! -f "output/frame_000_final.png" ]; then
    echo "DAG frames not found. Running animation pipeline first..."
    ./animate.sh temp_dag
    rm -f temp_dag.mp4
fi

echo "Building full video with intro slides..."

# Create concat file with intro slides + DAG frames
CONCAT_FILE=$(mktemp)
trap "rm -f $CONCAT_FILE" EXIT

# Title slide (3 seconds)
echo "file '$(pwd)/slides/title.png'" >> "$CONCAT_FILE"
echo "duration 3" >> "$CONCAT_FILE"

# Intro slide (6 seconds - more content to read)
echo "file '$(pwd)/slides/intro.png'" >> "$CONCAT_FILE"
echo "duration 6" >> "$CONCAT_FILE"

# DAG animation frames (from manifest)
if [ -f "frames/frames.json" ]; then
    python3 - "frames/frames.json" "$(pwd)/output" "$CONCAT_FILE" << 'PYTHON_SCRIPT'
import json
import sys

manifest_path = sys.argv[1]
frames_dir = sys.argv[2]
concat_path = sys.argv[3]

with open(manifest_path) as f:
    manifest = json.load(f)

with open(concat_path, 'a') as out:
    for entry in manifest:
        frame_num = entry["frame_num"]
        duration_sec = entry["duration_ms"] / 1000.0
        png_path = f"{frames_dir}/frame_{frame_num:03d}_final.png"
        out.write(f"file '{png_path}'\n")
        out.write(f"duration {duration_sec}\n")

    # Repeat last frame
    if manifest:
        last = manifest[-1]
        frame_num = last["frame_num"]
        png_path = f"{frames_dir}/frame_{frame_num:03d}_final.png"
        out.write(f"file '{png_path}'\n")

print(f"Added {len(manifest)} DAG frames")
PYTHON_SCRIPT
else
    echo "ERROR: frames/frames.json not found"
    exit 1
fi

echo ""
echo "Concat file preview:"
head -20 "$CONCAT_FILE"
echo "..."
echo ""

# Create video
echo "Encoding video..."
ffmpeg -y \
    -f concat \
    -safe 0 \
    -i "$CONCAT_FILE" \
    -vf "fps=30,format=yuv420p" \
    -c:v libx264 \
    -preset medium \
    -crf 23 \
    -movflags +faststart \
    "${OUTPUT_NAME}.mp4"

echo ""
echo "=============================================="
echo "  Full Video Created!"
echo "=============================================="
echo ""
echo "Output: ${OUTPUT_NAME}.mp4"
echo ""

# Show video info
DURATION=$(ffprobe -v quiet -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${OUTPUT_NAME}.mp4")
echo "Duration: ${DURATION}s"
echo ""

# Open video
if [ "$(uname)" == "Darwin" ]; then
    open "${OUTPUT_NAME}.mp4"
fi
