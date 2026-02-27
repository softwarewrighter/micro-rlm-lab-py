#!/bin/bash
set -euo pipefail

# Assemble PNG frames into video using ffmpeg
# Usage: ./make_video.sh [frames_dir] [output_file]

FRAMES_DIR="${1:-output}"
OUTPUT_FILE="${2:-rlm_dag_animation.mp4}"
MANIFEST="${3:-frames/frames.json}"

echo "=== RLM DAG Animation Video Creator ==="
echo "Frames dir: $FRAMES_DIR"
echo "Output: $OUTPUT_FILE"
echo ""

# Check dependencies
if ! command -v ffmpeg &> /dev/null; then
    echo "ERROR: ffmpeg not found. Please install ffmpeg."
    exit 1
fi

# Check for frames
FRAME_COUNT=$(ls -1 "$FRAMES_DIR"/frame_*_final.png 2>/dev/null | wc -l | tr -d ' ')
if [ "$FRAME_COUNT" -eq 0 ]; then
    echo "ERROR: No frame_*_final.png files found in $FRAMES_DIR"
    echo "Run: ./render_frames.sh first"
    exit 1
fi

echo "Found $FRAME_COUNT frames"

# Method 1: Simple approach - fixed duration per frame
# Each frame gets 1.5 seconds (adjust FPS for different speeds)
# This creates smooth playback

# Create a concat file with duration info
CONCAT_FILE=$(mktemp)
trap "rm -f $CONCAT_FILE" EXIT

# If manifest exists, use variable durations
if [ -f "$MANIFEST" ]; then
    echo "Using manifest for frame durations..."

    # Parse manifest and create concat file
    # Format: file 'path' \n duration X
    # Note: Use absolute paths for ffmpeg compatibility
    FRAMES_DIR_ABS="$(cd "$FRAMES_DIR" && pwd)"
    python3 - "$MANIFEST" "$FRAMES_DIR_ABS" "$CONCAT_FILE" << 'PYTHON_SCRIPT'
import json
import sys

manifest_path = sys.argv[1]
frames_dir = sys.argv[2]  # Now absolute path
concat_path = sys.argv[3]

with open(manifest_path) as f:
    manifest = json.load(f)

lines = []
for entry in manifest:
    frame_num = entry["frame_num"]
    duration_sec = entry["duration_ms"] / 1000.0
    png_path = f"{frames_dir}/frame_{frame_num:03d}_final.png"
    lines.append(f"file '{png_path}'")
    lines.append(f"duration {duration_sec}")

# Repeat last frame to fix ffmpeg concat duration bug
if manifest:
    last = manifest[-1]
    frame_num = last["frame_num"]
    png_path = f"{frames_dir}/frame_{frame_num:03d}_final.png"
    lines.append(f"file '{png_path}'")

with open(concat_path, 'w') as f:
    f.write('\n'.join(lines))

print(f"Created concat file with {len(manifest)} frames")
PYTHON_SCRIPT

else
    echo "No manifest found, using 1.5s per frame..."

    # Fixed duration fallback
    for png in "$FRAMES_DIR"/frame_*_final.png; do
        echo "file '$png'" >> "$CONCAT_FILE"
        echo "duration 1.5" >> "$CONCAT_FILE"
    done

    # Repeat last frame
    last_frame=$(ls -1 "$FRAMES_DIR"/frame_*_final.png | tail -1)
    echo "file '$last_frame'" >> "$CONCAT_FILE"
fi

echo ""
echo "Concat file:"
cat "$CONCAT_FILE"
echo ""

# Create video with ffmpeg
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
    "$OUTPUT_FILE"

echo ""
echo "=== Video created ==="
echo "Output: $OUTPUT_FILE"
echo ""

# Show video info
ffprobe -v quiet -show_format -show_streams "$OUTPUT_FILE" 2>/dev/null | grep -E "^(duration|width|height|codec_name)=" || true

echo ""
echo "Play with: open $OUTPUT_FILE"
