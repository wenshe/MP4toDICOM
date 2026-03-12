import argparse
import math
import mmap
import struct
import tempfile
from datetime import datetime
from pathlib import Path

ITEM_TAG = struct.pack("<HH", 0xFFFE, 0xE000)
EMPTY_BOT_ITEM = ITEM_TAG + struct.pack("<I", 0)


def _safe_unlink(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def read_mp4_frames_to_encapsulated_jpeg(
    input_mp4: Path,
    jpeg_quality: int,
):
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(
            "opencv-python is required. Install it with: pip install -r requirements.txt"
        ) from exc

    if not input_mp4.exists():
        raise FileNotFoundError(f"MP4 file not found: {input_mp4}")

    cap = cv2.VideoCapture(str(input_mp4))
    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"Cannot open MP4 file: {input_mp4}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    rows = None
    cols = None
    frame_count = 0
    total_jpeg_bytes = 0

    temp_pixel = tempfile.NamedTemporaryFile(prefix="mp4todicom_", suffix=".bin", delete=False)
    temp_pixel_path = Path(temp_pixel.name)
    pixel_data_size = 0

    failed = False
    try:
        # Basic Offset Table: empty item (allowed and common for encapsulated Pixel Data).
        temp_pixel.write(EMPTY_BOT_ITEM)
        pixel_data_size += len(EMPTY_BOT_ITEM)

        while True:
            success, frame = cap.read()
            if not success:
                break

            if frame is None or frame.ndim != 3 or frame.shape[2] != 3:
                raise RuntimeError("Unsupported frame format. Expected 3-channel color frames.")

            frame_rows, frame_cols = frame.shape[:2]
            if rows is None:
                rows, cols = frame_rows, frame_cols
            elif rows != frame_rows or cols != frame_cols:
                raise RuntimeError("Inconsistent frame size detected in input MP4.")

            ok, encoded = cv2.imencode(
                ".jpg",
                frame,
                [int(cv2.IMWRITE_JPEG_QUALITY), int(jpeg_quality)],
            )
            if not ok:
                raise RuntimeError("Failed to JPEG-encode a frame.")

            jpeg_bytes = encoded.tobytes()
            jpeg_len = len(jpeg_bytes)
            if jpeg_len == 0:
                raise RuntimeError("JPEG encoder returned empty frame payload.")

            padded_len = jpeg_len if jpeg_len % 2 == 0 else jpeg_len + 1

            temp_pixel.write(ITEM_TAG)
            temp_pixel.write(struct.pack("<I", padded_len))
            temp_pixel.write(jpeg_bytes)
            if padded_len != jpeg_len:
                temp_pixel.write(b"\x00")

            pixel_data_size += 8 + padded_len
            total_jpeg_bytes += jpeg_len
            frame_count += 1
    except Exception:
        failed = True
        raise
    finally:
        temp_pixel.close()
        cap.release()
        if failed:
            _safe_unlink(temp_pixel_path)

    if frame_count == 0 or rows is None or cols is None:
        _safe_unlink(temp_pixel_path)
        raise RuntimeError(f"No frames found in MP4 file: {input_mp4}")

    return rows, cols, frame_count, temp_pixel_path, pixel_data_size, total_jpeg_bytes, fps


def write_multiframe_sc_dicom(
    output_dcm: Path,
    rows: int,
    cols: int,
    frame_count: int,
    pixel_data_path: Path,
    pixel_data_size: int,
    total_jpeg_bytes: int,
    fps: float,
    patient_id: str,
    patient_name: str,
    study_description: str,
    series_description: str,
) -> None:
    try:
        from pydicom.dataset import Dataset, FileDataset
        from pydicom.uid import PYDICOM_IMPLEMENTATION_UID, UID, generate_uid
    except ImportError as exc:
        raise RuntimeError(
            "pydicom is required. Install it with: pip install -r requirements.txt"
        ) from exc

    output_dcm.parent.mkdir(parents=True, exist_ok=True)

    now = datetime.now()
    date_str = now.strftime("%Y%m%d")
    time_str = now.strftime("%H%M%S.%f")
    sop_instance_uid = generate_uid()

    file_meta = Dataset()
    file_meta.FileMetaInformationVersion = b"\x00\x01"
    file_meta.MediaStorageSOPClassUID = UID("1.2.840.10008.5.1.4.1.1.7.4")
    file_meta.MediaStorageSOPInstanceUID = sop_instance_uid
    file_meta.TransferSyntaxUID = UID("1.2.840.10008.1.2.4.50")  # JPEG Baseline (lossy)
    file_meta.ImplementationClassUID = PYDICOM_IMPLEMENTATION_UID

    ds = FileDataset(str(output_dcm), {}, file_meta=file_meta, preamble=b"\0" * 128)
    ds.is_little_endian = True
    ds.is_implicit_VR = False

    ds.SOPClassUID = file_meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = sop_instance_uid
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()

    ds.SpecificCharacterSet = "ISO_IR 192"
    ds.PatientID = patient_id
    ds.PatientName = patient_name

    ds.Modality = "OT"
    ds.ImageType = ["DERIVED", "SECONDARY", "OTHER"]
    ds.ConversionType = "WSD"
    ds.StudyDescription = study_description
    ds.SeriesDescription = series_description
    ds.Manufacturer = "MP4ToImages"
    ds.SoftwareVersions = "1.0"
    ds.SecondaryCaptureDeviceManufacturer = "MP4ToImages"

    ds.StudyDate = date_str
    ds.SeriesDate = date_str
    ds.ContentDate = date_str
    ds.InstanceCreationDate = date_str
    ds.StudyTime = time_str
    ds.SeriesTime = time_str
    ds.ContentTime = time_str
    ds.InstanceCreationTime = time_str
    ds.SeriesNumber = 1
    ds.InstanceNumber = 1

    ds.SamplesPerPixel = 3
    ds.PhotometricInterpretation = "YBR_FULL_422"
    ds.PlanarConfiguration = 0
    ds.Rows = rows
    ds.Columns = cols
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    ds.NumberOfFrames = str(frame_count)

    if fps is not None and math.isfinite(fps) and fps > 0:
        frame_time_ms = 1000.0 / fps
    else:
        frame_time_ms = 33.0
    ds.FrameTime = f"{frame_time_ms:.6f}"
    ds.FrameIncrementPointer = [(0x0018, 0x1063)]  # FrameTime

    ds.LossyImageCompression = "01"
    ds.LossyImageCompressionMethod = "ISO_10918_1"
    if total_jpeg_bytes > 0:
        raw_bytes = rows * cols * 3 * frame_count
        ds.LossyImageCompressionRatio = f"{raw_bytes / total_jpeg_bytes:.6f}"

    with pixel_data_path.open("rb") as pixel_file:
        mm = mmap.mmap(pixel_file.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            if len(mm) != pixel_data_size:
                raise RuntimeError("Encapsulated pixel data size mismatch before DICOM write.")
            ds.PixelData = mm
            ds["PixelData"].is_undefined_length = True
            ds.save_as(str(output_dcm), write_like_original=False)
        finally:
            mm.close()


def convert_mp4_to_multiframe_dicom(
    input_mp4: Path,
    output_dcm: Path,
    patient_id: str,
    patient_name: str,
    study_description: str,
    series_description: str,
    jpeg_quality: int,
) -> int:
    temp_pixel_path = None
    try:
        (
            rows,
            cols,
            frame_count,
            temp_pixel_path,
            pixel_data_size,
            total_jpeg_bytes,
            fps,
        ) = read_mp4_frames_to_encapsulated_jpeg(
            input_mp4=input_mp4,
            jpeg_quality=jpeg_quality,
        )

        write_multiframe_sc_dicom(
            output_dcm=output_dcm,
            rows=rows,
            cols=cols,
            frame_count=frame_count,
            pixel_data_path=temp_pixel_path,
            pixel_data_size=pixel_data_size,
            total_jpeg_bytes=total_jpeg_bytes,
            fps=fps,
            patient_id=patient_id,
            patient_name=patient_name,
            study_description=study_description,
            series_description=series_description,
        )
        return frame_count
    finally:
        if temp_pixel_path is not None:
            _safe_unlink(temp_pixel_path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Convert an MP4 file into Multi-frame True Color Secondary Capture DICOM "
            "using JPEG Baseline lossy transfer syntax (1.2.840.10008.1.2.4.50)."
        )
    )
    parser.add_argument("input", type=Path, help="Path to input MP4 file")
    parser.add_argument("output", type=Path, help="Path to output DICOM file (.dcm)")
    parser.add_argument(
        "--patient-id",
        required=True,
        help="Patient ID (MRN) to write into DICOM tag (0010,0020)",
    )
    parser.add_argument(
        "--patient-name",
        default="ANONYMOUS",
        help="Patient name for DICOM tag (0010,0010), default: ANONYMOUS",
    )
    parser.add_argument(
        "--study-description",
        default="MP4 to DICOM",
        help="DICOM StudyDescription, default: MP4 to DICOM",
    )
    parser.add_argument(
        "--series-description",
        default="Multi-frame True Color SC",
        help="DICOM SeriesDescription, default: Multi-frame True Color SC",
    )
    parser.add_argument(
        "--jpeg-quality",
        type=int,
        default=90,
        help="JPEG quality (1-100), default: 90",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if not args.patient_id.strip():
        raise ValueError("--patient-id cannot be empty")
    if not (1 <= args.jpeg_quality <= 100):
        raise ValueError("--jpeg-quality must be between 1 and 100")

    frames = convert_mp4_to_multiframe_dicom(
        input_mp4=args.input,
        output_dcm=args.output,
        patient_id=args.patient_id.strip(),
        patient_name=args.patient_name,
        study_description=args.study_description,
        series_description=args.series_description,
        jpeg_quality=args.jpeg_quality,
    )

    print(
        "Done. Saved "
        f"{frames} frame(s) to DICOM (TransferSyntaxUID=1.2.840.10008.1.2.4.50): "
        f"{args.output}"
    )


if __name__ == "__main__":
    main()
