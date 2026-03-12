import argparse
from pathlib import Path


def extract_frames(input_mp4: Path, output_dir: Path, start_index: int, digits: int) -> int:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(
            "opencv-python is required. Install it with: pip install -r requirements.txt"
        ) from exc

    if not input_mp4.exists():
        raise FileNotFoundError(f"MP4 file not found: {input_mp4}")

    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(input_mp4))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open MP4 file: {input_mp4}")

    saved_count = 0
    current_index = start_index

    try:
        while True:
            success, frame = cap.read()
            if not success:
                break

            filename = f"{current_index:0{digits}d}.png"
            output_path = output_dir / filename

            write_ok = cv2.imwrite(str(output_path), frame)
            if not write_ok:
                raise RuntimeError(f"Failed to write image: {output_path}")

            saved_count += 1
            current_index += 1
    finally:
        cap.release()

    return saved_count


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract every frame from an MP4 file and save as PNG images."
    )
    parser.add_argument("input", type=Path, help="Path to input MP4 file")
    parser.add_argument("output", type=Path, help="Output directory for PNG files")
    parser.add_argument(
        "--start-index",
        type=int,
        default=0,
        help="Starting number for output filename (default: 0)",
    )
    parser.add_argument(
        "--digits",
        type=int,
        default=8,
        help="Zero-padding width for filename numbers (default: 8)",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.start_index < 0:
        raise ValueError("--start-index must be >= 0")
    if args.digits <= 0:
        raise ValueError("--digits must be > 0")

    total = extract_frames(
        input_mp4=args.input,
        output_dir=args.output,
        start_index=args.start_index,
        digits=args.digits,
    )

    print(f"Done. Extracted {total} frame(s) to: {args.output}")


if __name__ == "__main__":
    main()
