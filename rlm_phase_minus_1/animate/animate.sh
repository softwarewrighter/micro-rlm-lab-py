#!/bin/bash
set -euo pipefail

# Master animation pipeline script
# Generates DOT frames -> Renders to PNG -> Creates video
#
# Usage: ./animate.sh [output_name]
#
# Prerequisites:
#   - Python 3.10+
#   - Graphviz (dot command)
#   - ImageMagick (convert command)
#   - ffmpeg

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_NAME="${1:-rlm_dag_animation}"

echo "=============================================="
echo "  RLM Phase -1: DAG Animation Pipeline"
echo "=============================================="
echo ""
echo "Output: ${OUTPUT_NAME}.mp4"
echo ""

# Check all dependencies upfront
echo "Checking dependencies..."
MISSING=""

for cmd in python3 dot ffmpeg; do
    if command -v "$cmd" &> /dev/null; then
        version=$($cmd --version 2>&1 | head -1)
        echo "  [OK] $cmd: $version"
    else
        echo "  [MISSING] $cmd"
        MISSING="$MISSING $cmd"
    fi
done

# ImageMagick: check for magick (v7) or convert (v6)
if command -v magick &> /dev/null; then
    echo "  [OK] magick (ImageMagick v7)"
elif command -v convert &> /dev/null; then
    echo "  [OK] convert (ImageMagick v6)"
else
    echo "  [MISSING] ImageMagick"
    MISSING="$MISSING imagemagick"
fi

if [ -n "$MISSING" ]; then
    echo ""
    echo "ERROR: Missing dependencies:$MISSING"
    echo ""
    echo "Install with:"
    echo "  brew install graphviz imagemagick ffmpeg"
    exit 1
fi

echo ""

# Step 1: Generate DOT frames
echo "Step 1/3: Generating DOT frames..."
cd "$SCRIPT_DIR"
python3 generate_frames.py -o frames -m
echo ""

# Step 2: Render to PNG
echo "Step 2/3: Rendering PNG frames..."
bash render_frames.sh frames output
echo ""

# Step 3: Create video
echo "Step 3/3: Creating video..."
bash make_video.sh output "${OUTPUT_NAME}.mp4" frames/frames.json
echo ""

# Done!
echo "=============================================="
echo "  Animation Complete!"
echo "=============================================="
echo ""
echo "Files created:"
echo "  - frames/*.dot       (Graphviz source)"
echo "  - output/*.png       (Rendered frames)"
echo "  - ${OUTPUT_NAME}.mp4 (Final video)"
echo ""
echo "Play: open ${OUTPUT_NAME}.mp4"
echo ""

# Open the video
if [ "$(uname)" == "Darwin" ]; then
    open "${OUTPUT_NAME}.mp4"
fi
