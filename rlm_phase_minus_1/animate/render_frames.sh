#!/bin/bash
set -euo pipefail

# Render DOT files to PNG with ImageMagick effects
# Usage: ./render_frames.sh [frames_dir] [output_dir]

FRAMES_DIR="${1:-frames}"
OUTPUT_DIR="${2:-output}"
WIDTH=1920
HEIGHT=1080
BG_COLOR="#1a1a2e"

# Colors for overlays
INFO_BG="#0f3460"
ERROR_BG="#7f1d1d"
SUCCESS_BG="#14532d"
INFO_BORDER="#3b82f6"
ERROR_BORDER="#ef4444"
SUCCESS_BORDER="#4ade80"

echo "=== RLM DAG Animation Renderer ==="
echo "Frames dir: $FRAMES_DIR"
echo "Output dir: $OUTPUT_DIR"
echo "Resolution: ${WIDTH}x${HEIGHT}"
echo ""

mkdir -p "$OUTPUT_DIR"

# Check dependencies
if ! command -v dot &> /dev/null; then
    echo "ERROR: dot not found. Please install graphviz."
    exit 1
fi

# ImageMagick v7 uses 'magick', v6 uses 'convert'
if command -v magick &> /dev/null; then
    CONVERT="magick"
elif command -v convert &> /dev/null; then
    CONVERT="convert"
else
    echo "ERROR: ImageMagick not found. Please install imagemagick."
    exit 1
fi
echo "Using ImageMagick: $CONVERT"

# Count frames
FRAME_COUNT=$(ls -1 "$FRAMES_DIR"/frame_*.dot 2>/dev/null | wc -l | tr -d ' ')
if [ "$FRAME_COUNT" -eq 0 ]; then
    echo "ERROR: No frame_*.dot files found in $FRAMES_DIR"
    echo "Run: python3 generate_frames.py -o $FRAMES_DIR -m"
    exit 1
fi

echo "Found $FRAME_COUNT frames to render"
echo ""

# Render each frame
for dot_file in "$FRAMES_DIR"/frame_*.dot; do
    basename=$(basename "$dot_file" .dot)
    frame_num="${basename#frame_}"
    png_base="$OUTPUT_DIR/${basename}.png"
    png_final="$OUTPUT_DIR/${basename}_final.png"

    echo "Rendering: $basename"

    # Step 1: Render DOT to PNG (larger size for quality)
    dot -Tpng -Gdpi=150 "$dot_file" -o "$png_base"

    # Step 2: Resize and add background with ImageMagick
    $CONVERT "$png_base" \
        -resize "${WIDTH}x${HEIGHT}" \
        -gravity center \
        -background "$BG_COLOR" \
        -extent "${WIDTH}x${HEIGHT}" \
        "$png_base"

    # Step 3: Check for overlay text
    overlay_file="$FRAMES_DIR/${basename}_overlay.txt"
    if [ -f "$overlay_file" ]; then
        overlay_text=$(cat "$overlay_file")

        # Determine overlay colors from manifest or default
        # For now, parse from text content (simple heuristic)
        if echo "$overlay_text" | grep -qi "FAIL\|ERROR"; then
            box_bg="$ERROR_BG"
            box_border="$ERROR_BORDER"
        elif echo "$overlay_text" | grep -qi "PASS\|success\|OK\|complete"; then
            box_bg="$SUCCESS_BG"
            box_border="$SUCCESS_BORDER"
        else
            box_bg="$INFO_BG"
            box_border="$INFO_BORDER"
        fi

        # Create overlay with text box at bottom
        $CONVERT "$png_base" \
            -gravity South \
            -fill "$box_bg" \
            -stroke "$box_border" \
            -strokewidth 3 \
            -draw "roundrectangle 160,$((HEIGHT-180)),1760,$((HEIGHT-40)),15,15" \
            -stroke none \
            -fill white \
            -font Helvetica-Bold \
            -pointsize 28 \
            -gravity South \
            -annotate +0+70 "$overlay_text" \
            "$png_final"
    else
        # No overlay, just copy
        cp "$png_base" "$png_final"
    fi

    echo "  -> $png_final"
done

echo ""
echo "=== Rendering complete ==="
echo "Output: $OUTPUT_DIR/"
echo ""
echo "Next step: ./make_video.sh"
